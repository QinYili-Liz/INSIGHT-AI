"""V0.8.4: independent research workflow UI and reporting."""
import json,time,hashlib
import plotly.graph_objects as go
from modules import research_studio_tasks as task_store
from modules import research_studio_provider as providers
from modules import research_studio_report as reports84
import streamlit as st
from modules.research_studio_core import (
    MODES,LIMITS,REQUIRED,get_key,check_connection,validate_inputs,run_workflow,
    validate_result,save_run,history,load_run
)
from modules.quantitative_store import list_reports
from modules.quantitative_center import make_summary
from modules.material_intake_ui import render_material
from modules.usability import MODE_HELP,FIELD_EXAMPLES

LABELS={"research_topic":"研究主题","brand_name":"品牌 / 企业","product_context":"产品与业务背景",
        "market_scope":"研究市场 / 地区","research_objective":"研究目的与决策问题",
        "target_population":"目标人群 / 样本范围","research_materials":"研究资料 / 统计结果 / 访谈原文"}
SECTIONS={"research_questions":"研究问题","research_hypotheses":"研究假设","methodology":"研究方法",
          "data_quality":"数据质量","questionnaire":"调查问卷","variable_dictionary":"变量字典",
          "interview_guide":"访谈提纲","analysis_plan":"分析计划","descriptive_findings":"描述统计",
          "cross_analysis_findings":"交叉分析","satisfaction_and_intention":"满意度与意愿",
          "importance_performance":"重要性与表现","qualitative_codes":"定性编码","qualitative_themes":"研究主题",
          "counterevidence":"反例检查记录","business_findings":"商业发现","strategy_recommendations":"策略建议",
          "quality_review":"模型自检","research_limitations":"研究局限","next_steps":"下一步"}
FIELD_LABEL={"question_id":"题号","question_text":"问题","question":"问题","variable_name":"变量",
             "options":"选项","skip_logic":"跳题逻辑","coding_rule":"编码规则","probes":"追问",
             "purpose":"目的","estimated_minutes":"建议分钟","name":"名称","quote":"原文","interpretation":"解释",
             "metric":"指标","value":"数值","unit":"单位","valid_n":"有效样本","source":"来源",
             "verification_status":"模型核验说明","limitation":"局限","description":"说明"}

FIELD_LABEL.update(reports84.FIELDS)

def as_markdown(result,validation):
    lines=["# INSIGHT AI 专业研究报告","", "模型输出状态："+str(result.get("execution_status")),
           "本地结构校验："+validation["status"],"非独立实证审核。",""]
    for k,v in result.get("research_context",{}).items(): lines.append(f"- {LABELS.get(k,k)}：{v}")
    for k,label in SECTIONS.items():
        content=result.get(k)
        if not content: continue
        lines+=["","## "+label]
        if isinstance(content,list):
            for row in content:
                if isinstance(row,dict):
                    lines+=[""]+[f"- {FIELD_LABEL.get(a,a)}：{json.dumps(b,ensure_ascii=False) if isinstance(b,(list,dict)) else b}" for a,b in row.items()]
                else: lines.append("- "+str(row))
        elif isinstance(content,dict):
            lines += [f"- {FIELD_LABEL.get(a,a)}：{json.dumps(b,ensure_ascii=False) if isinstance(b,(dict,list)) else b}" for a,b in content.items()]
    if validation["errors"] or validation["warnings"]:
        lines+=["","## 本地校验提示"]+["- "+x for x in validation["errors"]+validation["warnings"]]
    if validation.get("provider_metadata"):
        lines+=["","## 模型调用记录",json.dumps(validation["provider_metadata"],ensure_ascii=False,indent=2)]
    if validation.get("retail_numeric_audit"):
        lines+=["","## 本地数值核验",json.dumps(validation["retail_numeric_audit"],ensure_ascii=False,indent=2)]
    return "\n".join(lines)

