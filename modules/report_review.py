"""Conservative offline summary and reference checks; never rewrite model statements."""
import re

def reference_review(d,known_records=None):
    if d.get("research_mode")!="qualitative_analysis": return [],[]
    def index(key,idkey):
        return {x[idkey]:x for x in d.get(key,[]) if isinstance(x,dict) and isinstance(x.get(idkey),str)}
    codes=index("qualitative_codes","code_id")
    themes=index("qualitative_themes","theme_id")
    findings=index("business_findings","finding_id")
    records={c.get("source_record_id") for c in codes.values() if isinstance(c.get("source_record_id"),str)}
    if known_records is not None: records.update(known_records)
    rows=[]; warnings=[]
    def refs_of(value): return value if isinstance(value,list) else []
    def resolve(ref,allow_findings=False):
        if ref in codes: return {r for r in [codes[ref].get("source_record_id")] if isinstance(r,str)}
        if ref in themes: return {codes[c]["source_record_id"] for c in refs_of(themes[ref].get("code_ids")) if isinstance(c,str) and c in codes and isinstance(codes[c].get("source_record_id"),str)}
        if allow_findings and ref in findings:
            out=set()
            for r in refs_of(findings[ref].get("evidence_ids")):
                if isinstance(r,str): out.update(resolve(r))
            return out
        if ref in records: return {ref}
        return set()
    def add(label,ident,refs,text,allow_findings=False,record_only=False):
        valid=isinstance(refs,list) and all(isinstance(r,str) for r in refs)
        refs=refs if valid else []
        resolved=set(); unknown=[]
        for r in refs:
            found=({r} if r in records else set()) if record_only else resolve(r,allow_findings)
            if found: resolved.update(found)
            else: unknown.append(r)
        # Only detect explicit identifiers already present in the supplied/coded records.
        explicit=set(re.findall(r"[A-Za-z][A-Za-z0-9_-]*",text)) & records
        missing=sorted(explicit-resolved)
        issues=[]
        if not valid: issues.append("引用格式无效")
        if not refs and not record_only: issues.append("未列证据编号")
        if unknown: issues.append("编号未能解析："+", ".join(unknown))
        if missing: issues.append("正文明确提及但引用未覆盖："+", ".join(missing))
        if issues: warnings.append(f"{label} {ident}："+"；".join(issues))
        rows.append({"类别":label,"条目编号":ident,"原报告引用":refs,"解析到的原文编号":sorted(resolved),"检查结论":"；".join(issues) or ("编号可解析（非语义核验）" if refs else "未列引用，人工确认")})
    for i,x in enumerate(d.get("counterevidence",[]),1):
        add("反例检查",str(i),x.get("source_record_ids",[]),str(x.get("description",""))+" "+str(x.get("impact","")),record_only=True)
    for k,label,key,field in [("business_findings","商业发现","finding_id","statement"),("strategy_recommendations","策略建议","strategy_id","recommendation")]:
        for i,x in enumerate(d.get(k,[]),1):
            add(label,x.get(key) or str(i),x.get("evidence_ids"),str(x.get(field,"")),allow_findings=k=="strategy_recommendations")
    return rows,warnings

def decision_summary(d,v):
    """Extract only existing result fields, without inventing rankings or metrics."""
    ctx=d.get("research_context",{})
    dq=d.get("data_quality",{})
    mode=d.get("research_mode")
    rows=[{"类别":"研究背景","编号":"","内容":ctx.get("research_topic"),"证据编号":[],"证据边界 / 验证方式":ctx.get("research_objective")},
          {"类别":"使用边界","编号":"","内容":"模型整理，不是独立实证结论；条目按原顺序展示，未自动排序。","证据编号":[],"证据边界 / 验证方式":"先核对资料、原文及研究限制，再决策。"}]
    _,notes=reference_review(d)
    if notes or v.get("warnings"):
        rows.append({"类别":"审核提醒","编号":"","内容":list(dict.fromkeys(v.get("warnings",[])+notes)),"证据编号":[],"证据边界 / 验证方式":"须人工复核，保留原报告内容"})
    if dq.get("issues"):
        rows.append({"类别":"资料限制","编号":"","内容":dq["issues"],"证据编号":[],"证据边界 / 验证方式":"以数据质量章节为准"})
    if mode in ("survey_design","interview_design"):
        rows.append({"类别":"设计草案","编号":"","内容":"仅供研究执行准备；尚未收集样本或得出研究结果。","证据编号":[],"证据边界 / 验证方式":"试填/试访并审核后使用"})
    for x in d.get("business_findings",[]):
        rows.append({"类别":"商业发现（模型解释）","编号":x.get("finding_id"),"内容":x.get("statement"),"证据编号":x.get("evidence_ids",[]),"证据边界 / 验证方式":{"证据等级":x.get("evidence_level"),"局限":x.get("limitation")}})
    for x in d.get("strategy_recommendations",[]):
        rows.append({"类别":"待验证策略","编号":x.get("strategy_id"),"内容":x.get("recommendation"),"证据编号":x.get("evidence_ids",[]),"证据边界 / 验证方式":{"验证方式":x.get("validation_method"),"KPI":x.get("kpi_definition"),"建议目标":x.get("proposed_target"),"风险":x.get("risks")}})
    if d.get("research_limitations"):
        rows.append({"类别":"研究局限","编号":"","内容":d["research_limitations"],"证据编号":[],"证据边界 / 验证方式":"不将小样本描述外推至总体"})
    if d.get("next_steps"):
        rows.append({"类别":"下一步","编号":"","内容":d["next_steps"],"证据编号":[],"证据边界 / 验证方式":"先验证后实施"})
    def readable(value):
        if value is None: return "未提供"
        if isinstance(value,list): return "\n".join(readable(x) for x in value) or ""
        if isinstance(value,dict): return "\n".join(str(k)+"："+readable(x) for k,x in value.items())
        return str(value)
    for row in rows:
        refs=row["证据编号"]
        row["证据编号"]="、".join(str(x) for x in refs) if isinstance(refs,list) else readable(refs)
        for k in ("内容","证据边界 / 验证方式"):
            row[k]=readable(row[k])
    return rows
