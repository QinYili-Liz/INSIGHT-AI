"""Bounded local research intake. No cloud I/O, no automatic sampling or inference."""
import csv,io,json,re,hashlib,zipfile
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
from modules.data_loader import decode_text,validate_headers
from modules.research_studio_core import LIMITS

MAX_FILES=10
MAX_FILE_BYTES=8*1024*1024
MAX_TOTAL_BYTES=24*1024*1024
MAX_ZIP_BYTES=32*1024*1024
MAX_ROWS=20000
MAX_COLS=100
MAX_PAGES=100
FORMATS=("csv","xlsx","txt","json","docx","pdf")
ALIASES={"review","review_text","comment","comment_text","text","content","feedback","transcript","评论","评论内容","评论原文","访谈原文","用户反馈","反馈内容","消费者原文"}
ID_RE=re.compile(r"^\s*([A-Za-z][A-Za-z0-9_-]*)\s*[：:]\s*(.*)$")
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

def check_batch(files):
    if not 1<=len(files)<=MAX_FILES: raise ValueError("一次请选择 1–10 个文件。")
    if any(not 0<len(b)<=MAX_FILE_BYTES for _,b in files): raise ValueError("文件为空或超过单个 8 MiB 上限。")
    if sum(len(b) for _,b in files)>MAX_TOTAL_BYTES: raise ValueError("所有文件合计不能超过 24 MiB。")

def checked_zip(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)>1000 or sum(i.file_size for i in infos)>MAX_ZIP_BYTES or any(i.flag_bits&1 for i in infos):
            raise ValueError("Office 文件解压体积过大或加密；请拆分或另存为普通文件。")
        if len({i.filename for i in infos})!=len(infos): raise ValueError("Office 文件存在重名成员。")
        if any(PurePosixPath(i.filename).is_absolute() or ".." in PurePosixPath(i.filename).parts for i in infos):
            raise ValueError("Office 文件结构异常。")

def cell(v):
    if v is None: return ""
    if isinstance(v,(dict,list)): return json.dumps(v,ensure_ascii=False,allow_nan=False)
    return str(v)

def line(s):
    # Preserve source words; display whitespace normalized within each evidence unit.
    return re.sub(r"\s+"," ",s).strip()

def table(rows,header,kind,location):
    cols=validate_headers(header)
    if len(cols)>MAX_COLS: raise ValueError("列数超过 100。")
    out=[]
    for pos,values in rows:
        if len(out)>=MAX_ROWS: raise ValueError("记录超过 20,000 条；请先在数据模块处理或分批。")
        if len(values)!=len(cols): raise ValueError("表格字段数量与表头不一致。")
        out.append({"location":location+str(pos),"values":dict(zip(cols,[cell(v) for v in values]))})
    if not out: raise ValueError("没有数据行。")
    return {"kind":"table","format":kind,"columns":cols,"rows":out}

