"""Explicit opt-in direct providers. No model requests on import, check, history or install."""
import hashlib, json, os, re, uuid, urllib.request, urllib.error
from contextlib import closing
from datetime import datetime, timezone
from modules import research_studio_core as core
from modules.research_studio_prompt import SYSTEM_PROMPT

PROVIDERS={
    "deepseek":{"label":"DeepSeek 官方 API","url":"https://api.deepseek.com/chat/completions","env":"DEEPSEEK_API_KEY","models":["deepseek-flash","deepseek-v4-pro"],"thinking":{"thinking":{"type":"disabled"}}},
    "qwen_cn":{"label":"阿里百炼 · 中国内地","url":"https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions","env":"DASHSCOPE_API_KEY","models":["qwen-plus"],"thinking":{"enable_thinking":False}},
}
LIMITS=(4096,8192,12000)
PROMPT_SHA=hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()
MAX_RESPONSE=4*1024*1024
class ProviderError(RuntimeError):pass

def now():return datetime.now(timezone.utc).isoformat()
def encode(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False)
def config(provider,model,key,max_tokens):
    if provider not in PROVIDERS:raise ValueError("不支持的服务商")
    p=PROVIDERS[provider]
    if model not in p["models"]:raise ValueError("不支持的模型选项")
    k=(key or os.environ.get(p["env"],"")).strip()
    if not re.fullmatch(r"[!-~]{12,512}",k) or not k.startswith("sk-"):
        raise ValueError("请提供对应服务商的 sk- API Key；不会保存到项目文件。")
    if type(max_tokens)!=int or max_tokens not in LIMITS:raise ValueError("无效输出预算")
    return p,k