def render_result(d,v,prefix,inputs=None):
    st.subheader("研究输出")
    st.caption("模型状态："+reports84.STATUS.get(d.get("execution_status"),str(d.get("execution_status")))+" ｜ 本地校验："+reports84.STATUS.get(v["status"],v["status"])+"。结构通过不代表结论已实证验证。")
    meta=v.get("provider_metadata")
    if meta:
        st.caption("直连服务商："+str(meta.get("provider"))+" ｜ 模型："+str(meta.get("requested_model"))+" ｜ Token 用量："+str(meta.get("usage") or "未返回"))
        st.caption(meta.get("cost_note",""))
    for x in v["errors"]: st.error(x)
    for x in v["warnings"]: st.warning(x)
    if v["status"]=="failed":
        st.error("输出未通过结构校验。仅展示原始结果供排查，不生成正式报告。")
        st.download_button("下载原始JSON供排查",json.dumps({"research_result":d,"local_validation":v},ensure_ascii=False,indent=2),file_name="research_studio_raw.json",key=prefix+"_raw"); st.json(d); return
    from modules.research_studio_audit import audit
    v=dict(v)
    a=audit(d,inputs)
    if a:
        v["retail_numeric_audit"]=a
        states={"matched":"已支持指标与本地汇总匹配","partial":"部分指标未支持","mismatch":"发现数值或引用差异","source_unmatched":"未匹配本地汇总"}
        st.subheader("本地数值核验")
        (st.success if a["status"]=="matched" else st.warning)(states[a["status"]])
        st.caption(a["note"])
        if a["kpis"]:
            for col,(label,value) in zip(st.columns(len(a["kpis"])),a["kpis"]):col.metric(label,value)
        if a["rows"]:
            with st.expander("逐项核验明细"):
                st.dataframe([{k:reports84.txt(x) for k,x in r.items()} for r in a["rows"]],hide_index=True,width="stretch")
        if a["references"]:
            with st.expander("证据编号检查"):st.dataframe(a["references"],hide_index=True,width="stretch")
    for field,title,key in [("business_findings","核心商业发现","statement"),("strategy_recommendations","待验证策略","recommendation")]:
        if d.get(field):
            st.subheader(title+"（模型解释，须人工审核）")
            for x in d[field]:
                st.write(x.get(key));st.caption("证据编号："+reports84.txt(x.get("evidence_ids")))
    links,notes=reports84.reference_review(d)
    if links:
        with st.expander("证据引用检查（编号关联，非语义核验）"):
            st.dataframe([{k:reports84.txt(val) for k,val in row.items()} for row in links],hide_index=True,width="stretch")
    for note in notes:
        if note not in v["warnings"]: st.warning(note)
    if links:
        # Add verification metadata only to the export copy; leave historical result intact.
        v["reference_review"]={"rows":links,"warnings":notes,"scope":"编号关联，不验证语义或因果"}
        if notes:
            v["warnings"]=list(dict.fromkeys(v["warnings"]+notes))
            v["status"]="review_required"
    mode=d["research_mode"]
    keys={"survey_design":["questionnaire","variable_dictionary","research_questions"],
          "interview_design":["interview_guide","research_questions","research_hypotheses"],
          "quantitative_analysis":["satisfaction_and_intention","importance_performance","descriptive_findings"],
          "qualitative_analysis":["qualitative_codes","qualitative_themes","counterevidence"]}[mode]
    cols=st.columns(3)
    for col,k in zip(cols,keys): col.metric(SECTIONS[k],"不适用" if a and k in ("satisfaction_and_intention","importance_performance") else ("未报告" if not d[k] else len(d[k])))
    for note in reports84.design_notes(d): st.warning(note)
    if mode in ("survey_design","interview_design"):
        from modules.design_delivery_ui import render_design
        render_design(d,prefix)
    for j,(title,unit,group) in enumerate(reports84.chart_groups(d,v)):
        fig=go.Figure(go.Bar(x=[x["数值"] for x in group],y=[x["指标"] for x in group],orientation="h",text=[str(x["数值"]) for x in group],textposition="auto",marker_color="#2C7293",customdata=[x.get("核验说明","") for x in group],hovertemplate="%{y}<br>%{x} "+unit+"<br>%{customdata}<extra></extra>"))
        if reports84.is_trend(title):
            fig=go.Figure(go.Scatter(x=[x["指标"] for x in group],y=[x["数值"] for x in group],mode="lines+markers",line=dict(color="#197c80"),hovertemplate="%{x}<br>%{y:,.2f} "+unit+"<extra></extra>"))
            fig.update_layout(title=title,height=340,margin=dict(l=10,r=20,t=50,b=80),yaxis_title=unit,xaxis_tickangle=-35,showlegend=False)
            fig.update_yaxes(rangemode="tozero")
            if unit=="%":fig.update_yaxes(range=[0,100])
        else:
            fig.update_layout(title=title,height=max(250,80+50*len(group)),margin=dict(l=10,r=20,t=50,b=35),xaxis_title=unit,yaxis=dict(autorange="reversed"),showlegend=False)
            if unit=="%": fig.update_xaxes(range=[0,100])
        st.plotly_chart(fig,width="stretch",key=prefix+"_chart_"+str(j))
        st.caption("来源：匹配的本地 Python 汇总。" if a else "模型报告值，未独立复核。编码数量不是消费者占比。")
    if mode=="quantitative_analysis":
        ms=reports84.metrics(d)
        if ms: st.dataframe([{k:reports84.txt(val) for k,val in row.items() if k!="section"} for row in ms],hide_index=True,width="stretch")
    if mode=="qualitative_analysis" and v["evidence"]:
        st.markdown("**原文引文自动核验**")
        st.dataframe([{reports84.FIELDS.get(k,k):reports84.txt(val) for k,val in x.items()} for x in v["evidence"]],hide_index=True,width="stretch")
    for k in keys+[x for x in SECTIONS if x not in keys]:
        content=d.get(k)
        if not content: continue
        with st.expander(SECTIONS[k],expanded=False):
            if isinstance(content,list):
                for i,row in enumerate(content,1):
                    if isinstance(row,dict):
                        st.text(f"{i}. "+str(row.get("question_text") or row.get("metric") or row.get("name") or row.get("question") or row.get("variable_name") or row.get("finding_id") or ""))
                        for a,b in row.items():
                            if b is not None and b!=[] and b!="":
                                st.text(f"{FIELD_LABEL.get(a,a)}：{json.dumps(b,ensure_ascii=False) if isinstance(b,(list,dict)) else b}")
                    else: st.text(str(row))
            else: st.json(content)
    st.markdown("**导出研究报告**")
    st.caption("HTML 在浏览器打开，可打印另存 PDF；Excel 用于整理与二次分析；Markdown 用于编辑文字；JSON 用于程序复用。问卷与访谈设计另有执行包。")
    st.download_button("下载专业 HTML 报告（可打印 PDF）",reports84.make_html(d,v),file_name="INSIGHT_AI_report.html",mime="text/html",key=prefix+"_html")
    try:
        book=reports84.make_xlsx(d,v)
        st.download_button("下载结构化 Excel 工作簿",book,file_name="INSIGHT_AI_report.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",key=prefix+"_xlsx")
    except Exception: st.warning("Excel导出未完成，请使用HTML或JSON（原始数据未改变）。")
    st.download_button("下载 JSON（含本地校验）",json.dumps({"research_result":d,"local_validation":v},ensure_ascii=False,indent=2),file_name="research_studio.json",mime="application/json",key=prefix+"_json")
    st.download_button("下载研究报告 Markdown",as_markdown(d,v),file_name="research_studio_report.md",mime="text/markdown",key=prefix+"_md")

