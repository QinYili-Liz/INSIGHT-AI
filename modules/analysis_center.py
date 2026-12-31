from modules.evidence_validator import apply_source_audit

from modules.research_dashboard import (
    render_dashboard, status_label, local_time
)
import json
import streamlit as st

from modules.dify_client import (
    get_fields, validate_inputs, run_workflow
)
from modules.result_validator import validate_result
from modules.project_store import (
    init_db, create_project, start_run,
    update_remote_id, finish_run, fail_run,
    list_projects, list_runs
)

DEMO = {
    "research_topic":
        "新加坡无线降噪耳机消费者需求与市场机会研究",
    "brand_name": "NovaSound（虚构测试品牌）",
    "market_scope": "新加坡",
    "research_objective":
        "识别消费者需求、痛点、候选用户群体及竞品差异，提出可验证策略。",
    "research_period":
        "模拟研究，不对应真实调查时间。",
    "consumer_reviews": """R001：每天坐地铁通勤，降噪效果很好，但是戴超过一小时耳朵会疼。
R002：音质不错，但是价格偏高，希望有更便宜的版本。
R003：经常参加线上会议，麦克风收音效果不够清晰。
R004：续航时间很长，出差使用非常方便。
R005：喜欢轻便的设计，但是耳机连接偶尔不稳定。
R006：主要用于学习，希望能够隔绝周围的噪音。
R007：耳机佩戴舒适，但是希望能够同时连接电脑和手机。
R008：价格能够接受，主要看重降噪和音质。""",
    "competitor_materials": """C001：竞品A，199 SGD，主打降噪和音质。
C002：竞品B，99 SGD，主打性价比。
C003：竞品C，149 SGD，主打长续航及商务会议。""",
    "quantitative_summary":
        "8条模拟评论，3条模拟竞品记录，无正式问卷数据。",
    "qualitative_summary":
        "探索性模拟分析，不构成独立访谈或稳定分群验证。",
    "data_quality_summary":
        "8条人工构造评论，ID唯一，正文非空，无完全重复记录，不具总体代表性。",
    "evidence_catalog":
        "R001—R008：模拟原始评论。C001—C003：模拟竞品记录。不得虚构其他来源。"
}


def render_validation(validation):
    render_dashboard(validation, prefix="current")

