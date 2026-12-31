"""Report exports and durable aggregate store. Store only aggregates, no raw transactions."""
from pathlib import Path
from hashlib import sha256
import io,json,html,os,tempfile
from openpyxl import Workbook
from openpyxl.chart import BarChart,LineChart,Reference
from modules.report_visuals import is_trend,trend_html,STYLE
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter

STORE=Path(__file__).resolve().parents[1]/"data"/"retail_reports"
NAMES={"month":"月份","country":"国家/地区","gross_gbp":"正向交易额 GBP","units":"数量","orders":"订单数","share_pct":"金额占比 %","stock_code":"商品编码","description":"名称（最常见）","segment":"RFM规则分组","customers":"客户数","customer_share_pct":"客户占比 %","first_observed_month":"首次观察购买月","eligible_customers":"符合观察窗客户数","next_month_buyers":"次月购买人数","next_month_pct":"次月购买率 %"}
def save_report(r):
    raw=json.dumps(r,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()
    key=sha256(raw).hexdigest()
    STORE.mkdir(parents=True,exist_ok=True)
    fd,p=tempfile.mkstemp(dir=STORE,prefix=".tmp")
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(p,STORE/(key+".json"))
    finally:
        if os.path.exists(p):os.unlink(p)
    return key
def load_report(key):
    if len(key)!=64 or any(c not in "0123456789abcdef" for c in key):raise ValueError("无效报告标识")
    b=(STORE/(key+".json")).read_bytes()
    if sha256(b).hexdigest()!=key:raise ValueError("报告校验和不匹配")
    return json.loads(b)
def list_reports():
    return sorted([p.stem for p in STORE.glob("*.json")],key=lambda x:(STORE/(x+".json")).stat().st_mtime,reverse=True) if STORE.exists() else []
def cell(v):
    if isinstance(v,(list,dict)):return json.dumps(v,ensure_ascii=False)
    return "未提供" if v is None else v
def tables(r):
    def pairs(d):return [{"项目":k,"值":cell(v)} for k,v in d.items()]
    return [("来源与校验",pairs(dict(r["source"],workbook_sha256=r["workbook_sha256"],source_filename=r["source_filename"]))),("交易概况",pairs(r["summary"])),("质量审计",pairs(r["audit"])),("月度趋势",r["monthly"]),("市场分布",r["countries"]),("商品TOP20",r["top_products"]),("RFM规则分组",r["segments"]),("次月复购",r["cohorts"]),("内部对账",pairs(r["checks"])),("分析口径", [{"说明":x} for x in r["methods"]])]
def make_xlsx(r):
    w=Workbook();w.remove(w.active)
    for n,(name,rows) in enumerate(tables(r),1):
        s=w.create_sheet(f"{n:02d}_{name}")
        keys=list(dict.fromkeys(k for x in rows for k in x))
        if not keys:keys=["说明"];rows=[{"说明":"无满足口径的记录"}]
        for i,k in enumerate(keys,1):
            c=s.cell(1,i,NAMES.get(k,k));c.font=Font(color="FFFFFF",bold=True);c.fill=PatternFill("solid",fgColor="17354C");s.column_dimensions[get_column_letter(i)].width=28 if len(keys)>2 else (80 if i==2 or len(keys)==1 else 35)
        for i,row in enumerate(rows,2):
            for j,k in enumerate(keys,1):
                v=cell(row.get(k));c=s.cell(i,j)
                if isinstance(v,(int,float,bool)):c.value=v
                else:c.value=str(v);c.data_type="s"
                c.alignment=Alignment(wrap_text=True,vertical="top")
            s.row_dimensions[i].height=44
        s.freeze_panes="A2";s.auto_filter.ref=s.dimensions
    for index,title,label,value in [(3,"月度正向交易额（边界月可能不完整）","month","gross_gbp"),(4,"主要市场正向交易额","country","gross_gbp"),(6,"RFM规则分组客户数","segment","customers"),(7,"完整次月观察窗购买率","first_observed_month","next_month_pct")]:
        ws=w.worksheets[index]
        cols={c.value:c.column for c in ws[1]}
        x,y=cols.get(NAMES[label]),cols.get(NAMES[value])
        if ws.max_row<2 or not x or not y:continue
        c=LineChart() if index in (3,7) else BarChart()
        if index not in (3,7):c.type="col"
        else:c.y_axis.scaling.min=0
        if index==7:c.y_axis.scaling.max=100
        c.title=title;c.legend=None;c.width=23;c.height=10
        # Countries only top 10, the full table remains available.
        last=min(ws.max_row,11) if index==4 else ws.max_row
        c.add_data(Reference(ws,min_col=y,min_row=1,max_row=last),titles_from_data=True)
        c.set_categories(Reference(ws,min_col=x,min_row=2,max_row=last))
        ws.add_chart(c,"J2")
    b=io.BytesIO();w.save(b);return b.getvalue()
def make_html(r):
    e=lambda x:html.escape(str(cell(x)),quote=True)
    from modules.research_studio_audit import groups
    parts=[]
    q=r["summary"]
    parts.append("<section><h2>交易总览</h2><div class='kpis'>"+''.join("<div>"+e(label)+"<strong>"+e(value)+"</strong></div>" for label,value in [("正向交易额（非净营收）",f"£{q['positive_gbp']:,.2f}"),("正向订单数",f"{q['orders']:,}"),("已识别客户",f"{q['identified_customers']:,}"),("观察期复购比例","未提供" if q["repeat_pct"] is None else f"{q['repeat_pct']:.2f}%")])+"</div></section>")
    parts.append("<section><h2>数据来源与观察范围</h2><p>"+e(r["source"].get("title"))+" · "+e(q["start"][:10])+" 至 "+e(q["end"][:10])+" · GBP</p><p>内部对账 "+str(sum(r["checks"].values()))+"/"+str(len(r["checks"]))+"。历史样本可能含批发客户，边界月可能不完整，复购比例不是未来留存。</p></section>")
    for title,unit,rows in groups(r):
        if not rows:continue
        if is_trend(title):
            parts.append("<section class='chart'><h2>"+e(title)+"</h2><p>单位："+e(unit)+" · 本地计算</p>"+trend_html(title,unit,rows)+"</section>")
            continue
        top=100 if unit=="%" else max([x["数值"] for x in rows]+[1])
        parts.append("<section><h2>"+e(title)+"</h2><p>横轴：0 至 "+e(f"{top:,.2f}")+" "+e(unit)+" · 本地计算</p>"+''.join("<div class='barrow'><span>"+e(x["指标"])+"</span><div class='track'><div class='bar' style='width:"+str(min(100,max(0,x["数值"]/top*100)))+"%'></div></div><b>"+e(f'{x["数值"]:,.4f}'.rstrip("0").rstrip("."))+" "+e(unit)+"</b></div>" for x in rows)+"</section>")
    parts.append("<section><h2>证据与方法附录</h2><p>查看审计、来源、明细与口径；打印完整报告前请展开附录。</p></section>")
    for name,rows in tables(r):
        keys=list(dict.fromkeys(k for x in rows for k in x))
        parts.append("<details><summary>"+e(name)+"</summary>"+("<table><thead><tr>"+"".join("<th>"+e(NAMES.get(k,k))+"</th>" for k in keys)+"</tr></thead><tbody>"+"".join("<tr>"+"".join("<td>"+e(x.get(k))+"</td>" for k in keys)+"</tr>" for x in rows)+"</tbody></table>" if rows else "<p>无满足口径的记录</p>")+"</details>")
    return '<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><title>INSIGHT AI 零售交易分析报告</title><style>body{font:15px/1.6 Arial,sans-serif;margin:0;background:#f2f5f8;color:#18344a}main{max-width:1150px;margin:auto;padding:30px}header{background:#17354c;color:white;border-radius:12px;padding:28px}section{background:white;border-radius:12px;padding:20px;margin:20px 0;overflow:auto}table{width:100%;border-collapse:collapse}th,td{padding:8px;border-bottom:1px solid #dce5eb;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#e5edf2}td{max-width:720px}h2{font-size:20px}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px}.kpis>div{background:#edf5f6;border-left:4px solid #197c80;padding:12px}.kpis strong{display:block;font-size:24px}.barrow{display:grid;grid-template-columns:30% 1fr 23%;gap:10px;align-items:center;margin:8px 0}.track{background:#e8eef1;height:18px}.bar{background:#29778d;height:100%;print-color-adjust:exact;-webkit-print-color-adjust:exact}.barrow b{text-align:right}@media print{body{background:white}main{padding:0}section{padding:4px}header{background:white;color:black}}' + STYLE + '</style><main><header><p>INSIGHT AI V1.2.3 · 确定性交易分析</p><h1>零售交易行为与增长机会</h1><p>历史交易资料，不等于净营收、未来预测或消费者动机研究。</p></header>'+''.join(parts)+'</main></html>'
