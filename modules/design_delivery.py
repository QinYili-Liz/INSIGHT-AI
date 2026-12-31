"""Offline deliverables for research-design results; never submit or infer responses."""
import io, json, re, zipfile
from html import escape
from xml.sax.saxutils import escape as xe
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

def s(x):
    return "" if x is None else (json.dumps(x,ensure_ascii=False) if isinstance(x,(list,dict)) else str(x))
def rows(d,k):
    return [r for r in d.get(k,[]) if isinstance(r,dict)]
def qtype(q):
    t=s(q.get("question_type")).lower()
    if any(x in t for x in ("matrix","矩阵")):return "matrix"
    if any(x in t for x in ("multiple","multi","多选","checkbox")):return "multi"
    if any(x in t for x in ("open","text","开放","填空")):return "text"
    if q.get("options"):return "single"
    if q.get("scale_min") is not None and q.get("scale_max") is not None:return "scale"
    return "unknown"
def scale_choices(q):
    lo,hi=q.get("scale_min"),q.get("scale_max")
    if type(lo)!=int or type(hi)!=int or not 0<=hi-lo<=20:return []
    labels={int(n):label.strip() for n,label in re.findall(r"(?:^|[，,；;\n])\s*(\d+)\s*[=＝]\s*([^，,；;\n]+)",s(q.get("coding_rule")))}
    out=[(n,labels.get(n,str(n))) for n in range(lo,hi+1)]
    for n,label in labels.items():
        if n not in range(lo,hi+1) and re.search(r"不适用|不知道|not applicable",label,re.I):out.append((n,label))
    return out

def fields(d):
    out=[]; used={"response_id"}
    dictionaries={s(x.get("question_id")):x for x in rows(d,"variable_dictionary")}
    def add(name,q,label,typ,codes):
        base=name or "field"; name=base; i=2
        while name in used:name=base+"_"+str(i);i+=1
        used.add(name)
        v=dictionaries.get(s(q.get("question_id")),{})
        out.append([name,s(q.get("question_id")),label,typ,codes,s(v.get("missing_code")),s(q.get("coding_rule")),s(q.get("skip_logic"))])
    for i,q in enumerate(rows(d,"questionnaire"),1):
        name=s(q.get("variable_name")) or "q"+str(i); label=s(q.get("question_text")); typ=qtype(q); opts=q.get("options") or []
        if typ in ("multi","matrix"):
            for j,opt in enumerate(opts,1):
                add(name+("_o" if typ=="multi" else "_m")+f"{j:02}",q,label+" / "+s(opt),"binary" if typ=="multi" else "matrix item","0/1（仅建议；未答留空）" if typ=="multi" else f'{s(q.get("scale_min"))}–{s(q.get("scale_max"))}；按原量表确认')
                if typ=="multi" and re.search(r"其他|other",s(opt),re.I):add(name+f"_other_{j:02}",q,"其他说明","text","")
        else:
            add(name,q,label,typ," / ".join(map(s,opts)) or (f'{s(q.get("scale_min"))}–{s(q.get("scale_max"))}' if typ=="scale" else ""))
            if any(re.search(r"其他|other",s(x),re.I) for x in opts):add(name+"_other",q,"其他说明","text","")
    return out
def audit(d):
    warnings=[]
    if d.get("research_mode")=="survey_design":
        qs=rows(d,"questionnaire")
        if not qs:warnings.append("未找到问卷题目。")
        if not any("同意" in s(q.get("question_text")) or "consent" in s(q.get("question_text")).lower() for q in qs):warnings.append("未找到显式知情同意题；正式发放前须确认同意、退出及数据用途。")
        for q in qs:
            i=s(q.get("question_id")); t=qtype(q); text=s(q.get("question_text")); opts=q.get("options") or []
            if t=="unknown":warnings.append(i+" 题型或选项未明确。")
            if t in ("matrix","multi") and not opts:warnings.append(i+" 缺少可拆分子项。")
            if t=="multi" and any(re.search(r"不记得|不知道|均无|没有|none|not sure",s(o),re.I) for o in opts):warnings.append(i+" 多选含排他选项，需在问卷平台配置互斥。")
            if re.search(r"NPS|净推荐",text+" "+s(q.get("analysis_method")),re.I) and (q.get("scale_min"),q.get("scale_max"))!=(0,10):warnings.append(i+" NPS 必须核对 0–10 推荐量表；不可把其他量表称为 NPS。")
            if t in ("matrix","scale") and (q.get("scale_min") is None or q.get("scale_max") is None):warnings.append(i+" 缺量表范围。")
            if q.get("skip_logic"):warnings.append(i+" 跳题需逐条人工验证；预览不执行跳转。")
        warnings.append("人工复核：品牌/品类口径、双重问题、选项互斥且穷尽、量表端点、IPA 同一配对题项，以及抽样与统计推断。")
    else:
        g=rows(d,"interview_guide")
        mins=[q.get("estimated_minutes") for q in g]
        if g and all(type(n) in (int,float) and 0<=n<=180 for n in mins):
            total=sum(mins); warnings.append(f"逐题建议时长合计 {total:g} 分钟（另预留同意、过渡和结束时间）。")
            def durations(obj):
                if isinstance(obj,dict):
                    for k,v in obj.items():
                        if ("duration" in k.lower() or "时长" in k) and type(v) in (int,float):yield v
                        elif ("duration" in k.lower() or "时长" in k) and isinstance(v,str) and re.fullmatch(r"\d+(?:\.\d+)?(?:\s*分钟)?",v.strip()):yield float(v.strip().removesuffix("分钟").strip())
                        else:yield from durations(v)
                elif isinstance(obj,list):
                    for v in obj:yield from durations(v)
            for declared in set(durations(d.get("methodology",{}))):
                if declared!=total:warnings.append(f"研究方法时长 {declared:g} 与逐题合计 {total:g} 不一致，须调整。")
        else:warnings.append("访谈逐题时长不完整，需要人工核对。")
        warnings.append("人工复核：招募筛选、退出和录音单独同意、避免诱导、反例、去标识化和编码方法。")
    return warnings

