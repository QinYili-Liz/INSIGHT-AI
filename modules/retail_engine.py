"""Offline transactional analytics; no AI calls, no raw customer identifiers in outputs."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from hashlib import sha256
import io, json, zipfile, math
from openpyxl import load_workbook

HEADERS=("InvoiceNo","StockCode","Description","Quantity","InvoiceDate","UnitPrice","CustomerID","Country")
SOURCE={"title":"Online Retail","author":"Daqing Chen (2015)","doi":"https://doi.org/10.24432/C5BW33","license":"CC BY 4.0","url":"https://archive.ics.uci.edu/dataset/352/online%2Bretail"}
METHOD=[
"交易行粒度；完全一致的八字段行按工作口径去重，不能确定原始业务上是否为重复扫描；保留去重前正向金额敏感性。",
"正向交易＝非C开头单号、数量>0、单价>0、时间/单号/商品编号有效。金额＝数量×单价，英镑；含运费、服务等可能的非商品项目，不称净营收或利润。",
"取消单负向金额单独呈现（C开头且数量<0、单价>0）；其他负向、零价等排除并计数，不假设均为退款，不将取消金额与销售自动相抵。",
"订单按单号去重；同订单不同客户编号时仅在整体订单统计计一次，客户分析排除该冲突订单；无客户编号不影响整体交易金额。",
"复购＝观察到至少两张正向订单的已识别客户比例，不是未来复购预测。RFM参照日＝最后正向交易日次日，R为距最近购买天数、F为订单数、M为正向金额。",
"RFM用明确规则划分：90天内且复购且金额≥客户金额第75百分位（nearest rank）为近期高价值；90天内其他复购、90天内单次、90天外为其余互斥组。非统计聚类。",
"次月复购：按首次观察购买月分组，有次月完整观察窗口才纳入分母，首月不保证真实首次购买；仅衡量次月有订单，不代表长期留存。",
"数据为历史零售交易，含批发客；不推断人口属性、购买动机、满意度、真实流失、利润或因果。最后月份不完整；不能直接比较整月销售。"
]
def ident(v):
    if v is None or v=="":return ""
    if isinstance(v,float) and v.is_integer():return str(int(v))
    return str(v).strip()
def minor(v):
    d=Decimal(str(v))*10000
    if not d.is_finite() or d!=d.to_integral_value():raise ValueError("单价精度超四位或无效")
    return int(d)
def money(v):return round(v/10000,4)
def ratio(a,b):return round(a/b*100,4) if b else None
def workbook_bytes(raw):
    if len(raw)>100_000_000:raise ValueError("文件超过100MB")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[i for i in z.infolist() if not i.is_dir()]
        if any(i.filename=="[Content_Types].xml" for i in names):return raw
        files=[i for i in names if i.filename.lower().endswith(".xlsx")]
        if len(files)!=1 or files[0].file_size>100_000_000:raise ValueError("ZIP必须包含一个不超过100MB的xlsx")
        return z.read(files[0])
def normalize(row):
    if len(row)!=8:raise ValueError("列数不匹配")
    return tuple(row)
def analyze_rows(rows,source_hash="",name=""):
    counts=Counter(); missing=Counter(); seen=set(); month=defaultdict(lambda:[0,0,set()]); country=defaultdict(lambda:[0,0,set()]); product=defaultdict(lambda:[0,0,Counter()])
    orders={}; dup_value=0; raw_pos=0; total=0; cancel_value=0; known_value=0; first=None; last=None
    for raw in rows:
        row=normalize(raw)
        if all(x is None for x in row):continue
        counts["raw_rows"]+=1
        for h,v in zip(HEADERS,row):
            if v is None or (isinstance(v,str) and not v.strip()):missing[h]+=1
        inv,stock,desc,q,dt,price,cid,ct=row
        inv,stock,cid,ct=map(ident,(inv,stock,cid,ct))
        try:
            if not isinstance(dt,datetime) or not inv or not stock:raise ValueError()
            qty=Decimal(str(q))
            if not qty.is_finite() or qty!=qty.to_integral_value():raise ValueError()
            qty=int(qty);p=minor(price);amount=qty*p
            valid=True
        except (ValueError,InvalidOperation,TypeError):valid=False;qty=p=amount=0
        positive=valid and not inv.upper().startswith("C") and qty>0 and p>0
        if positive:raw_pos+=amount
        if row in seen:
            counts["exact_duplicates"]+=1
            if positive:dup_value+=amount
            continue
        seen.add(row);counts["unique_rows"]+=1
        if not valid:counts["invalid_required"]+=1;continue
        if first is None or dt<first:first=dt
        if last is None or dt>last:last=dt
        if not positive:
            if inv.upper().startswith("C") and qty<0 and p>0:counts["cancel_negative_rows"]+=1;cancel_value+=amount
            elif inv.upper().startswith("C"):counts["other_cancel_rows"]+=1
            elif qty<0:counts["other_negative_qty_rows"]+=1
            elif qty==0:counts["zero_qty_rows"]+=1
            elif p<=0:counts["nonpositive_price_rows"]+=1
            else:counts["other_excluded_rows"]+=1
            continue
        counts["positive_rows"]+=1;total+=amount
        if not cid:counts["positive_missing_customer_rows"]+=1
        else:known_value+=amount
        m=dt.strftime("%Y-%m")
        for agg,key in ((month,m),(country,ct or "未知")):
            a=agg[key];a[0]+=amount;a[1]+=qty;a[2].add(inv)
        a=product[stock];a[0]+=amount;a[1]+=qty;a[2][ident(desc) or "未提供"]+=1
        if inv not in orders:orders[inv]=[0,set(),dt,set()]
        a=orders[inv];a[0]+=amount;a[2]=max(dt,a[2]);a[3].add(m)
        if cid:a[1].add(cid)
    if not orders:raise ValueError("没有符合口径的正向交易记录")
    pos_last=max(a[2] for a in orders.values());ref=pos_last.date()+timedelta(days=1)
    customers=defaultdict(lambda:[0,0,None,set()])
    conflict=multi=0;unidentified=0
    for inv,(amount,cids,dt,months) in orders.items():
        if len(months)>1:multi+=1
        if len(cids)!=1:
            if len(cids)>1:conflict+=1
            else:unidentified+=1
            continue
        c=customers[next(iter(cids))];c[0]+=amount;c[1]+=1;c[2]=max(c[2],dt) if c[2] else dt;c[3].update(months)
    n=len(customers); repeat=sum(c[1]>=2 for c in customers.values())
    vals=sorted(c[0] for c in customers.values()); threshold=vals[math.ceil(n*.75)-1] if n else None
    seg=defaultdict(lambda:[0,0,0]); cohorts=defaultdict(lambda:[0,0]);cust_total=sum(vals)
    for amount,f,d,months in customers.values():
        r=(ref-d.date()).days
        key="90天外购买" if r>90 else "近期单次购买" if f==1 else "近期高价值复购" if amount>=threshold else "近期其他复购"
        a=seg[key];a[0]+=1;a[1]+=amount;a[2]+=f
        start=min(months);y,m=map(int,start.split("-"));nm=f"{y+(m==12):04d}-{m%12+1:02d}"
        # Use only full next months within observed positive window.
        ny,mm=map(int,nm.split("-"));end=datetime(ny+(mm==12),mm%12+1,1).date()-timedelta(days=1)
        if end<=pos_last.date():
            a=cohorts[start];a[0]+=1;a[1]+=nm in months
    def breakdown(agg,label):
        return [{label:k,"gross_gbp":money(a[0]),"units":a[1],"orders":len(a[2]),"share_pct":ratio(a[0],total)} for k,a in agg.items()]
    monthly=sorted(breakdown(month,"month"),key=lambda x:x["month"])
    countries=sorted(breakdown(country,"country"),key=lambda x:-x["gross_gbp"])
    products=sorted([{"stock_code":k,"description":a[2].most_common(1)[0][0],"gross_gbp":money(a[0]),"units":a[1],"share_pct":ratio(a[0],total)} for k,a in product.items()],key=lambda x:-x["gross_gbp"])[:20]
    audit=dict(counts);audit.update({"missing":{h:missing[h] for h in HEADERS},"duplicate_positive_gbp":money(dup_value),"raw_positive_gbp":money(raw_pos),"cancel_negative_gbp":money(cancel_value),"customer_conflict_orders":conflict,"unidentified_orders":unidentified,"multi_month_orders":multi})
    exclusions=sum(v for k,v in counts.items() if k in ("invalid_required","cancel_negative_rows","other_cancel_rows","other_negative_qty_rows","zero_qty_rows","nonpositive_price_rows","other_excluded_rows"))
    checks={"raw_rows_reconcile":counts["raw_rows"]==counts["exact_duplicates"]+counts["unique_rows"],"classified_rows_reconcile":counts["unique_rows"]==counts["positive_rows"]+exclusions,"positive_value_reconcile":raw_pos==total+dup_value,"month_value_reconcile":sum(a[0] for a in month.values())==total,"country_value_reconcile":sum(a[0] for a in country.values())==total,"product_value_reconcile":sum(a[0] for a in product.values())==total,"order_value_reconcile":sum(a[0] for a in orders.values())==total,"segments_reconcile":sum(a[0] for a in seg.values())==n and sum(a[1] for a in seg.values())==cust_total,"customer_orders_reconcile":sum(c[1] for c in customers.values())+conflict+unidentified==len(orders),"cohorts_bounded":all(0<=a[1]<=a[0] for a in cohorts.values())}
    if not all(checks.values()):raise ValueError("内部对账失败")
    return {"version":"0.9.0","source_filename":name,"workbook_sha256":source_hash,"source":SOURCE if source_hash=="43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d" else {"title":"用户导入数据（来源待确认）"},"methods":METHOD,"audit":audit,"summary":{"start":first.isoformat(),"end":last.isoformat(),"reference_date":ref.isoformat(),"positive_gbp":money(total),"orders":len(orders),"units":sum(a[1] for a in month.values()),"average_order_gbp":round(money(total)/len(orders),4),"identified_customers":n,"repeat_customers":repeat,"repeat_pct":ratio(repeat,n),"identified_line_value_pct":ratio(known_value,total),"rfm_value_threshold_gbp":money(threshold) if threshold is not None else None,"rfm_assigned_order_gbp":money(cust_total)},"monthly":monthly,"countries":countries,"top_products":products,"segments":[{"segment":k,"customers":a[0],"gross_gbp":money(a[1]),"orders":a[2],"customer_share_pct":ratio(a[0],n)} for k,a in sorted(seg.items())],"cohorts":[{"first_observed_month":k,"eligible_customers":a[0],"next_month_buyers":a[1],"next_month_pct":ratio(a[1],a[0])} for k,a in sorted(cohorts.items())],"checks":checks}
def analyze_workbook(raw,name=""):
    buf=workbook_bytes(raw)
    w=load_workbook(io.BytesIO(buf),read_only=True,data_only=True)
    try:
        if len(w.worksheets)!=1:raise ValueError("需要单一交易明细工作表")
        it=w.active.iter_rows(values_only=True)
        if tuple(next(it,()))!=HEADERS:raise ValueError("字段名或顺序不匹配 UCI Online Retail 模板")
        return analyze_rows(it,sha256(buf).hexdigest(),name)
    finally:w.close()
def ai_summary(r):
    # Only aggregates. No customer-level identifiers or raw records.
    x={k:r[k] for k in ("source","summary","audit","monthly","segments","cohorts","checks","methods")}
    x["countries"]=r["countries"][:10]
    # Product descriptions can be arbitrary user data; omit from cloud summary.
    x["top_products"]=[{k:v for k,v in p.items() if k!="description"} for p in r["top_products"][:10]]
    s="以下为Python确定性统计汇总（英镑），非模型生成。仅使用已给数值，逐项引用字段来源；勿将正向交易值称净收入，勿虚构满意度、动机、因果、实际流失或未来结果。输出可实施且明确待验证的策略。\n"+json.dumps(x,ensure_ascii=False,separators=(",",":"))
    if len(s)>20000:raise ValueError("摘要超过工作流字段限制")
    return s
