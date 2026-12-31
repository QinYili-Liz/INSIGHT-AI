"""Offline, escaped report charts. No browser scripts or external assets."""
import html,math

def is_trend(title):
    return title.startswith(("月度正向交易额","首次观察购买队列次月购买率"))

def trend_html(title,unit,group):
    e=lambda x:html.escape(str(x),quote=True)
    pts=[(str(x["指标"]),float(x["数值"])) for x in group if isinstance(x["数值"],(int,float)) and math.isfinite(x["数值"])]
    if not pts:return "<p>暂无有效数据</p>"
    lo=min(0,min(y for _,y in pts));hi=100 if unit=="%" else max(1,max(y for _,y in pts))
    if hi<=lo:hi=lo+1
    W,H=920,350
    left,right=122,835
    x=lambda i:left+(right-left)*i/max(1,len(pts)-1)
    y=lambda v:260-220*(v-lo)/(hi-lo)
    fmt=lambda v:f"{v:,.2f}".rstrip("0").rstrip(".")
    def short_label(label):
        label=label.replace("（边界月）","*")
        return label if len(label)<=10 else label[:9]+"…"
    g=[f'<svg class="trend" viewBox="0 0 {W} {H}" role="img" aria-label="{e(title)}" xmlns="http://www.w3.org/2000/svg">']
    for i in range(5):
        val=lo+(hi-lo)*i/4; yy=y(val)
        g.append(f'<path d="M{left} {yy:.2f} H{right}" stroke="#dbe5eb"/><text x="{left-10}" y="{yy+4:.2f}" text-anchor="end">{e(fmt(val))}</text>')
    g.append('<polyline fill="none" stroke="#197c80" stroke-width="3" points="'+' '.join(f'{x(i):.2f},{y(v):.2f}' for i,(_,v) in enumerate(pts))+'"/>')
    for i,(label,v) in enumerate(pts):
        xx=x(i);yy=y(v)
        g.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="4.5" fill="#197c80"><title>{e(label)}：{e(fmt(v))} {e(unit)}</title></circle>')
        if len(pts)<=15 or i%max(1,len(pts)//10)==0 or i==len(pts)-1:
            g.append(f'<text transform="translate({xx:.2f},278) rotate(37)" text-anchor="start">{e(short_label(label))}</text>')
    g.append('</svg>')
    g.append('<details><summary>查看图表精确数值</summary><table><thead><tr><th>期间</th><th>'+e(unit)+'</th></tr></thead><tbody>'+''.join('<tr><td>'+e(k)+'</td><td>'+e(str(v))+'</td></tr>' for k,v in pts)+'</tbody></table></details>')
    if any("边界月" in k for k,_ in pts):g.append('<small>* 边界月可能不完整，不宜直接比较同比或环比。</small>')
    return ''.join(g)

STYLE=""" .trend{width:100%;height:auto;display:block;min-width:500px}.trend text{font:12px Arial,sans-serif;fill:#3a5265}details{border:1px solid #dce5eb;border-radius:8px;background:#fff;margin:12px 0;padding:10px 16px;overflow:auto}summary{cursor:pointer;font-weight:600;color:#17354c;padding:6px 0}.appendix article{margin:4px 0}.chart{overflow:auto} @media print{details{border:0;padding:0}.trend{min-width:0}} """
