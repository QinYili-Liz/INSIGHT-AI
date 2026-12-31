"""Safe offline report generation for the fixed V0.8.2 research contract."""
import json, math, html, io, re
from modules.report_review import reference_review, decision_summary
from collections import OrderedDict
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from modules.report_visuals import is_trend, trend_html, STYLE
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

SECTIONS=OrderedDict([
 ("research_context","研究背景"),("data_quality","数据质量"),("research_questions","研究问题"),
 ("research_hypotheses","研究假设"),("methodology","研究方法"),("questionnaire","调查问卷"),
 ("variable_dictionary","变量字典"),("interview_guide","访谈提纲"),("analysis_plan","分析计划"),
 ("descriptive_findings","描述统计"),("cross_analysis_findings","交叉分析"),
 ("satisfaction_and_intention","满意度与意愿"),("importance_performance","重要性与表现"),
 ("qualitative_codes","定性编码"),("qualitative_themes","研究主题"),("counterevidence","反例检查记录"),
 ("business_findings","商业发现"),("strategy_recommendations","策略建议"),
 ("quality_review","模型自检"),("research_limitations","研究局限"),("next_steps","下一步")])
FIELDS={"question_id":"题号","question_text":"问题","question":"研究问题","variable_name":"变量","options":"选项",
 "skip_logic":"跳题逻辑","coding_rule":"编码规则","probes":"追问","purpose":"目的","estimated_minutes":"建议分钟",
 "name":"名称","quote":"原文","interpretation":"解释","metric":"指标","value":"数值","unit":"单位",
 "valid_n":"有效样本","numerator":"分子","denominator":"分母","source":"来源","verification_status":"核验说明",
 "limitation":"局限","description":"说明","source_record_id":"原文编号","theme_id":"主题编号","code_id":"编码编号",
 "research_topic":"研究主题","brand_name":"品牌","market_scope":"研究市场","research_objective":"研究目的","target_population":"目标人群"}
FIELDS.update({
 "decision_use":"业务决策用途","hypothesis_id":"假设编号","hypothesis":"研究假设","research_question_ids":"关联研究问题编号",
 "status":"状态","validation_method":"验证方法","question_type":"题型","measurement_level":"测量尺度","scale_min":"量表最小值","scale_max":"量表最大值","required":"是否必答","analysis_method":"分析方法","data_type":"数据类型","valid_values":"有效取值","missing_code":"缺失值编码","section":"访谈环节","method":"方法","metric_definition":"指标定义","required_variables":"所需变量","validation_requirement":"验证要求",
 "definition":"编码定义","participant_id":"匿名受访者编号","code_ids":"关联编码编号","source_record_ids":"关联原文编号","evidence_level":"证据等级","impact":"影响","evidence_ids":"证据编号","finding_id":"发现编号","statement":"商业发现内容","strategy_id":"策略编号","recommendation":"建议内容","assumption":"策略假设","kpi_definition":"KPI 指标定义","proposed_target":"建议目标（待验证）","risks":"风险","issues":"问题清单","sample_size":"资料量（口径见说明）","valid_sample_size":"有效资料量（口径见说明）","source_notes":"资料来源说明","approach":"研究路径","coding_process":"编码过程","evidence_standard":"证据标准","validation_requirements":"后续核验要求","duration_minutes":"访谈时长（分钟）",
 "provider":"模型服务商","requested_model":"请求模型","reported_model":"返回模型","max_output_tokens":"最大输出 Token","prompt_sha256":"提示词哈希","response_id":"响应编号","usage":"Token 用量","cost_note":"费用说明"
})

STATUS={"structure_checked":"结构校验通过","review_required":"需审核","failed":"结构错误","completed":"已完成","insufficient_data":"资料不足","invalid_mode":"模式无效"}
def txt(v):
    if v is None: return "未提供"
    if isinstance(v,(dict,list)): return json.dumps(v,ensure_ascii=False,indent=1)
    return str(v)
