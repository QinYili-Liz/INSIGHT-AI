"""Independent V0.8.3 Research Studio service. No Streamlit dependency."""
import json, os, re, sqlite3, uuid, math, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "research_studio.db"
CONFIG = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "INSIGHT_AI" / "research_studio.json"
BASE = "https://api.dify.ai/v1"
MODES = {"survey_design":"定量问卷设计","interview_design":"定性访谈设计",
         "quantitative_analysis":"定量数据分析","qualitative_analysis":"定性资料分析"}
LIMITS = {"research_mode":256,"research_topic":256,"brand_name":256,
          "product_context":10000,"market_scope":256,"research_objective":5000,
          "target_population":5000,"research_materials":20000}
REQUIRED = {"research_mode","research_topic","brand_name","market_scope","research_objective"}
OBJECTS = {"research_context","data_quality","methodology","quality_review"}
ARRAYS = {"research_questions","research_hypotheses","questionnaire","variable_dictionary",
          "interview_guide","analysis_plan","descriptive_findings","cross_analysis_findings",
          "satisfaction_and_intention","importance_performance","qualitative_codes",
          "qualitative_themes","counterevidence","business_findings","strategy_recommendations",
          "research_limitations","next_steps"}
KEYS = OBJECTS | ARRAYS | {"schema_version","research_mode","execution_status"}
STATUSES = {"completed","insufficient_data","review_required","invalid_mode"}

def validate_inputs(inputs):
    if set(inputs) != set(LIMITS):
        raise ValueError("输入字段与研究接口不一致。")
    for k,limit in LIMITS.items():
        v=inputs[k]
        if not isinstance(v,str) or len(v)>limit or (k in REQUIRED and not v.strip()):
            raise ValueError(f"输入缺失或超长：{k}（上限 {limit} 字符）")
    if inputs["research_mode"] not in MODES: raise ValueError("研究模式无效。")

def strict_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d: raise ValueError("JSON包含重复键")
            d[k]=v
        return d
    def invalid(v): raise ValueError("JSON包含非有限数值")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)

def parse_result(raw):
    if isinstance(raw,dict): return raw
    if not isinstance(raw,str): raise ValueError("research_result 类型无效")
    s=raw.strip()
    m=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",s,re.S|re.I)
    return strict_json(m.group(1) if m else s)

