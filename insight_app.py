"""INSIGHT AI local-first workbench. Original app.py remains independent."""
import streamlit as st
from modules.workbench_ui import VERSION,PAGES,DESCRIPTIONS,label,public_case,metrics,survey_demo

st.set_page_config(page_title="INSIGHT AI · Research Workbench",layout="wide")
# Static CSS only. Do not interpolate research data or user-controlled HTML.
st.markdown("""<style>
:root{--insight-ink:#18344c;--insight-accent:#177c80;}
[data-testid="stMainBlockContainer"], .block-container{max-width:1440px;padding-top:2rem;padding-bottom:3rem;}
[data-testid="stSidebar"]{border-right:1px solid #dce5ec;}
[data-testid="stMetric"]{border:1px solid #9aaebc55;border-radius:10px;padding:14px 16px;min-height:99px;}
[data-testid="stMetricValue"]{font-variant-numeric:tabular-nums;font-size:clamp(20px,2.05vw,32px);}
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button{border-radius:7px;}
.insight-head{padding:21px 26px;margin-bottom:18px;border-radius:12px;color:#fff;
background:linear-gradient(112deg,#132f44,#164f5d);}
.insight-head h1{color:#fff!important;font-size:2rem;margin:0;padding:0;line-height:1.3;}
.insight-head p{color:#dcebf0;margin:8px 0 0;line-height:1.45;}
</style>""",unsafe_allow_html=True)

def tr(zh,en):return en if english else zh
def navigate(page):
    st.session_state["s110_legacy_view"]=False
    st.session_state["nav093"]=page
def main_navigation():
    st.session_state["s110_legacy_view"]=False
def open_legacy():
    st.session_state["s110_legacy_view"]=True
def open_demo():
    st.session_state["r090_current"]=public_case()
    navigate("零售交易")
def home():
    import plotly.graph_objects as go
    subtitle=tr("商业研究与消费者洞察 · 本地统计、经授权的 AI 研究和证据可追溯报告",
                "Local statistics, opt-in AI research and evidence-traceable reporting")
    st.markdown('<div class="insight-head"><h1>INSIGHT AI</h1><p>'+subtitle+'</p></div>',unsafe_allow_html=True)
    st.subheader(tr("选择你要完成的工作","Choose your research task"))
    for row in (range(2),range(2,4)):
        for col,index in zip(st.columns(2),row):
            with col:
                name=PAGES[index+1]
                with st.container(border=True):
                    st.markdown("**"+label(name,english)+"**")
                    st.write(DESCRIPTIONS[index][int(english)])
                    st.button(tr("进入"+name,"Open "+label(name,True)),key="open095_"+str(index),on_click=navigate,args=(name,))
    st.caption(tr("数据清洗、定量统计、零售分析、资料整理和本地录音转写/文字识别不需要付费 AI；媒体工具首次需额外安装。","Cleaning, statistics, retail, material preparation and local media processing need no paid AI; media tools require initial setup."))
    st.divider()
    st.subheader(tr("公开案例 · 零售交易驾驶舱","Public case · Retail dashboard"))
    r=public_case();s=r["summary"]
    st.caption(tr("UCI Online Retail（2010–2011 年历史数据） · GBP · 内置已计算汇总，非实时数据",
                  "UCI Online Retail (2010–2011 historical data) · GBP · precomputed aggregate, not live data"))
    labs=tr(("正向交易额（非净营收）","正向订单","已识别客户","观察期复购比例"),
            ("Positive transaction value","Positive orders","Identified customers","Observed repeat share"))
    for col,k,v in zip(st.columns(4),labs,metrics(r)):col.metric(k,v)
    chart,context=st.columns([2,1])
    with chart:
        xs=[row["month"] for row in r["monthly"]];ys=[row["gross_gbp"] for row in r["monthly"]]
        fig=go.Figure(go.Scatter(x=xs,y=ys,mode="lines+markers",line=dict(color="#167c80",width=3),
                    hovertemplate="%{x}<br>£%{y:,.2f}<extra></extra>"))
        fig.update_layout(template="plotly_white",height=290,margin={"l":12,"r":12,"t":38,"b":20},
                          title=tr("月度正向交易额（GBP）","Monthly positive transaction value (GBP)"),
                          xaxis={"type":"category","tickangle":-35},yaxis={"rangemode":"tozero","tickprefix":"£"})
        st.plotly_chart(fig,width="stretch",key="overview095_monthly")
    with context:
        st.markdown("**"+tr("研究口径","Interpretation")+"**")
        st.write(tr("正向交易额不是净营收；已识别客户中观察到多次购买的比例不是未来留存率。最后一个月不完整。",
                    "Positive transaction value is not net revenue. Observed repeat purchases are not future retention. The final month is incomplete."))
        st.caption(tr("原始交易行数 ","Source transaction rows ")+f"{r['audit']['raw_rows']:,}")
        st.markdown("[UCI Online Retail · CC BY 4.0](https://doi.org/10.24432/C5BW33)")
        st.button(tr("打开完整公开案例","Open full public case"),key="overview095_demo",on_click=open_demo,type="primary")
    with st.expander(tr("首次使用：5 分钟体验","First run: five-minute walkthrough")):
        st.write(tr("1. 打开完整公开案例，查看图表并导出 HTML / Excel。\n\n2. 下载模拟问卷 CSV，在数据质量与清洗或定量研究模块上传，练习缺失处理和分析。\n\n3. 如需 AI 研究，进入专业研究工作室，自备服务商密钥，确认数据授权后再提交。无需充值才能体验离线功能。",
                    "1. Open the public case and export HTML / Excel.\n\n2. Download a synthetic survey CSV and upload it in Data quality or Quantitative research.\n\n3. For AI research, bring your own provider key and explicitly authorize transmission. Offline exploration needs no paid API."))
        st.download_button(tr("下载模拟问卷 CSV（非真实调查）","Download synthetic survey CSV"),survey_demo(),"synthetic_survey_demo.csv","text/csv",key="demo095_csv")
    st.caption(tr("离线统计无需 API Key；AI 请求按服务商计费。模型输出不是独立实证验证。",
                  "Offline analysis needs no API key. AI requests are billed by providers. AI output is not independent empirical validation."))

