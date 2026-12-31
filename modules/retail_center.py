"""Streamlit UI for deterministic offline transaction research."""
import json
from pathlib import Path
import streamlit as st
import plotly.graph_objects as go
from modules import retail_engine as eng, retail_reports as rep

def render_retail_center(standalone=False):
    st.header("商业数据研究 · 零售交易")
    st.caption("适合已有交易明细：分析交易金额、市场、商品、客户分组及观察期复购。全部在本机计算，不需 AI 密钥。")
    st.info("没有自己的订单数据？先打开公开案例，查看图表与导出报告。自己的交易表须使用下方指定格式及 GBP（英镑）金额。")
    with st.expander("选择交易数据来源",expanded=standalone):
        tabs=st.tabs(["公开真实案例","导入并计算","本地历史"])
        current=None
        with tabs[0]:
            st.caption("UCI Online Retail · Daqing Chen (2015) · CC BY 4.0 · 2010–2011 历史交易")
            st.markdown("[原始数据与许可](https://doi.org/10.24432/C5BW33)")
            if st.button("打开公开零售案例（无需上传）",key="r090_case"):
                current=json.loads(Path(__file__).with_name("retail_case.json").read_text(encoding="utf8"))
                st.session_state["r090_current"]=current
        with tabs[1]:
            from modules.usability import retail_template
            st.download_button("下载交易明细 Excel 空白模板",retail_template(),"retail_transaction_template.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",key="r122_template")
            with st.expander("模板填写说明（必须是英镑 GBP）"):
                st.write("每行一项订单商品，第一行为固定英文列名，不要改名。InvoiceNo 订单号；StockCode 商品编号；Description 商品名称；Quantity 数量；InvoiceDate Excel 日期时间；UnitPrice 英镑单价；CustomerID 客户编号（可空）；Country 国家/地区。取消订单号以 C 开头。其他币种须先可靠换算为 GBP，本工具不自动换汇。")
            file=st.file_uploader("上传符合模板的 Excel 或仅含一个 Excel 的 ZIP",type=["xlsx","zip"],key="r090_upload")
            st.caption("计算在本机进行，约数十秒至数分钟。不会把原始交易或客户编号发往云端。")
            if st.button("开始离线审计与统计",disabled=file is None,key="r090_calc"):
                try:
                    with st.spinner("正在读取交易、审计以及计算…"):
                        current=eng.analyze_workbook(file.getvalue(),file.name)
                        rep.save_report(current);st.session_state["r090_current"]=current
                    st.success("统计完成，汇总报告已保存。")
                except Exception as e:st.error("未生成报告："+str(e))
        with tabs[2]:
            ids=rep.list_reports()
            if ids:
                sel=st.selectbox("选择已保存的汇总报告",ids,key="r090_hist")
                if st.button("打开报告",key="r090_read"):
                    try:st.session_state["r090_current"]=rep.load_report(sel)
                    except Exception as e:st.error(str(e))
            else:st.info("暂无已保存的零售交易报告。")
        r=st.session_state.get("r090_current")
        if not r:
            st.info("请选择公开案例，或上传自己的数据后开始计算。")
            return
        s=r["summary"];a=r["audit"]
        st.subheader("交易概况")
        st.caption("来源："+str(r["source"].get("title"))+" ｜ "+s["start"][:10]+" 至 "+s["end"][:10]+" ｜ GBP")
        c=st.columns(4)
        c[0].metric("正向交易额（非净营收）",f"£{s['positive_gbp']:,.2f}")
        c[1].metric("正向订单数",f"{s['orders']:,}")
        c[2].metric("已识别客户",f"{s['identified_customers']:,}")
        c[3].metric("观察期复购比例","未提供" if s["repeat_pct"] is None else f"{s['repeat_pct']:.2f}%")
        st.warning("公开历史案例含批发客户；自己的数据需核实客户类型及末月是否完整。观察期复购不代表未来留存。")
        def plot(title,data,x,y,key,kind="bar"):
            if not data:return
            xx=[i[x] for i in data];yy=[i[y] for i in data]
            trace=go.Scatter(x=xx,y=yy,mode="lines+markers",line={"color":"#197C80"}) if kind=="line" else go.Bar(x=xx,y=yy,marker_color="#29778D")
            fig=go.Figure(trace);fig.update_layout(title=title,template="plotly_white",height=340,margin={"l":12,"r":12,"t":55,"b":35},xaxis_tickangle=-25)
            st.plotly_chart(fig,width="stretch",key=key)
        if standalone:
            left,right=st.columns(2)
            with left:plot("月度正向交易额（GBP）",r["monthly"],"month","gross_gbp","r090_m","line")
            with right:plot("主要市场正向交易额（GBP）",r["countries"][:10],"country","gross_gbp","r090_country")
            left,right=st.columns(2)
            with left:plot("按近期购买、频次和金额分组 · 客户数（RFM）",r["segments"],"segment","customers","r090_rfm")
            with right:plot("次月购买率（%，完整观察窗）",r["cohorts"],"first_observed_month","next_month_pct","r090_cohort","line")
        else:
            plot("月度正向交易额（GBP）",r["monthly"],"month","gross_gbp","r090_m","line")
            plot("主要市场正向交易额（GBP）",r["countries"][:10],"country","gross_gbp","r090_country")
            plot("按近期购买、频次和金额分组 · 客户数（RFM）",r["segments"],"segment","customers","r090_rfm")
            plot("次月购买率（%，完整观察窗）",r["cohorts"],"first_observed_month","next_month_pct","r090_cohort","line")
        for title,rows in rep.tables(r):
            with st.expander(title,expanded=title=="质量审计"): 
                if rows:st.dataframe([{rep.NAMES.get(k,k):str(rep.cell(v)) for k,v in row.items()} for row in rows],hide_index=True,width="stretch")
        st.success(f"内部对账 {sum(r['checks'].values())}/{len(r['checks'])} 项通过（不等于外部真实业务审计）")
        if st.button("保存本地汇总报告",key="r090_save"):
            try:st.success("已保存："+rep.save_report(r)[:12])
            except Exception as e:st.error(str(e))
        st.caption("Excel 适合二次分析；HTML 用浏览器查看、打印或另存 PDF；JSON 供程序复用。")
        st.download_button("下载零售交易 Excel",rep.make_xlsx(r),"INSIGHT_AI_retail.xlsx",key="r090_xlsx")
        st.download_button("下载零售交易 HTML",rep.make_html(r),"INSIGHT_AI_retail.html",mime="text/html",key="r090_html")
        st.download_button("下载汇总 JSON",json.dumps(r,ensure_ascii=False,indent=2),"INSIGHT_AI_retail.json",key="r090_json")
        if st.button("将统计汇总填入研究工作室（不调用 AI）",key="r090_bridge"):
            try:
                from modules.research_studio_core import validate_inputs
                i=dict(research_mode="quantitative_analysis",research_topic="零售交易行为与商业增长机会",brand_name="未公开名称的零售企业",market_scope="交易记录所覆盖的国家地区",research_objective="基于确定性交易数据识别客户分群、复购与市场增长机会，给出有证据的待验证策略",target_population="观察期内记录的交易与可识别客户（可能含批发客户）",product_context="正向交易额不是净营收，历史交易并不包含购买动机或满意度",research_materials=eng.ai_summary(r))
                validate_inputs(i)
                st.session_state["s092_bridge_pending"]=i
                for route in ("offline","deepseek","qwen_cn","dify"):st.session_state.pop("s092_consent_"+route,None)
                st.session_state.pop("s083_current",None)
                st.success("已准备汇总。"+("请从左侧打开专业研究工作室" if standalone else "请打开下方专业研究表单")+"，选择服务商后填入；不会自动调用模型。")
            except Exception as e:st.error(str(e))