def validate_result(d,inputs):
    errors=[]; warnings=[]; evidence=[]
    if not isinstance(d,dict): return {"status":"failed","errors":["结果不是JSON对象"],"warnings":[],"evidence":[]}
    if KEYS-set(d): errors.append("缺少字段："+", ".join(sorted(KEYS-set(d))))
    for k in OBJECTS:
        if not isinstance(d.get(k),dict): errors.append(k+" 必须是对象")
    for k in ARRAYS:
        if not isinstance(d.get(k),list): errors.append(k+" 必须是数组")
        elif k not in {"research_limitations","next_steps"} and not all(isinstance(x,dict) for x in d[k]):
            errors.append(k+" 条目必须是对象")
        elif k in {"research_limitations","next_steps"} and not all(isinstance(x,str) for x in d[k]):
            errors.append(k+" 条目必须是文本")
    if d.get("schema_version")!="0.8.2": errors.append("接口版本不匹配")
    if d.get("research_mode")!=inputs["research_mode"]: errors.append("研究模式与请求不匹配")
    if d.get("execution_status") not in STATUSES: errors.append("未知执行状态")
    if errors: return {"status":"failed","errors":errors,"warnings":warnings,"evidence":evidence}
    for k in ("research_topic","brand_name","market_scope","research_objective","target_population"):
        if d["research_context"].get(k)!=inputs[k]: warnings.append("研究上下文字段不完全一致："+k)
    def unique(rows,k):
        vals=[x.get(k) for x in rows]
        return all(isinstance(x,str) and x.strip() for x in vals) and len(vals)==len(set(vals))
    rq={x.get("question_id") for x in d["research_questions"] if isinstance(x.get("question_id"),str)}
    for k in ("research_questions","questionnaire","variable_dictionary","interview_guide","qualitative_codes","qualitative_themes"):
        field={"variable_dictionary":"variable_name","qualitative_codes":"code_id","qualitative_themes":"theme_id"}.get(k,"question_id")
        if not unique(d[k],field): errors.append(k+" ID缺失或重复")
    for k in ("questionnaire","interview_guide","analysis_plan","research_hypotheses"):
        for x in d[k]:
            refs=x.get("research_question_ids",[])
            if not isinstance(refs,list) or any(not isinstance(r,str) or r not in rq for r in refs): errors.append(k+" 研究问题引用无效")
    mode=inputs["research_mode"]
    if mode=="survey_design":
        if not d["questionnaire"] and d["execution_status"]=="completed": errors.append("问卷为空")
        pairs=[(x.get("question_id"),x.get("variable_name")) for x in d["questionnaire"]]
        vp=[(x.get("question_id"),x.get("variable_name")) for x in d["variable_dictionary"]]
        if any(not all(isinstance(a,str) and a for a in t) for t in pairs+vp) or sorted(pairs)!=sorted(vp) or len({t[1] for t in pairs})!=len(pairs): errors.append("问卷与变量字典映射不一致")
    if mode=="interview_design" and not d["interview_guide"] and d["execution_status"]=="completed": errors.append("访谈提纲为空")
    if mode in ("survey_design","interview_design") and any(d[k] for k in ("descriptive_findings","cross_analysis_findings","satisfaction_and_intention","importance_performance","qualitative_codes","qualitative_themes","business_findings")):
        errors.append("设计模式包含实证结果")
    if mode=="qualitative_analysis":
        records={}
        for line in inputs["research_materials"].splitlines():
            m=re.match(r"^\s*([A-Za-z][A-Za-z0-9_-]*)\s*[：:]\s*(.*)$",line)
            if m:
                rid=m.group(1)
                if rid in records: errors.append("原文编号重复："+rid)
                records[rid]=m.group(2)
        codes={}
        for c in d["qualitative_codes"]:
            rid=c.get("source_record_id"); q=c.get("quote")
            if not isinstance(rid,str) or not isinstance(q,str) or not q.strip():
                errors.append("定性引文缺少有效编号或文本"); continue
            state="匹配" if rid in records and q in records[rid] else ("不匹配" if rid in records else "未自动验证")
            evidence.append({"code_id":c.get("code_id"),"source_record_id":rid,"quote":q,"status":state})
            if state=="不匹配": errors.append("引文与原文不一致："+rid)
            if state=="未自动验证": warnings.append("原文编号无法自动匹配："+rid)
            if isinstance(c.get("code_id"),str): codes[c["code_id"]]=rid
        for t in d["qualitative_themes"]:
            ids=t.get("code_ids",[]); rids=t.get("source_record_ids",[])
            if not isinstance(ids,list) or not isinstance(rids,list) or any(not isinstance(x,str) or x not in codes for x in ids) or any(not isinstance(x,str) for x in rids):
                errors.append("主题编码引用无效"); continue
            if set(rids)!={codes[x] for x in ids}: errors.append("主题与证据编号不一致")
    if mode=="qualitative_analysis":
        from modules.report_review import reference_review
        _,notes=reference_review(d,records)
        warnings.extend(notes)
    if mode=="quantitative_analysis":
        for k in ("descriptive_findings","cross_analysis_findings","satisfaction_and_intention","importance_performance"):
            for item in d[k]:
                n,den,v=item.get("numerator"),item.get("denominator"),item.get("value")
                if item.get("unit")=="%" and all(type(x) in (int,float) and math.isfinite(x) for x in (n,den,v)):
                    if den<=0 or n<0 or n>den or abs(100*n/den-v)>0.11: errors.append("百分比口径不一致："+str(item.get("metric","")))
        warnings.append("AI定量解释不是独立统计验证；以原始Python报告为准。")
    if d["execution_status"]!="completed": warnings.append("模型状态："+d["execution_status"])
    return {"status":"failed" if errors else "review_required" if warnings else "structure_checked","errors":errors,"warnings":warnings,"evidence":evidence}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def get_key():
    try:
        k=json.loads(CONFIG.read_text(encoding="utf-8"))["api_key"]
        if not isinstance(k,str) or not k.startswith("app-") or not k.strip(): raise ValueError()
        return k.strip()
    except Exception: raise ValueError("尚未配置独立研究模块API密钥，请运行安装器 --configure。") from None

