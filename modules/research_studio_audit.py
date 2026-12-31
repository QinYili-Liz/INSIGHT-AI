"""Read-time, source-bound retail aggregate audit. No network or DB writes."""
import hashlib,json,math,re
from pathlib import Path
from modules import retail_engine as eng, retail_reports as store

FIELDS=("value","numerator","denominator","valid_n")
def digest(s):return hashlib.sha256(s.encode("utf-8")).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON key")
        d[k]=v
    return d
def parse(s):
    prefix,raw=s.split("\n",1)
    if not prefix.startswith("以下为Python确定性统计汇总（英镑），非模型生成。"):
        raise ValueError("not retail summary")
    return json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
def bind(inputs):
    material=(inputs or {}).get("research_materials","")
    if not isinstance(material,str) or not material.startswith("以下为Python确定性统计汇总（英镑），非模型生成。"):return None,None,None
    try: wanted=canonical(parse(material))
    except (ValueError,TypeError):return None,None,digest(material)
    def match(r):
        s=eng.ai_summary(r)
        return material.split("\n",1)[0]==s.split("\n",1)[0] and canonical(parse(s))==wanted and all(r["checks"].values())
    try:
        r=json.loads(Path(__file__).with_name("retail_case.json").read_text(encoding="utf8"))
        if match(r):return r,"内置公开零售案例",digest(material)
    except (OSError,ValueError,KeyError,TypeError):pass
    try: keys=store.list_reports()
    except OSError: keys=[]
    for key in keys:
        try:
            r=store.load_report(key)
            if match(r):return r,"本地汇总 "+key,digest(material)
        except (OSError,ValueError,KeyError,TypeError):continue
    return None,None,digest(material)
def specs(r):
    s,a=r["summary"],r["audit"]
    out={}
    def add(name,unit,source,value,num,den,n):
        out[name]=(unit,source,dict(zip(FIELDS,(value,num,den,n))))
    add("正向交易金额","GBP","summary.positive_gbp",s["positive_gbp"],s["positive_gbp"],None,a["positive_rows"])
    add("正向订单数","张订单","summary.orders",s["orders"],s["orders"],None,s["orders"])
    add("平均正向订单金额","GBP/订单","summary.average_order_gbp",s["average_order_gbp"],s["positive_gbp"],s["orders"],s["orders"])
    add("可识别客户正向交易金额覆盖率","%","summary.identified_line_value_pct",s["identified_line_value_pct"],s["rfm_assigned_order_gbp"],s["positive_gbp"],a["positive_rows"])
    add("观察期内已识别客户复购率","%","summary.repeat_pct",s["repeat_pct"],s["repeat_customers"],s["identified_customers"],s["identified_customers"])
    for name,key,n in [("去重前正向交易金额","raw_positive_gbp",None),("完全一致行去重涉及的正向交易金额","duplicate_positive_gbp",None),("取消单负向金额","cancel_negative_gbp",a["cancel_negative_rows"])]:
        add(name,"GBP","audit."+key,a[key],a[key],None,n)
    def month(x):return f"{x[:4]}年{int(x[5:])}月"
    for x in r["monthly"]:
        add(month(x["month"])+"正向交易金额占比","%",f"monthly[month={x['month']}].share_pct",x["share_pct"],x["gross_gbp"],s["positive_gbp"],x["orders"])
    for x in r["countries"][:10]:
        add(x["country"]+" 正向交易金额占比","%",f"countries[country={x['country']}].share_pct",x["share_pct"],x["gross_gbp"],s["positive_gbp"],x["orders"])
    for x in r["segments"]:
        add(x["segment"]+"客户占比","%",f"segments[segment={x['segment']}].customer_share_pct",x["customer_share_pct"],x["customers"],s["identified_customers"],s["identified_customers"])
    for x in r["cohorts"]:
        add(month(x["first_observed_month"])+"首次观察购买队列次月复购率","%",f"cohorts[first_observed_month={x['first_observed_month']}].next_month_pct",x["next_month_pct"],x["next_month_buyers"],x["eligible_customers"],x["eligible_customers"])
    return out
def equal(x,y,count=False):
    if x is None or y is None:return x is y
    return type(x) in (int,float) and math.isfinite(x) and (x==y if count else abs(x-y)<=0.0000500001)
def groups(r):
    def make(title,unit,rs,label,key):
        return (title,unit,[{"指标":str(x[label]),"数值":x[key],"单位":unit,"核验说明":"已绑定本地 Python 汇总"} for x in rs if x[key] is not None])
    # Mark both boundary months as potentially partial; avoid treating as full periods.
    months=[dict(x,month=x["month"]+("（边界月）" if x["month"] in {r["summary"]["start"][:7],r["summary"]["end"][:7]} else "")) for x in r["monthly"]]
    return [make("月度正向交易额（边界月可能不完整）","GBP",months,"month","gross_gbp"),
            make("主要市场正向交易额（前10）","GBP",r["countries"][:10],"country","gross_gbp"),
            make("RFM规则分组 · 客户数","人",r["segments"],"segment","customers"),
            make("首次观察购买队列次月购买率（完整次月窗）","%",r["cohorts"],"first_observed_month","next_month_pct")]