def render_analysis_center():
    st.divider()
    st.header("AI 研究分析中心")
    st.caption("仅供已有兼容 Dify 工作流的用户；其他用户请使用专业研究工作室。提交时使用自己的云端服务与额度。")

    init_db()

    tab_new, tab_history = st.tabs(
        ["发起研究分析", "历史研究记录"]
    )

    with tab_new:
        try:
            fields = get_fields()
        except Exception:
            st.error("无法读取旧工作流配置。请核对自己的本地 Dify 配置文件；其他研究模块不受影响。")
            return

        if st.button(
            "载入 NovaSound 模拟案例",
            key="v05_load_demo"
        ):
            st.session_state.pop("v07_source_snapshot", None)
            st.session_state.pop("v05_last_result", None)
            for field in fields:
                name = field["variable"]
                st.session_state["v05_" + name] = DEMO.get(
                    name, ""
                )

        source_snapshot = st.session_state.get(
            "v07_source_snapshot"
        )

        if source_snapshot:
            st.success(
                "已绑定上传资料的原始证据快照："
                + str(len(source_snapshot["records"]))
                + "条有效记录"
            )
            st.caption(
                "若手动修改评论输入，"
                "独立证据核验将标记为未执行。"
            )

        projects = list_projects()
        options = ["新建研究项目"] + [
            p["project_id"] for p in projects
        ]
        labels = {
            p["project_id"]: p["project_name"]
            for p in projects
        }

        project_choice = st.selectbox(
            "研究项目",
            options,
            format_func=lambda x: labels.get(x, x),
            key="v05_project"
        )

        with st.form("v05_research_form"):
            inputs = {}

            for field in fields:
                name = field["variable"]
                kind = field["field_type"]
                label = field.get("label", name)
                if field.get("required"):
                    label += " *"

                args = {
                    "label": label,
                    "key": "v05_" + name,
                    "help": field.get("hint") or None
                }

                if kind == "paragraph":
                    inputs[name] = st.text_area(
                        **args, height=150
                    )
                elif kind == "select":
                    inputs[name] = st.selectbox(
                        **args,
                        options=field.get("options") or [""]
                    )
                else:
                    inputs[name] = st.text_input(**args)

            consent = st.checkbox(
                "确认资料允许发送至 Dify 云端，"
                "且不包含未经授权的个人或企业敏感信息。"
            )
            submitted = st.form_submit_button(
                "启动 AI 研究分析",
                type="primary"
            )

        if submitted:
            if not consent:
                st.warning("请先确认数据使用权限。")
            else:
                run_id = None
                try:
                    validate_inputs(inputs)

                    project_id = (
                        create_project(inputs)
                        if project_choice == "新建研究项目"
                        else project_choice
                    )

                    run_id = start_run(project_id, inputs)
                    status = st.empty()
                    saved_remote = [None]

                    def on_event(event):
                        remote_id = event.get("run_id")

                        if (
                            remote_id
                            and remote_id != saved_remote[0]
                        ):
                            update_remote_id(run_id, remote_id)
                            saved_remote[0] = remote_id

                        kind = event.get("event")
                        title = event.get("title") or ""
                        if kind == "workflow_started":
                            status.info("Dify 工作流已启动")
                        elif kind == "node_started":
                            status.info("正在执行：" + title)
                        elif kind == "node_finished":
                            status.info("节点结束：" + title)

                    with st.spinner("正在执行 AI 研究分析"):
                        result = run_workflow(
                            inputs, on_event
                        )
                        validation = validate_result(result)

                        validation = apply_source_audit(
                            validation,
                            st.session_state.get(
                                "v07_source_snapshot"
                            ),
                            inputs
                        )
                        finish_run(
                            run_id, result, validation
                        )

                    status.success("本次运行结果已保存")
                    st.session_state["v05_last_result"] = validation

                except Exception as exc:
                    if run_id:
                        fail_run(run_id, str(exc))

                    st.error(
                        "分析未能正常完成："
                        + str(exc)[:300]
                    )
                    st.caption(
                        "如请求已经发出，请先检查 Dify 运行日志，"
                        "不要立即重复提交。"
                    )

        if "v05_last_result" in st.session_state:
            render_validation(
                st.session_state["v05_last_result"]
            )

    with tab_history:
        records = list_runs()

        if not records:
            st.info("暂无历史分析记录。")
        else:
            st.dataframe(
                [
                    {
                        "研究项目": r["project_name"],
                        "品牌": r["brand"],
                        "创建时间": local_time(r["created_at"]),
                        "质量状态": status_label(r["status"])
                    }
                    for r in records
                ],
                width="stretch",
                hide_index=True
            )

            ids = [r["run_id"] for r in records]
            lookup = {r["run_id"]: r for r in records}

            selected = st.selectbox(
                "选择历史研究",
                ids,
                format_func=lambda x: (
                    lookup[x]["project_name"] + " | "
                    + local_time(lookup[x]["created_at"])
                ),
                key="v05_history"
            )

            item = lookup[selected]

            st.write("状态：", status_label(item["status"]))
            st.write(
                "Dify Run ID：",
                item.get("remote_run_id") or "未获取"
            )

            if item.get("validation_json"):
                v = json.loads(item["validation_json"])
                render_dashboard(
                    v, prefix="history_" + selected
                )

            if item.get("result_json"):
                st.download_button(
                    "导出完整分析结果 JSON",
                    item["result_json"],
                    file_name="analysis_result.json",
                    mime="application/json",
                    key="v05_json_download"
                )