def request(path,payload=None):
    req=urllib.request.Request(BASE+path,data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode(),
        headers={"Authorization":"Bearer "+get_key(),"Content-Type":"application/json","Accept":"application/json" if payload is None else "text/event-stream"},
        method="GET" if payload is None else "POST")
    try: return urllib.request.build_opener(NoRedirect()).open(req,timeout=600)
    except urllib.error.HTTPError as e: raise RuntimeError(f"Dify HTTP {e.code}：请检查凭据、发布状态和访问限制。") from None
    except (TimeoutError,urllib.error.URLError): raise RuntimeError("网络中断或超时；若已发送运行请求，请先检查Dify日志再重试。") from None

def check_connection():
    with request("/parameters") as resp: data=json.load(resp)
    fields={}
    for item in data.get("user_input_form",[]):
        for _,s in item.items():
            if isinstance(s,dict) and s.get("variable"): fields[s["variable"]]=s
    if set(fields)!=set(LIMITS) or set(fields["research_mode"].get("options",[]))!=set(MODES):
        raise ValueError("API接口与Research Studio不一致，请检查是否使用了新工作流密钥。")
    if any(bool(fields[k].get("required"))!=(k in REQUIRED) for k in fields): raise ValueError("必填字段配置不一致。")
    return len(fields)

def run_workflow(inputs,on_event=lambda x:None):
    validate_inputs(inputs)
    check_connection()
    payload={"inputs":inputs,"response_mode":"streaming","user":"insight-ai-research-studio-local"}
    rid=None
    try:
        with request("/workflows/run",payload) as response:
            for raw in response:
                s=raw.decode("utf-8").strip()
                if not s.startswith("data:"): continue
                body=s[5:].strip()
                if not body or body=="[DONE]": continue
                ev=json.loads(body)
                kind=ev.get("event")
                rid=ev.get("workflow_run_id") or rid
                data=ev.get("data") or {}
                on_event({"event":kind,"run_id":rid})
                if kind=="error": raise RuntimeError("Dify执行报错；请查看工作流日志。")
                if kind=="workflow_finished":
                    if data.get("status")!="succeeded": raise RuntimeError("Dify执行未成功；请查看工作流日志。")
                    result=parse_result((data.get("outputs") or {}).get("research_result"))
                    return {"remote_run_id":rid or data.get("id"),"result":result}
    except (OSError,UnicodeError,json.JSONDecodeError): raise RuntimeError("连接中断或响应无效，请先检查Dify日志。") from None
    raise RuntimeError("未收到执行完成事件；请先检查Dify日志。")

def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(DB,timeout=30)
    conn.row_factory=sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS studio_runs (id TEXT PRIMARY KEY, created TEXT NOT NULL, mode TEXT NOT NULL, topic TEXT NOT NULL, status TEXT NOT NULL, inputs TEXT NOT NULL, result TEXT, validation TEXT, remote_id TEXT)")
    return conn

def save_run(inputs,result,validation,remote_id=None):
    rid=uuid.uuid4().hex
    with closing(connect()) as c, c:
        c.execute("INSERT INTO studio_runs VALUES (?,?,?,?,?,?,?,?,?)",(rid,datetime.now(timezone.utc).isoformat(),inputs["research_mode"],inputs["research_topic"],validation["status"],json.dumps(inputs,ensure_ascii=False),json.dumps(result,ensure_ascii=False,allow_nan=False),json.dumps(validation,ensure_ascii=False),remote_id))
    return rid

def history():
    with closing(connect()) as c:
        return [dict(x) for x in c.execute("SELECT id,created,mode,topic,status FROM studio_runs ORDER BY created DESC")]

def load_run(rid):
    with closing(connect()) as c:
        row=c.execute("SELECT * FROM studio_runs WHERE id=?",(rid,)).fetchone()
    if row is None: raise ValueError("记录不存在")
    return {**dict(row),**{k:json.loads(row[k]) for k in ("inputs","result","validation")}}