def payload(provider,model,inputs,max_tokens):
    core.validate_inputs(inputs)
    return {"model":model,"messages":[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":encode(inputs)}],"stream":False,"max_tokens":max_tokens,"response_format":{"type":"json_object"},**PROVIDERS[provider]["thinking"]}
def call(provider,model,key,inputs,max_tokens):
    p,k=config(provider,model,key,max_tokens)
    body=payload(provider,model,inputs,max_tokens)
    req=urllib.request.Request(p["url"],data=encode(body).encode(),headers={"Authorization":"Bearer "+k,"Content-Type":"application/json","Accept":"application/json"},method="POST")
    try:
        with urllib.request.build_opener(core.NoRedirect()).open(req,timeout=240) as f:
            raw=f.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:raise ProviderError("响应异常过大，未导入；请检查服务商账单")
        data=core.strict_json(raw.decode("utf-8"))
        if not isinstance(data,dict) or data.get("error"):raise ProviderError("服务商返回错误；请检查官方控制台")
        choices=data.get("choices")
        if not isinstance(choices,list) or len(choices)!=1:raise ProviderError("响应缺少唯一结果")
        ch=choices[0]
        if ch.get("finish_reason")!="stop":raise ProviderError("输出未完整结束（可能截断或过滤）；不自动重试")
        content=ch.get("message",{}).get("content")
        if not isinstance(content,str) or not content.strip():raise ProviderError("模型返回空内容；不自动重试")
        result=core.parse_result(content)
        if not isinstance(result,dict):raise ProviderError("结果不是 JSON 对象")
        usage=data.get("usage") or {}
        if not isinstance(usage,dict):usage={}
        counts={x:usage[x] for x in ("prompt_tokens","completion_tokens","total_tokens","prompt_cache_hit_tokens","prompt_cache_miss_tokens") if type(usage.get(x))==int and usage[x]>=0}
        # Do not store arbitrary response metadata or reasoning text.
        meta={"provider":provider,"requested_model":model,"prompt_sha256":PROMPT_SHA,"max_output_tokens":max_tokens,"usage":counts,"cost_note":"用量为服务商响应；费用以官方账单为准，未取得用量不代表免费。"}
        for realm,field in (("response_id","id"),("reported_model","model")):
            val=data.get(field)
            if isinstance(val,str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",val) and k not in val:meta[realm]=val
        return result,meta
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
        raise ProviderError(f"服务商 HTTP {code}；请核对官方控制台、余额、区域和权限。不自动重试。") from None
    except ProviderError:raise
    except (OSError,UnicodeError,ValueError,TypeError,AttributeError,KeyError) as exc:
        raise ProviderError("直连响应中断或无效，费用与执行状态需核对官方控制台；不自动重试。") from None

def db():
    c=core.connect()
    c.execute("""CREATE TABLE IF NOT EXISTS studio_direct_tasks (
    id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
    inputs TEXT NOT NULL, max_tokens INTEGER NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL,
    status TEXT NOT NULL, result_id TEXT, detail TEXT)""")
    c.commit()
    return c
def tasks():
    with closing(db()) as c:
        return [dict(x) for x in c.execute("SELECT id,provider,model,max_tokens,created,updated,status,result_id,detail FROM studio_direct_tasks ORDER BY created DESC")]
def start(provider,model,inputs,max_tokens):
    core.validate_inputs(inputs)
    if provider not in PROVIDERS or model not in PROVIDERS[provider]["models"] or type(max_tokens)!=int or max_tokens not in LIMITS:raise ValueError("无效模型设置")
    fp=hashlib.sha256(encode(inputs).encode()).hexdigest(); tid=uuid.uuid4().hex; t=now()
    with closing(db()) as c,c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM studio_direct_tasks WHERE fingerprint=? AND status IN ('running','uncertain')",(fp,)).fetchone():
            raise ValueError("相同输入已有未确认直连任务；请先核对账单，在任务恢复中关闭未确认任务。")
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='studio_tasks'").fetchone():
            if c.execute("SELECT 1 FROM studio_tasks WHERE fingerprint=? AND status IN ('pending','running','uncertain','recovering')",(fp,)).fetchone():
                raise ValueError("相同输入已有未确认 Dify 任务，请先完成原任务恢复。")
        # Mark running before the one outbound attempt. Crash leaves an unresolved journal.
        c.execute("INSERT INTO studio_direct_tasks VALUES (?,?,?,?,?,?,?,?,?,?,?)",(tid,fp,provider,model,encode(inputs),max_tokens,t,t,"running",None,None))
    return tid
def finish(tid,result,meta):
    with closing(db()) as c,c:
        c.execute("BEGIN IMMEDIATE")
        t=c.execute("SELECT * FROM studio_direct_tasks WHERE id=?",(tid,)).fetchone()
        if not t or t["status"]!="running":raise ValueError("直连任务不在运行状态")
        inputs=json.loads(t["inputs"]);v=core.validate_result(result,inputs)
        if set(result)!=core.KEYS:
            v["errors"].append("直连结果含非约定顶层字段或缺失字段")
            v["status"]="failed"
        v["provider_metadata"]=meta
        # A failed schema remains inspectable but cannot generate a formal report.
        local=uuid.uuid4().hex
        c.execute("INSERT INTO studio_runs VALUES (?,?,?,?,?,?,?,?,?)",(local,now(),inputs["research_mode"],inputs["research_topic"],v["status"],encode(inputs),encode(result),encode(v),None))
        c.execute("UPDATE studio_direct_tasks SET status='saved',result_id=?,updated=? WHERE id=?",(local,now(),tid))
    return local
def run(provider,model,key,inputs,max_tokens):
    config(provider,model,key,max_tokens)
    tid=start(provider,model,inputs,max_tokens)
    try:
        result,meta=call(provider,model,key,inputs,max_tokens)
        return finish(tid,result,meta)
    except BaseException:
        with closing(db()) as c,c:
            c.execute("UPDATE studio_direct_tasks SET status='uncertain',updated=?,detail=? WHERE id=? AND status='running'",(now(),"结果未确认；核对服务商账单后人工关闭。不会自动重试。",tid))
        raise
def close_unconfirmed(tid,confirmed=False):
    if confirmed is not True:raise ValueError("须先确认已停止等待且已核对服务商账单")
    with closing(db()) as c,c:
        # A process crash can leave running. Explicit user confirmation only.
        r=c.execute("UPDATE studio_direct_tasks SET status='closed',updated=?,detail=? WHERE id=? AND status IN ('running','uncertain')",(now(),"用户确认关闭；未声明云端取消或退款。",tid))
        if r.rowcount!=1:raise ValueError("该任务不能关闭")
