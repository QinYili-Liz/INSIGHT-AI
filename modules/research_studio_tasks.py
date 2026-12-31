"""Durable local workflow journal; never automatically repeats a model request."""
import json, hashlib, uuid, time
from datetime import datetime, timezone
from contextlib import closing
from modules import research_studio_core as core

OPEN = ("pending","running","uncertain","recovering")
def now(): return datetime.now(timezone.utc).isoformat()
def encode(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,allow_nan=False)
def db():
    c=core.connect()
    c.execute("""CREATE TABLE IF NOT EXISTS studio_tasks (
    id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, inputs TEXT NOT NULL,
    created TEXT NOT NULL, updated TEXT NOT NULL, status TEXT NOT NULL,
    remote_id TEXT, event TEXT NOT NULL, result_id TEXT, detail TEXT)""")
    c.commit()
    return c
def get(tid):
    with closing(db()) as c:
        row=c.execute("SELECT * FROM studio_tasks WHERE id=?",(tid,)).fetchone()
    if not row: raise ValueError("任务不存在")
    d=dict(row); d["inputs"]=json.loads(d["inputs"]); return d
def tasks():
    with closing(db()) as c:
        return [dict(x) for x in c.execute("SELECT id,created,updated,status,remote_id,event,result_id,detail FROM studio_tasks ORDER BY created DESC")]
def create(inputs):
    core.validate_inputs(inputs)
    fp=hashlib.sha256(encode(inputs).encode()).hexdigest()
    t=uuid.uuid4().hex; ts=now()
    with closing(db()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT id FROM studio_tasks WHERE fingerprint=? AND status IN ('pending','running','uncertain','recovering')",(fp,)).fetchone()
        if row: raise ValueError("相同输入已有未确认任务，请先在任务恢复中查询："+row["id"][:12])
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='studio_direct_tasks'").fetchone():
            if c.execute("SELECT 1 FROM studio_direct_tasks WHERE fingerprint=? AND status IN ('running','uncertain')",(fp,)).fetchone():
                raise ValueError("相同输入已有未确认直连任务，请先核对服务商账单。")
        c.execute("INSERT INTO studio_tasks VALUES (?,?,?,?,?,?,?,?,?,?)",(t,fp,encode(inputs),ts,ts,"pending",None,"created",None,None))
    return t
def update(tid,status,event,remote_id=None,detail=None):
    rid=str(uuid.UUID(remote_id)) if remote_id else None
    with closing(db()) as c,c:
        c.execute("""UPDATE studio_tasks SET updated=?, status=?, event=?, remote_id=COALESCE(?,remote_id),detail=?
          WHERE id=? AND result_id IS NULL""",(now(),status,event,rid,detail,tid))
def claim(tid):
    with closing(db()) as c,c:
        r=c.execute("UPDATE studio_tasks SET status='running',event='submitting',updated=? WHERE id=? AND status='pending'",(now(),tid))
        if r.rowcount!=1: raise ValueError("任务已提交或状态不明确，请查询而非重复提交")
def finish(tid,result,remote_id):
    task=get(tid); i=task["inputs"]; v=core.validate_result(result,i)
    if not isinstance(result,dict): raise ValueError("结果不是JSON对象")
    rid=str(uuid.UUID(remote_id)) if remote_id else task["remote_id"]
    with closing(db()) as c,c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT result_id FROM studio_tasks WHERE id=?",(tid,)).fetchone()
        if row["result_id"]: return row["result_id"]
        existing=c.execute("SELECT id,inputs,result FROM studio_runs WHERE remote_id=?",(rid,)).fetchone() if rid else None
        if existing:
            if json.loads(existing["inputs"])!=i or json.loads(existing["result"])!=result: raise ValueError("历史ID对应的输入或结果不一致")
            local=existing["id"]
        else:
            local=uuid.uuid4().hex
            c.execute("INSERT INTO studio_runs VALUES (?,?,?,?,?,?,?,?,?)",(local,now(),i["research_mode"],i["research_topic"],v["status"],encode(i),encode(result),encode(v),rid))
        c.execute("UPDATE studio_tasks SET updated=?,status='saved',event='workflow_finished',remote_id=?,result_id=?,detail=NULL WHERE id=?",(now(),rid,local,tid))
    return local
def run(tid,notify=lambda e:None):
    task=get(tid)
    if task["status"]!="pending": raise ValueError("任务非待提交状态")
    claim(tid)
    try:
        def event(e):
            if e["event"] in ("workflow_started","node_started","node_finished","workflow_finished"):
                update(tid,"running",e["event"],e.get("run_id"))
                notify(e)
        r=core.run_workflow(task["inputs"],event)
        return finish(tid,r["result"],r.get("remote_run_id"))
    except BaseException:
        update(tid,"uncertain","interrupted",detail="本地未确认结果；请查询云端，不要盲目重试")
        raise
def get_json(path):
    with core.request(path) as f: return json.load(f)
def obj(x): return json.loads(x) if isinstance(x,str) else x
def same(inputs,remote):
    return isinstance(remote,dict) and all(remote.get(k)==v for k,v in inputs.items())
def detail(rid):
    return get_json("/workflows/run/"+str(uuid.UUID(rid)))
def recover(tid):
    t=get(tid)
    if t["result_id"]: return "saved",t["result_id"]
    if t["status"] not in OPEN: return t["status"],None
    if t["remote_id"]:
        r=detail(t["remote_id"])
        if not same(t["inputs"],obj(r.get("inputs"))): raise ValueError("云端输入与本地任务不同，未导入")
        rid=t["remote_id"]
    else:
        # Only exact inputs, matching end-user and a recent timestamp. Do not assume no results means no execution.
        cutoff=datetime.fromisoformat(t["created"]).timestamp()-5
        matches=[]
        logs=get_json("/workflows/logs?limit=50").get("data",[])
        for entry in logs:
            w=entry.get("workflow_run") or {}
            user=entry.get("created_by_end_user") or {}
            stamp=w.get("created_at",entry.get("created_at"))
            if user.get("session_id")!="insight-ai-research-studio-local" or not isinstance(stamp,(float,int)) or stamp<cutoff or not w.get("id"):
                continue
            candidate=detail(w["id"])
            if same(t["inputs"],obj(candidate.get("inputs"))): matches.append((w["id"],candidate))
        if len(matches)!=1:
            update(tid,"uncertain","lookup",detail="没有唯一匹配的云端任务；请核对Dify日志，不会自动重试")
            return "uncertain",None
        rid,r=matches[0]
    status=r.get("status")
    if status=="succeeded":
        out=obj(r.get("outputs")) or {}
        result=core.parse_result(out.get("research_result"))
        return "saved",finish(tid,result,rid)
    if status in ("failed","stopped","partial-succeeded"):
        update(tid,"remote_failed","cloud_terminal",rid,"云端非完整成功；请核对日志后决定是否新建任务")
        return "remote_failed",None
    update(tid,"uncertain","cloud_pending",rid,"云端尚未成功完成；可稍后再次查询")
    return "uncertain",None