def title(d):return s(d.get("research_context",{}).get("research_topic")) or "研究设计"
def intro():return ["【草案 · 未正式发放】","研究组织者：[填写]；联系方式：[填写]","研究目的、预计用时、资料用途、保存期限和退出方式：[由研究负责人确认]","参加完全自愿；请先阅读上述说明。录音须另行征求同意。"]
def lines(d):
    survey=d.get("research_mode")=="survey_design"; out=[title(d)]+intro()
    for q in rows(d,"questionnaire" if survey else "interview_guide"):
        out+=["",s(q.get("question_id"))+" "+s(q.get("question_text"))]
        if survey:
            typ=qtype(q)
            if typ=="multi":out.append("（可多选）")
            if typ in ("matrix","scale"):out.append("量表："+ "；".join(f"{n}={label}" for n,label in scale_choices(q))+"（核对端点）")
            for o in q.get("options") or []:out.append("□ "+s(o) if typ!="matrix" else s(o)+"：________")
            if typ in ("text","scale","unknown"):out.append("答：________"+(" （量表 "+s(q.get("scale_min"))+"–"+s(q.get("scale_max"))+"；确认端点）" if typ=="scale" else ""))
            if q.get("skip_logic"):out.append("跳题（待配置）："+s(q["skip_logic"]))
        else:
            out+=["建议时长："+s(q.get("estimated_minutes"))+" 分钟","追问："+ "；".join(map(s,q.get("probes") or [])),"现场笔记：______________________________________","________________________________________________"]
    return out
def docx(d):
    # Minimal OOXML; every string escaped, no macros or external links.
    b=io.BytesIO()
    ns="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    def p(t):return '<w:p><w:pPr><w:spacing w:after="110"/></w:pPr><w:r><w:t xml:space="preserve">'+xe(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]","",t))+'</w:t></w:r></w:p>'
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",f'<w:document xmlns:w="{ns}"><w:body>'+''.join(map(p,lines(d)))+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1100" w:bottom="1100" w:left="1100" w:right="1100"/></w:sectPr></w:body></w:document>')
    return b.getvalue()