def check(d,v):
    if v.get("status")=="failed" or not isinstance(d,dict): raise ValueError("结构错误：仅允许原始JSON导出")
def rows(value):
    if isinstance(value,dict): return [{"字段":FIELDS.get(k,k),"内容":txt(v)} for k,v in value.items()]
    if isinstance(value,list): return [dict(x) if isinstance(x,dict) else {"内容":x} for x in value]
    return [{"内容":value}]
def metrics(d):
    out=[]
    for key in ("descriptive_findings","cross_analysis_findings","satisfaction_and_intention","importance_performance"):
        for x in d.get(key,[]):
            v=x.get("value")
            if type(v) in (int,float) and math.isfinite(v):
                out.append({"指标":str(x.get("metric") or x.get("finding_id") or "未命名"),"数值":v,"单位":str(x.get("unit") or "未说明"),"有效n":x.get("valid_n"),"核验说明":x.get("verification_status") or "未说明","来源":x.get("source"),"局限":x.get("limitation"),"section":key})
    return out
def chart_groups(d,v):
    check(d,v)
    a=v.get("retail_numeric_audit")
    if a: return a["charts"]
    groups=[]
    if d.get("research_mode")=="quantitative_analysis":
        for unit in ("%", "分"):
            r=[x for x in metrics(d) if x["单位"]==unit and (0<=x["数值"]<=100 if unit=="%" else x["数值"]>=0)]
            for x in r:
                groups.append(("模型报告单项指标 · "+x["指标"],unit,[x]))
    if d.get("research_mode")=="qualitative_analysis":
        r=[{"指标":str(x.get("name") or x.get("theme_id")),"数值":len(set(x.get("code_ids",[]))),"单位":"编码数","核验说明":"编码条目数，不是人数或市场占比"} for x in d.get("qualitative_themes",[])]
        if r: groups.append(("主题关联编码数（非人数）","编码数",r))
    return groups
def design_notes(d):
    # Advisory for the validated fixture; generic checks do not pretend to simulate a survey platform.
    notes=[]
    if d.get("research_mode")=="survey_design":
        notes.append("正式发放前必须在问卷平台验证跳题、选项互斥、结构性缺失、测量口径和样本资格。")
        for q in d.get("questionnaire",[]):
            opts=q.get("options",[])
            if any("不不满意" in str(x) for x in opts): notes.append(str(q.get("question_id"))+"：中性满意度选项疑似重复否定，需人工修订。")
            if q.get("variable_name")=="pain_timing" and any("决定之前" in str(x) for x in opts) and any("仍在考虑" in str(x) for x in opts): notes.append(str(q.get("question_id"))+"：未决定与决定前选项可能重叠，需互斥定义。")
        if any(q.get("variable_name")=="brand_stage" for q in d.get("questionnaire",[])): notes.append("检查品牌购买史与最近一次成交状态的矛盾路径，例如过去一年未购买但最近一笔成交。")
    if d.get("research_mode")=="interview_design": notes.append("正式执行前需试访、确认招募配额和访谈语言，并逐次核对匿名原文。")
    return notes
def sections(d,v):
    result=[("审核状态",[{"模型状态":STATUS.get(d.get("execution_status"),d.get("execution_status")),"本地状态":STATUS.get(v["status"],v["status"]),"说明":"模型自检与结构校验不是实证审核"}])]
    for k,label in SECTIONS.items():
        if d.get(k): result.append((label,rows(d[k])))
    if v.get("warnings") or design_notes(d): result.append(("审核提示",rows(v.get("warnings",[])+design_notes(d))))
    if v.get("provider_metadata"):result.insert(1,("模型调用记录",rows(v["provider_metadata"])))
    a=v.get("retail_numeric_audit")
    if a:
        result.insert(1,("本地数值核验",rows({k:val for k,val in a.items() if k not in ("rows","references","charts","kpis")})))
        if a["rows"]:result.insert(2,("逐项数值核验",a["rows"]))
        if a["references"]:result.append(("证据编号检查",a["references"]))
    if v.get("evidence"): result.append(("原文自动核验",rows(v["evidence"])))
    links,notes=reference_review(d)
    if links: result.append(("证据引用检查",links))
    if notes: result.append(("引用复核提示",rows(notes)))
    return result