def audit(d,inputs):
    if d.get("research_mode")!="quantitative_analysis":return None
    r,origin,h=bind(inputs)
    if not h:return None
    out={"status":"source_unmatched","input_sha256":h,"source":origin,"rows":[],"references":[],"charts":[],"kpis":[],"note":"仅与已保存本地 Python 汇总逐项比对；不验证原始交易真实性、解释、因果或策略。"}
    if r is None:return out
    out["workbook_sha256"]=r.get("workbook_sha256")
    mapping=specs(r)
    seen=set()
    for section in ("descriptive_findings","cross_analysis_findings","satisfaction_and_intention","importance_performance"):
        for x in d.get(section,[]):
            name=x.get("metric");spec=mapping.get(name) if isinstance(name,str) else None
            row={"指标":name,"编号":x.get("finding_id"),"状态":"未支持","差异":[]}
            if spec:
                unit,source,expected=spec
                row["预期来源"]=source
                row["预期数值"]=expected
                for k,y in expected.items():
                    if k not in x or not equal(x[k],y,k=="valid_n" or (type(y)==int and unit in ("张订单","%") and k!="value")):row["差异"].append(k)
                if x.get("unit")!=unit:row["差异"].append("unit")
                actual=x.get("source")
                # The primary path must match; each additional path must exist in the bound snapshot.
                def path_exists(token,base):
                    if token=="methods":return True
                    if "." not in token and base:return token in base
                    m=re.fullmatch(r"(monthly|countries|segments|cohorts)\[([^=]+)=([^\]]+)\]\.(\w+)",token)
                    if m:return any(str(z.get(m[2]))==m[3] and m[4] in z for z in r[m[1]])
                    bits=token.split(".")
                    return len(bits)==2 and isinstance(r.get(bits[0]),dict) and bits[1] in r[bits[0]]
                tokens=re.split("[、；]",actual) if isinstance(actual,str) else []
                base={}
                m=re.fullmatch(r"(monthly|countries|segments|cohorts)\[([^=]+)=([^\]]+)\]\.(\w+)",source)
                if m:base=next((z for z in r[m[1]] if str(z.get(m[2]))==m[3]),{})
                if not tokens or tokens[0].strip()!=source or not all(path_exists(t.strip(),base) for t in tokens):row["差异"].append("source")
                if name in seen:row["差异"].append("重复指标")
                seen.add(name)
                row["状态"]="不匹配" if row["差异"] else "汇总匹配"
            out["rows"].append(row)
    ids={}
    for section,key in [("research_hypotheses","hypothesis_id"),("research_questions","question_id"),("descriptive_findings","finding_id"),("cross_analysis_findings","finding_id"),("satisfaction_and_intention","finding_id"),("importance_performance","finding_id"),("business_findings","finding_id"),("strategy_recommendations","strategy_id")]:
        for x in d.get(section,[]):
            k=x.get(key)
            if isinstance(k,str):ids.setdefault(k,[]).append(section)
    for k,ss in ids.items():
        if len(ss)>1:out["references"].append({"编号":k,"引用":k,"状态":"重复编号"})
    for section in ("business_findings","strategy_recommendations"):
        for x in d.get(section,[]):
            for k in x.get("evidence_ids",[]):
                ss=ids.get(k,[]) if isinstance(k,str) else []
                state="缺失或重复" if len(ss)!=1 else ("仅假设" if ss[0]=="research_hypotheses" else "编号存在，非论证验证")
                out["references"].append({"编号":x.get("finding_id") or x.get("strategy_id"),"引用":k,"状态":state})
    rows=out["rows"]
    out["status"]="mismatch" if any(x["状态"]=="不匹配" for x in rows) or any(x["状态"] in ("缺失或重复","重复编号") for x in out["references"]) else ("matched" if rows and all(x["状态"]=="汇总匹配" for x in rows) else "partial")
    out["charts"]=[g for g in groups(r) if g[2]]
    s=r["summary"];out["kpis"]=[["正向交易额（非净营收）",f"£{s['positive_gbp']:,.2f}"],["正向订单数",f"{s['orders']:,}"],["可识别客户",f"{s['identified_customers']:,}"],["观察期复购比例","未提供" if s["repeat_pct"] is None else f"{s['repeat_pct']:.2f}%"]]
    return out