def parse(name,raw):
    if not 0<len(raw)<=MAX_FILE_BYTES: raise ValueError("文件为空或超过 8 MiB。")
    ext=PurePosixPath(name).suffix.lower().lstrip(".")
    if ext not in FORMATS: raise ValueError("不支持此文件格式。")
    if ext=="csv":
        text,_=decode_text(raw); rd=csv.reader(io.StringIO(text,newline=""))
        header=next(rd,[])
        data=table(((n,row) for n,row in enumerate(rd,2) if row),header,ext,"CSV 记录 ")
    elif ext=="xlsx":
        checked_zip(raw)
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
        try:
            ws=wb.active
            if (ws.max_row or 0)>MAX_ROWS+1 or (ws.max_column or 0)>MAX_COLS:
                raise ValueError("活动工作表超过 20,000 行或 100 列，请拆分。")
            it=ws.iter_rows(values_only=True); header=next(it,[])
            data=table(((n,row) for n,row in enumerate(it,2) if any(v is not None for v in row)),header,ext,"工作表 "+ws.title+" 行 ")
            data["note"]="仅活动工作表："+ws.title+"；读取已保存单元格值，不计算公式。"
        finally: wb.close()
    elif ext=="json":
        text,_=decode_text(raw)
        def pairs(items):
            d={}
            for k,v in items:
                if k in d: raise ValueError("JSON 存在重复字段。")
                d[k]=v
            return d
        def invalid(v): raise ValueError("JSON 存在非有限数值。")
        obj=json.loads(text,object_pairs_hook=pairs,parse_constant=invalid)
        if isinstance(obj,list) and obj and all(isinstance(x,dict) for x in obj):
            cols=list(dict.fromkeys(k for x in obj for k in x))
            if any(k!=k.strip() for k in cols): raise ValueError("JSON 字段名存在首尾空白。")
            data=table(((n,[x.get(k) for k in cols]) for n,x in enumerate(obj,1)),cols,ext,"JSON 记录 ")
        else:
            data={"kind":"text","format":ext,"units":[("JSON 文档",json.dumps(obj,ensure_ascii=False,allow_nan=False))],"note":"非表格 JSON 作为单个文本记录处理。"}
    elif ext=="txt":
        text,_=decode_text(raw)
        data={"kind":"text","format":ext,"units":[("文本行 "+str(i),x) for i,x in enumerate(text.splitlines(),1) if x.strip()],"note":"每个非空行一个片段，不等同受访者。"}
    elif ext=="docx":
        checked_zip(raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as z: xml=z.read("word/document.xml")
        if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper(): raise ValueError("Word XML 含不支持的声明。")
        root=ET.fromstring(xml)
        units=[]
        for n,p in enumerate(root.iter(W+"p"),1):
            s="".join(t.text or "" if t.tag==W+"t" else " " for t in p.iter() if t.tag in (W+"t",W+"tab",W+"br"))
            if s.strip(): units.append(("Word 正文段落 "+str(n),s))
        data={"kind":"text","format":ext,"units":units,"note":"仅正文段落（含表格内段落），不含图片、页眉页脚、批注。"}
    else:
        from pypdf import PdfReader
        pdf=PdfReader(io.BytesIO(raw),strict=True)
        if pdf.is_encrypted or len(pdf.pages)>MAX_PAGES: raise ValueError("PDF 已加密或超过 100 页。")
        units=[]
        for n,p in enumerate(pdf.pages,1):
            s=p.extract_text() or ""
            if not s.strip(): raise ValueError(f"PDF 第 {n} 页无可提取文字；扫描件或空白页请先转换。")
            units.append(("PDF 页 "+str(n),s))
        data={"kind":"text","format":ext,"units":units,"note":"仅可提取文本；不做 OCR 或表格版面复原，请核对预览。"}
    count=len(data["rows"] if data["kind"]=="table" else data["units"])
    if not 0<count<=MAX_ROWS: raise ValueError("没有有效内容或超过 20,000 个片段。")
    data.update(name=name,sha256=hashlib.sha256(raw).hexdigest(),count=count)
    return data

def guess_column(data):
    matches=[c for c in data.get("columns",[]) if c.strip().casefold() in ALIASES]
    return matches[0] if len(matches)==1 else None

def build(parsed,columns):
    """Explicit field mapping, local source list, deterministic IDs, no content silently cut."""
    records=[]; summaries=[]
    if len(parsed)!=len(columns) or not 1<=len(parsed)<=MAX_FILES: raise ValueError("文件映射不完整。")
    for fi,(d,col) in enumerate(zip(parsed,columns),1):
        if d["kind"]=="table":
            if col not in d["columns"]: raise ValueError("请选择实际评论/文本列。")
            units=[(r["location"]+" · "+col,r["values"][col]) for r in d["rows"]]
        else: units=d["units"]
        n=empty=dups=0;seen=set()
        for i,(loc,raw) in enumerate(units,1):
            s=line(raw)
            if not s: empty+=1;continue
            if s in seen:dups+=1
            seen.add(s);n+=1
            records.append({"id":f"F{fi:02d}R{i:04d}","file":d["name"],"sha256":d["sha256"],"location":loc,"original":raw,"text":s})
        if not n: raise ValueError(f"第 {fi} 个文件没有非空文本。")
        summaries.append({"file":d["name"],"count":len(units),"valid":n,"blank":empty,"duplicate_text":dups,"note":d.get("note","仅选定文本列；不等于整个表格分析。")})
    if len(records)>MAX_ROWS: raise ValueError("所有文件合计超过 20,000 个有效片段。")
    texts=[]
    for fi,(d,s) in enumerate(zip(parsed,summaries),1):
        # File names and locations are retained in local index, not sent to provider.
        texts.append(f"【文件 F{fi:02d}；非空片段 {s['valid']}；空白 {s['blank']}；重复文本 {s['duplicate_text']}（保留）；片段非人数】")
        texts.extend(r["id"]+"："+r["text"] for r in records if r["id"].startswith(f"F{fi:02d}R"))
    return {"records":records,"summaries":summaries,"material":"\n".join(texts)}

def normalize_paste(text):
    rows=[x for x in text.splitlines() if x.strip()]
    if not rows:return ""
    if len(rows)>MAX_ROWS: raise ValueError("超过 20,000 个片段。")
    matched=[ID_RE.match(x) for x in rows]
    if all(m and any(c.isdigit() for c in m.group(1)) for m in matched):
        ids=[m.group(1) for m in matched]
        if len(ids)!=len(set(ids)):raise ValueError("原文证据编号重复。")
        if any(not m.group(2).strip() for m in matched):raise ValueError("证据编号后缺少原文。")
        return "\n".join(f"{m.group(1)}：{line(m.group(2))}" for m in matched)
    return "\n".join(f"P{i:04d}：{line(x)}" for i,x in enumerate(rows,1))

def ensure_budget(material):
    if len(material)>LIMITS["research_materials"]:
        raise ValueError(f"资料 {len(material):,} 字符，超过 {LIMITS['research_materials']:,}。未截断、未提交；请拆分或提供本地统计汇总。")
    return material