st.sidebar.title("INSIGHT AI")
st.sidebar.caption("Community · V"+VERSION)
lang=st.sidebar.radio("语言 / Language",("中文","English"),horizontal=True,key="lang095")
english=lang=="English"
page=st.sidebar.radio(tr("研究模块","Workspace"),PAGES[:-1],key="nav093",format_func=lambda p:label(p,english),on_change=main_navigation)
with st.sidebar.expander(tr("高级设置","Advanced settings")):
    st.button(tr("兼容旧 Dify 工作流","Legacy Dify workflow"),key="s110_legacy",on_click=open_legacy)
if st.session_state.get("s110_legacy_view"):
    page=PAGES[-1]
    st.sidebar.button(tr("返回工作台","Return to overview"),key="s110_back",on_click=navigate,args=(PAGES[0],))
if english and page!="工作台":st.info("Navigation is bilingual. Detailed research tools and exported reports currently use Chinese.")
if st.session_state.get("s092_bridge_pending") and page!="专业研究工作室":
    st.sidebar.info(tr("有待导入的研究资料。","Research materials ready to import."))
    st.sidebar.button(tr("前往专业研究","Open research studio"),on_click=navigate,args=("专业研究工作室",))
st.sidebar.caption(tr("本机统计 · AI 须明确授权","Local statistics · opt-in AI"))
if page=="工作台":
    home()
elif page=="数据质量与清洗":
    from modules.data_center import render_data_center
    from modules.smart_clean_ui import render as render_smart_clean
    smart, basic = st.tabs(["智能清洗与分析", "基础清洗（原有功能）"])
    with smart:
        render_smart_clean()
    with basic:
        render_data_center()
elif page=="定量研究":
    from modules.quantitative_center import render_quantitative_center
    render_quantitative_center()
elif page=="零售交易":
    from modules.retail_center import render_retail_center
    render_retail_center(standalone=True)
elif page=="专业研究工作室":
    from modules.research_studio_center import render_research_studio
    render_research_studio(include_retail=False)
else:
    from modules.workbench_ui import legacy_configured
    if legacy_configured():
        from modules.analysis_center import render_analysis_center
        render_analysis_center()
    else:
        st.header(tr("高级兼容 · 可选 Dify 工作流","Advanced compatibility · optional Dify workflow"))
        st.info(tr("此社区版未附带私人 Dify 配置。此旧版功能仅在配置兼容工作流后可用；其他研究功能可独立使用。",
                   "This community package does not include private Dify configuration. The legacy tool requires a compatible workflow; other research tools work independently."))
        st.button(tr("前往专业研究工作室","Open research studio"),key="legacy096_studio",on_click=navigate,args=("专业研究工作室",))
        st.caption(tr("这是为已有 Dify 工作流的高级用户保留的入口。普通用户无需配置；请勿上传密钥。",
                      "For users who already have a compatible Dify workflow; ordinary users need no configuration. Never publish credentials."))
        with st.expander(tr("技术配置（仅已有旧工作流的用户）","Technical configuration (legacy users only)")):
            st.code(".streamlit/secrets.toml\ndata/dify_api_schema.json",language="text")