def keys(rs): return list(dict.fromkeys(k for r in rs for k in r))
def make_html(d,v):
    check(d,v)
    e=lambda x:html.escape(txt(x),quote=True)
    blocks=[]
    ctx=d.get("research_context",{})
    mode=d.get("research_mode")
    keysets={"survey_design":[("问卷题目","questionnaire"),("变量字典","variable_dictionary"),("研究问题","research_questions")],"interview_design":[("访谈提纲","interview_guide"),("研究问题","research_questions"),("研究假设","research_hypotheses")],"qualitative_analysis":[("定性编码（非人数）","qualitative_codes"),("研究主题","qualitative_themes"),("反例检查记录","counterevidence")],"quantitative_analysis":[("描述指标","descriptive_findings"),("交叉分析条目","cross_analysis_findings"),("满意度与意愿条目","satisfaction_and_intention")]}
    badges=[("模型状态",STATUS.get(d.get("execution_status"),d.get("execution_status"))),("本地校验",STATUS.get(v["status"],v["status"]))]
    if not v.get("retail_numeric_audit"):badges += [(label,len(d.get(k,[]))) for label,k in keysets.get(mode,[])]
    blocks.append("<section><h2>研究总览</h2><p>"+e(ctx.get("research_objective"))+"</p><p>范围："+e(ctx.get("market_scope"))+" · "+e(ctx.get("target_population"))+"</p><div class='kpis'>"+''.join("<div><small>"+e(k)+"</small><strong>"+e(x)+"</strong></div>" for k,x in badges)+"</div><p class='notice'>资料状态："+e(d.get("data_quality",{}).get("status"))+"。"+e("结构通过不代表结论已实证验证。")+"</p></section>")
    if mode in ("survey_design","interview_design"):
        from modules.design_delivery import audit as design_audit, fields as design_fields
        qs=d.get("questionnaire" if mode=="survey_design" else "interview_guide",[])
        blocks.append("<section><h2>研究执行概要（草案）</h2>"+("<p>展开后的建议录入字段："+str(len(design_fields(d)))+"</p>" if mode=="survey_design" else "")+''.join("<article><strong>"+e(q.get("question_id"))+" · "+e(q.get("question_text"))+"</strong><p>"+e(q.get("options") if mode=="survey_design" else q.get("probes"))+"</p></article>" for q in qs)+"<h3>执行前核查</h3><ul>"+''.join("<li>"+e(x)+"</li>" for x in design_audit(d))+"</ul></section>")
    a=v.get("retail_numeric_audit")
    if a:
        badges={"matched":"已支持指标均与本地汇总匹配","partial":"部分指标尚未支持","mismatch":"存在数值或引用差异","source_unmatched":"原输入未匹配本地汇总"}
        blocks.append("<section><h2>本地核验与决策总览</h2><p class='notice'>"+e(badges[a["status"]])+" · "+e(a["note"])+"</p><div class='kpis'>"+''.join("<div><small>"+e(k)+"</small><strong>"+e(x)+"</strong></div>" for k,x in a["kpis"])+"</div></section>")
    for field,title,key in [("business_findings","核心商业发现","statement"),("strategy_recommendations","待验证策略","recommendation")]:
        if d.get(field):
            blocks.append("<section><h2>"+title+"（模型解释，须人工审核）</h2>"+''.join("<article><strong>"+e(x.get(key))+"</strong><p>证据编号："+e(x.get("evidence_ids"))+"</p><p>"+e(x.get("limitation") or {"验证方法":x.get("validation_method"),"KPI 指标":x.get("kpi_definition"),"目标":x.get("proposed_target"),"风险":x.get("risks")})+"</p></article>" for x in d[field])+"</section>")
    for title,unit,group in chart_groups(d,v):
        if is_trend(title):
            blocks.append("<section class='chart'><h2>"+e(title)+"</h2><p>单位："+e(unit)+" · 来源：匹配的本地 Python 汇总。</p>"+trend_html(title,unit,group)+"</section>")
            continue
        top=100 if unit=="%" else max([abs(x["数值"]) for x in group]+[1])
        blocks.append("<section class='chart'><h2>"+e(title)+"</h2><p>单位："+e(unit)+"；"+("来源：匹配的本地 Python 汇总。" if a else "模型报告值，未做独立实证核验。")+" 编码数不是人数；边界月可能不完整。</p>"+''.join("<div class='barrow'><span>"+e(x["指标"])+"</span><div class='track'><div class='bar' style='width:"+str(max(0,min(100,x["数值"]/top*100)))+"%'></div></div><b>"+e(f'{x["数值"]:,.4f}'.rstrip("0").rstrip("."))+" "+e(unit)+"</b></div>" for x in group)+"<small>横轴 0 至 "+e(f"{top:,.4f}".rstrip("0").rstrip("."))+" "+e(unit)+"</small></section>")
    for field,title in (("research_limitations","决策前须注意的限制"),("next_steps","下一步验证")):
        if d.get(field): blocks.append("<section><h2>"+title+"</h2><ul>"+''.join("<li>"+e(x)+"</li>" for x in d[field])+"</ul></section>")
    links,notes=reference_review(d)
    if notes: blocks.append("<section><h2>引用复核提示</h2><ul>"+''.join("<li>"+e(x)+"</li>" for x in notes)+"</ul><p>编号检查不能证明语义或因果；原模型结果保持不变。</p></section>")
    blocks.append("<section><h2>证据与方法附录</h2><p>展开所需章节查看逐项记录；打印完整报告前请展开附录。</p></section>")
    for title,rs in sections(d,v):
        # Vertical cards retain long wording without forcing wide tables on printed pages.
        blocks.append("<details class='appendix'><summary>"+e(title)+"</summary>"+''.join("<article>"+''.join("<div class='entry'><b>"+e(FIELDS.get(k,k))+"</b><span>"+e(val)+"</span></div>" for k,val in row.items())+"</article>" for row in rs)+"</details>")
    topic=d.get("research_context",{}).get("research_topic","专业研究报告")
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>INSIGHT AI 专业研究报告</title><style>
body{margin:0;background:#eef2f6;color:#192c3d;font:15px/1.65 'Microsoft Yahei',Arial,sans-serif} main{max-width:1050px;margin:auto;padding:32px} header{background:#17354c;color:white;padding:30px;border-radius:10px}h1{font-size:28px;line-height:1.3;margin:8px 0}h2{border-bottom:2px solid #c0d4dc;padding-bottom:8px;color:#17354c}section{background:white;padding:20px 24px;margin:18px 0;border-radius:8px}article{border-top:1px solid #dbe3e9;padding:10px 0}.entry{display:grid;grid-template-columns:minmax(110px,22%) 1fr;gap:16px;padding:4px 0}.entry span{white-space:pre-wrap;overflow-wrap:anywhere}table{width:100%;border-collapse:collapse}td,th{border:1px solid #dbe3e9;text-align:left;padding:8px;overflow-wrap:anywhere}th{background:#e7eff3}footer{font-size:12px;color:#536b7b}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.kpis>div{background:#edf5f6;border-left:4px solid #197c80;border-radius:5px;padding:12px}.kpis strong{display:block;font-size:24px;color:#17354c}.notice{padding:12px;background:#fff6da;border-left:4px solid #ca9a36}.barrow{display:grid;grid-template-columns:minmax(100px,30%) 1fr minmax(100px,22%);gap:10px;align-items:center;margin:8px 0;font-size:13px}.track{background:#e8eef1;height:19px;border-radius:3px}.bar{background:#29778d;height:100%;border-radius:3px;print-color-adjust:exact;-webkit-print-color-adjust:exact}.barrow b{text-align:right}.chart{break-inside:avoid}.appendix{border-top:3px solid #d7e3e8} @media print{body{background:white}main{padding:0}section{padding:8px 0}header{background:white;color:black;padding:0}h2{break-after:avoid}article{break-inside:auto}.entry{break-inside:avoid}}@media(max-width:600px){main{padding:12px}.entry{grid-template-columns:1fr;gap:0}section{padding:15px}}
"""+STYLE+"""</style><main><header><small>INSIGHT AI · V1.2.3</small><h1>"""+e(topic)+"""</h1><p>专业研究报告 ｜ 模型结果及本地结构校验，不代表独立实证结论</p></header>"""+''.join(blocks)+"<footer>INSIGHT AI · 可打印离线报告</footer></main></html>"
def make_xlsx(d,v):
    check(d,v); w=Workbook(); w.remove(w.active)
    for j,(title,rs) in enumerate([("决策摘要",decision_summary(d,v))]+sections(d,v),1):
        ws=w.create_sheet(f"{j:02d}_{title}"[:31]); kk=keys(rs)
        def put(row,col,val):
            cell=ws.cell(row,col)
            if type(val) in (int,float) and (not isinstance(val,float) or math.isfinite(val)): cell.value=val
            else:
                s=txt(val)
                s=re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]"," ",s)
                if len(s)>32767: raise ValueError("Excel单元格超长，请使用HTML或JSON，未截断数据")
                cell.value=s; cell.data_type="s"
            cell.alignment=Alignment(vertical="top",wrap_text=True)
        for c,k in enumerate(kk,1):
            put(1,c,FIELDS.get(k,k)); cell=ws.cell(1,c); cell.font=Font(color="FFFFFF",bold=True); cell.fill=PatternFill("solid",fgColor="17354C")
            width=22 if k.endswith("_id") or k in ("编号","类别","status","evidence_level","字段") else 48
            if k in ("内容","证据边界 / 验证方式","statement","recommendation","quote","description","limitation","validation_method","kpi_definition"): width=66
            ws.column_dimensions[get_column_letter(c)].width=width
        ws.row_dimensions[1].height=30
        for r,row in enumerate(rs,2):
            for c,k in enumerate(kk,1): put(r,c,row.get(k))
            def lines(cell):
                width=ws.column_dimensions[cell.column_letter].width
                # Conservative CJK width estimate; explicit newlines are retained.
                return sum(max(1,math.ceil(sum(2 if ord(ch)>255 else 1 for ch in line)/max(1,width-3))) for line in str(cell.value or "").splitlines()) or 1
            ws.row_dimensions[r].height=min(409,max(30,16*max(lines(ws.cell(r,c)) for c in range(1,len(kk)+1))+10))
        ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions
    charts=chart_groups(d,v)
    for j,(title,unit,group) in enumerate(charts,1):
        ws=w.create_sheet(f"图表_{j:02d}")
        ws.append(["指标",unit])
        for x in group:
            ws.append([str(x["指标"]),x["数值"]])
            ws.cell(ws.max_row,1).data_type="s"
        ws.column_dimensions["A"].width=42;ws.column_dimensions["B"].width=18
        c=LineChart() if is_trend(title) else BarChart()
        if is_trend(title):c.y_axis.title=unit;c.y_axis.scaling.min=0
        else:c.type="bar";c.x_axis.title=unit
        c.title=title;c.legend=None
        c.add_data(Reference(ws,min_col=2,min_row=1,max_row=ws.max_row),titles_from_data=True)
        c.set_categories(Reference(ws,min_col=1,min_row=2,max_row=ws.max_row))
        c.height=max(7,min(18,len(group)*0.7+3));c.width=23
        if unit=="%":c.y_axis.scaling.min=0;c.y_axis.scaling.max=100
        ws.add_chart(c,"D2")
        ws.freeze_panes="A2"
    stream=io.BytesIO();w.save(stream);return stream.getvalue()