def render_research_studio(include_retail=True):
    if include_retail:
        st.divider()
        from modules.retail_center import render_retail_center
        render_retail_center()
        st.divider()
    st.header("专业研究工作室")
    st.caption("从研究问题开始，准备资料、设计调查或解读证据，再导出可审核的报告。资料整理和执行包导出免费；新的 AI 报告需用户自己的服务商账户。")
    new,hist,recover_tab,execution_tab=st.tabs(["新建研究","历史报告","任务恢复","研究执行与现场访谈"])
    with new:
        options={"offline":"仅本地（不调用模型）","deepseek":"DeepSeek 官方 API","qwen_cn":"阿里百炼 · 中国内地","dify":"Dify（原有工作流）"}
        def apply_payload(values):
            for k,val in values.items():
                st.session_state["s083_"+("mode" if k=="research_mode" else k)]=val
            st.session_state["s110_source"]="直接输入 / 已有统计摘要"
            st.session_state.pop("s083_current",None)
        bridge=st.session_state.pop("s092_bridge_pending",None)
        if bridge:
            apply_payload(bridge)
            st.success("已填入本地统计/证据资料；尚未调用模型。")
        st.subheader("1 · 选择研究任务")
        mode=st.selectbox("研究模式",list(MODES),format_func=MODES.get,key="s083_mode")
        st.info(MODE_HELP[mode])
        with st.expander("首次使用？查看填写示例"):
            st.write("示例（虚构）：新加坡潮玩消费者需求与痛点；模拟品牌；目标是了解价格、库存、预约体验。根据自己的研究问题修改。")
            st.caption("定量分析应先计算真实统计摘要；定性分析可逐行输入评论或上传文件。设计模式不要求先收集实证资料。")
        if mode=="quantitative_analysis":
            reports=list_reports()
            opts={x["report_id"]:x for x in reports if isinstance(x,dict) and x.get("report_id")}
            chosen=st.selectbox("导入已保存的定量统计报告",[""]+list(opts),format_func=lambda x:opts[x].get("topic","") if x else "不导入",key="s083_quant_source")
            if chosen and st.button("填入统计摘要（替换当前草稿）",key="s083_transfer"):
                try:
                    r=opts[chosen]; summary=make_summary(r)
                    updates={"research_topic":r.get("topic",""),"brand_name":r.get("brand",""),"market_scope":r.get("market",""),"research_objective":r.get("objective",""),"product_context":"","target_population":"","research_materials":summary}
                    if any(not isinstance(v,str) or len(v)>LIMITS[k] for k,v in updates.items()):raise ValueError("统计摘要或字段超长，请缩小统计范围后重新保存；不会自动截断。")
                    apply_payload(updates)
                    st.success("已填入原始 Python 汇总，未调用模型；请确认项目背景。")
                except Exception as e:st.error(str(e))
        st.caption("带 * 的为必填；没有特定品牌或地区时填写“不适用 / 待确认”，不补造未知事实。")
        inputs={"research_mode":mode}
        for k,label in LABELS.items():
            if k=="research_materials":continue
            kwargs={"key":"s083_"+k,"max_chars":LIMITS[k],"placeholder":FIELD_EXAMPLES[k]}
            title=label+(" *" if k in REQUIRED else "")
            if k in {"research_topic","brand_name","market_scope"}:inputs[k]=st.text_input(title,**kwargs)
            else:inputs[k]=st.text_area(title,height=90,**kwargs)
        material,ready=render_material(mode)
        inputs["research_materials"]=material
        st.subheader("3 · 选择是否使用 AI")
        route=st.selectbox("研究引擎",list(options),format_func=options.get,key="s092_route")
        direct=route in providers.PROVIDERS
        model=key=None;budget=8192
        blockers=[]
        if not ready:blockers.append("请完成资料输入或修正上方资料错误。")
        if route=="offline":
            st.info("可免费准备和核查资料，并查看历史报告；此方式不生成新的 AI 研究结论。")
        elif direct:
            p=providers.PROVIDERS[route]
            st.caption("需要在所选服务商开通 API 并具备可用额度；普通聊天会员不一定包含 API 额度。")
            key=st.text_input("服务商 API 密钥（API Key）",type="password",key="s092_key_"+route,help="从服务商控制台获取；本程序不会写入项目文件。也可使用系统环境变量 "+p["env"])
            with st.expander("高级设置：AI 模型与输出长度"):
                model=st.selectbox("AI 模型",p["models"],key="s092_model_"+route)
                budget=st.selectbox("报告最大输出长度",providers.LIMITS,index=1,key="s092_budget_"+route,format_func=lambda x:f"{x:,} Token（输出上限，非字数或费用）")
                st.caption("目标："+p["url"])
            st.caption("按服务商实际用量计费；较长输出可能多耗额度，超过上限可能使报告不完整。不自动重试。")
            try:
                providers.config(route,model,key,budget)
            except ValueError as e:
                ready=False
                blockers.append(str(e))
            if st.button("检查本地配置（不联网、不调用模型）",key="s092_check"):
                try:
                    providers.config(route,model,key,budget)
                    st.success("本地格式检查通过；尚未验证账户权限、余额或网络。")
                except ValueError as e:st.error(str(e))
        else:
            st.caption("仅适用于已配置兼容 Dify 工作流的高级用户。其他用户可使用本地工具或直接选择模型服务商。")
            try:
                get_key()
                dify_ready=True
            except ValueError:
                dify_ready=False
                ready=False
                blockers.append("未配置独立 Dify 研究工作流；请查看 README 的私人配置说明，或选择其他引擎。")
            if st.button("联网检查 Dify 接口（不调用模型）",key="s083_check",disabled=not dify_ready):
                try:st.success(f"连接正常：{check_connection()} 个字段匹配。")
                except Exception as e:st.error(str(e))
        if route!="offline":
            missing=[LABELS.get(k,k) for k in REQUIRED if not inputs.get(k,"").strip()]
            if missing:
                ready=False
                blockers.append("补充必填字段："+ "、".join(sorted(missing)))
            if mode in ("quantitative_analysis","qualitative_analysis") and not material.strip():
                ready=False
                blockers.append("资料分析需要原文或统计摘要；设计模式可以不提供实证资料。")
            # Consent is specific to exact submitted content, route and output budget.
            fingerprint=hashlib.sha256(json.dumps([route,model,budget,inputs],ensure_ascii=False,sort_keys=True).encode("utf-8")).hexdigest()
            if st.session_state.get("s110_last_consent")!=fingerprint:
                st.session_state.pop("s110_consent",None)
                st.session_state["s110_last_consent"]=fingerprint
            if st.session_state.pop("s110_reset_consent",False):
                st.session_state.pop("s110_consent",None)
            st.markdown("**提交前检查**")
            st.caption("将提交研究背景及所选资料给所选服务商；本地历史可能保存提交原文。不要提交未获授权或未脱敏的个人及商业敏感资料。")
            if blockers:
                st.warning("暂时无法开始，请完成：\n"+ "\n".join("- "+b for b in blockers))
            else:
                st.success("必填项及本地格式检查已完成。服务商余额、权限和网络尚未验证。")
            consent=st.checkbox("确认资料已脱敏、允许发送至 "+options[route]+"；了解可能产生费用。",key="s110_consent",disabled=not ready)
            if ready and not consent:st.info("勾选上方授权后，才可开始 AI 研究。")
            submitted=st.button("开始研究分析",type="primary",disabled=not (ready and consent),key="s110_submit")
            if submitted:
                st.session_state["s110_reset_consent"]=True
                st.session_state.pop("s083_current",None)
                if not consent: st.error("请先确认数据使用权限。")
                else:
                    try:
                        validate_inputs(inputs)
                        progress=st.empty()
                        if direct:
                            providers.config(route,model,key,budget)
                            progress.info("正在直连模型；请勿重复点击或关闭页面。")
                            rid=providers.run(route,model,key,inputs,budget)
                        else:
                            check_connection()
                            tid=task_store.create(inputs)
                            started=time.monotonic()
                            labels={"workflow_started":"云端已接收","node_started":"正在运行节点","node_finished":"节点完成","workflow_finished":"云端已完成，正在校验及保存"}
                            progress.info("任务已建立；正在提交，请勿重复点击。")
                            def notify(e):
                                progress.info(labels.get(e["event"],"正在运行")+" ｜ 已耗时 "+str(round(time.monotonic()-started))+" 秒（随事件更新）")
                            rid=task_store.run(tid,notify)
                        item=load_run(rid)
                        st.session_state["s083_current"]=(item["result"],item["validation"],item["inputs"])
                        progress.success("本次结果及校验已保存："+rid[:12])
                    except Exception as e:
                        if direct:
                            msg=str(e) if isinstance(e,(ValueError,providers.ProviderError)) else "本地保存或连接异常"
                            if key:msg=msg.replace(key,"[已隐藏]")
                            st.error(msg+"。请检查任务恢复和官方账单，勿重复提交。")
                        else: st.error("运行或保存未确认："+str(e)+"。如任务已提交，请在任务恢复中查询，不要重复提交。")
        if "s083_current" in st.session_state:
            st.caption("以下为上一次成功生成的报告，不会随当前输入自动更新。")
            cur=st.session_state["s083_current"]; render_result(cur[0],cur[1],"s083_current",cur[2] if len(cur)>2 else None)
    with hist:
        try:
            rows=history()
            search=st.text_input("搜索研究主题",key="s084_search").strip().casefold()
            selected_mode=st.selectbox("筛选研究模式",["全部"]+list(MODES),format_func=lambda x:MODES.get(x,x),key="s084_filter")
            rows=[x for x in rows if (not search or search in x["topic"].casefold()) and (selected_mode=="全部" or x["mode"]==selected_mode)]
            if not rows: st.info("暂无专业研究记录。")
            else:
                opts={x["id"]:x for x in rows}
                rid=st.selectbox("选择历史记录",list(opts),format_func=lambda k:f"{opts[k]['created'][:19]} UTC | {MODES.get(opts[k]['mode'],opts[k]['mode'])} | {opts[k]['topic']} | {opts[k]['status']}",key="s083_history")
                item=load_run(rid)
                with st.expander("原始研究输入"): st.json(item["inputs"])
                render_result(item["result"],item["validation"],"s083_history",item["inputs"])
        except Exception as e: st.error("历史读取失败："+str(e))

    with recover_tab:
        st.caption("仅用于之前已经提交、因超时或关闭页面而未收到结果的任务。不要为找回报告重复付费提交；直连模型与 Dify 的恢复能力不同。")
        try:
            pending=task_store.tasks()
            if not pending: st.info("暂无 Dify 任务；已保存结果仍在历史记录中。")
            else:
                opts={x["id"]:x for x in pending}
                tid=st.selectbox("选择任务",list(opts),format_func=lambda k:opts[k]["created"][:19]+" UTC | "+k[:12]+" | "+opts[k]["status"],key="s084_task")
                t=task_store.get(tid)
                st.write(t["inputs"]["research_topic"],MODES.get(t["inputs"]["research_mode"]))
                st.caption("状态："+t["status"]+" ｜ 最近事件："+t["event"]+" ｜ "+(t.get("detail") or ""))
                if t["result_id"]:
                    item=load_run(t["result_id"]); render_result(item["result"],item["validation"],"s084_recovered",item["inputs"])
                elif t["status"] in task_store.OPEN and st.button("查询Dify并恢复（不调用模型）",key="s084_recover"):
                    state,local=task_store.recover(tid)
                    if local: st.success("结果已恢复并保存"); st.rerun()
                    else: st.warning("查询结果："+state+"，未再次提交模型任务。")
        except Exception as e: st.error("查询未完成："+str(e)+"。请核对Dify日志，不要盲目重试。")

        st.divider()
        st.subheader("直连模型任务")
        st.caption("直连 Chat API 无 Dify 工作流恢复接口；未确认任务不能自动恢复或重复请求。")
        try:
            direct_jobs=providers.tasks()
            if not direct_jobs: st.info("暂无直连任务。")
            else:
                opt={x["id"]:x for x in direct_jobs}
                tid2=st.selectbox("选择直连任务",list(opt),format_func=lambda x:opt[x]["created"][:19]+" UTC | "+opt[x]["model"]+" | "+opt[x]["status"],key="s092_task")
                job=opt[tid2]
                st.caption(job["detail"] or job["status"])
                if job["result_id"]:
                    item=load_run(job["result_id"])
                    render_result(item["result"],item["validation"],"s092_recovered",item["inputs"])
                elif job["status"] in ("running","uncertain"):
                    confirmed=st.checkbox("已停止等待并核对服务商账单；确认关闭本地任务（不代表云端取消或退款）",key="s092_close_"+tid2)
                    if st.button("关闭未确认直连任务",disabled=not confirmed,key="s092_close_do"):
                        providers.close_unconfirmed(tid2,confirmed);st.rerun()
        except Exception:st.error("直连任务读取或关闭失败；请保留历史数据库，不要重复请求。")

    with execution_tab:
        from modules.design_delivery_ui import execution
        execution()
