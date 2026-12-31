"""Lossless local partitioning. No model execution or automatic synthesis."""
import io,zipfile,json,hashlib
def plan(text,limit=15000):
    if not 1<=limit<=20000:raise ValueError("无效批次上限。")
    out=[]; current=""
    for line in text.splitlines(keepends=True):
        if len(line)>limit:raise ValueError("存在超长单个证据片段；请按原文边界人工拆分，不会截断。")
        if len(current)+len(line)>limit:out.append(current);current=""
        current+=line
    if current:out.append(current)
    assert "".join(out)==text
    return out
def export(parts):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        meta=[]
        for i,t in enumerate(parts,1):
            name=f"batch_{i:03}.txt";raw=t.encode("utf-8");z.writestr(name,raw);meta.append({"file":name,"characters":len(t),"sha256":hashlib.sha256(raw).hexdigest()})
        z.writestr("batch_manifest.json",json.dumps(meta,ensure_ascii=False,indent=2))
    return b.getvalue()