def workbook(d):
    w=Workbook();w.remove(w.active)
    def sheet(name,header,data=()):
        ws=w.create_sheet(name)
        for row in [header]+list(data):
            vals=[s(x) for x in row]
            if any(len(x)>32767 for x in vals):raise ValueError("Excel 单元格超长，不自动截断。")
            ws.append([re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]"," ",x) for x in vals])
            for c in ws[ws.max_row]:c.data_type="s";c.alignment=Alignment(wrap_text=True,vertical="top")
        for c in ws[1]:c.font=Font(bold=True,color="FFFFFF");c.fill=PatternFill("solid",fgColor="197C80")
        ws.freeze_panes="A2";ws.auto_filter.ref=ws.dimensions
        for col in ws.columns:ws.column_dimensions[col[0].column_letter].width=28
    if d.get("research_mode")=="survey_design":
        f=fields(d);sheet("答卷录入",["response_id"]+[r[0] for r in f]);sheet("字段字典",["字段","题号","题目或子项","类型","取值建议（待确认）","缺失","原编码","跳题"],f)
    else:
        sheet("现场访谈记录",["匿名受访者ID","时间","题号","原文","观察笔记","录音同意（单独）"],[["","",q.get("question_id"),"","",""] for q in rows(d,"interview_guide")])
        sheet("编码模板",["片段ID","匿名ID","原文","编码","主题","反例","分析备忘"])
    sheet("发布前核查",["核查事项"],[[x] for x in audit(d)])
    f=io.BytesIO();w.save(f);w.close();return f.getvalue()
def preview(d):
    survey=d.get("research_mode")=="survey_design"; h=[]
    for i,q in enumerate(rows(d,"questionnaire" if survey else "interview_guide")):
        h.append("<section><h2>"+escape(s(q.get("question_id"))+" "+s(q.get("question_text")))+"</h2>")
        typ=qtype(q);opts=q.get("options") or []
        if survey and typ in ("single","multi"):
            for o in opts:h.append(f'<label><input type="{"checkbox" if typ=="multi" else "radio"}" name="q{i}"> {escape(s(o))}</label>')
            if any(re.search(r"其他|other",s(o),re.I) for o in opts):h.append('<textarea aria-label="其他说明" placeholder="其他说明（如适用）"></textarea>')
        elif survey and typ=="matrix":
            lo,hi=q.get("scale_min"),q.get("scale_max")
            for j,o in enumerate(opts):
                h.append("<p>"+escape(s(o))+"</p>")
                if type(lo)==int and type(hi)==int and 0<=hi-lo<=10:
                    for n,label in scale_choices(q):h.append(f'<label class="inline"><input type="radio" name="q{i}m{j}"> {n} {escape(label)}</label>')
                else:h.append('<textarea aria-label="回答"></textarea>')
        elif survey and typ=="scale":
            lo,hi=q.get("scale_min"),q.get("scale_max")
            if type(lo)==int and type(hi)==int and 0<=hi-lo<=10:
                for n,label in scale_choices(q):h.append(f'<label class="inline"><input type="radio" name="q{i}"> {n} {escape(label)}</label>')
            else:h.append('<textarea aria-label="回答"></textarea>')
        else:
            if not survey:h.append("<p>追问："+escape("；".join(map(s,q.get("probes") or [])))+"</p>")
            h.append('<textarea aria-label="回答或笔记"></textarea>')
        h.append("</section>")
    return '<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'"><title>'+escape(title(d))+'</title><style>body{font:16px/1.7 system-ui;background:#f1f5f6;color:#183344;margin:auto;max-width:760px;padding:24px}header,section{background:white;padding:22px;margin:16px 0;border-radius:12px}h2{font-size:18px}label{display:block;padding:5px}.inline{display:inline-block}textarea{width:95%;min-height:72px}small{color:#52666b}@media print{body{background:white}section{break-inside:avoid}}</style><header><h1>'+escape(title(d))+'</h1><p>'+ '</p><p>'.join(map(escape,intro()))+'</p><small>仅本机预览，不收集或保存答卷；未实施跳题、互斥及校验。</small></header>'+''.join(h)+'</html>'

def import_workbook(data):
    """Recover design fields from INSIGHT AI's own prior report, not arbitrary Excel."""
    from openpyxl import load_workbook
    from modules.material_intake import checked_zip
    from modules.research_studio_report import FIELDS
    if not 0<len(data)<=8*1024*1024:raise ValueError("报告上限 8 MiB。")
    checked_zip(data)
    w=load_workbook(io.BytesIO(data),read_only=True,data_only=True,keep_links=False)
    reverse={v:k for k,v in FIELDS.items()}
    try:
        found={n.split("_",1)[-1]:w[n] for n in w.sheetnames if re.match(r"^\d+_",n)}
        if "审核状态" not in found or "研究背景" not in found:raise ValueError("不是可识别的 INSIGHT AI 报告工作簿。")
        def get(label):
            ws=found.get(label)
            if ws is None:return []
            if ws.max_row>2000 or ws.max_column>100:raise ValueError("报告工作表尺寸过大。")
            it=ws.iter_rows(values_only=True);head=next(it,[])
            vals=[]
            for row in it:
                r={}
                for k,v in zip(head,row):
                    if not isinstance(k,str):continue
                    key=reverse.get(k,k)
                    if v=="未提供":v=None
                    if isinstance(v,str) and v.strip()[:1] in ("[","{"):
                        try:v=json.loads(v)
                        except ValueError:pass
                    if key=="required" and isinstance(v,str) and v in ("True","False"):v=v=="True"
                    r[key]=v
                vals.append(r)
            return vals
        status=get("审核状态")
        if status and "结构错误" in s(status[0]):raise ValueError("原报告结构错误。")
        q=get("调查问卷");g=get("访谈提纲")
        if bool(q)==bool(g):raise ValueError("无法识别单一问卷或访谈设计。")
        for r in q+g:
            if not isinstance(r.get("question_text"),str):raise ValueError("缺少题目正文。")
            for key in ("options","probes"):
                if key in r and r[key] is not None and not isinstance(r[key],list):raise ValueError("选项或追问格式无法恢复。")
        def obj(label):return {reverse.get(s(r.get("字段")),s(r.get("字段"))):r.get("内容") for r in get(label)}
        return {"research_mode":"survey_design" if q else "interview_design","questionnaire":q,"interview_guide":g,"research_context":obj("研究背景"),"methodology":obj("研究方法"),"variable_dictionary":get("变量字典")}
    finally:w.close()
