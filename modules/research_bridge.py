import json
import hashlib
import streamlit as st

from modules.dify_client import validate_inputs

STATE_KEY = "v07_source_snapshot"

TEXT_ALIASES = {
    "text", "review", "content", "comment",
    "review_text", "comment_text",
    "评论", "评论内容", "评论原文",
    "消费者原文", "用户反馈", "反馈内容"
}

def build_snapshot(data, result, text_field,
                   id_field=None, file_hash=None):
    if data.get("data_type") != "tabular":
        raise ValueError("当前自动联动仅支持表格型评论资料。")

    if result.get("cleaning_status") == "needs_review":
        raise ValueError("请先解决数据清洗错误。")

    original = data["rows"]
    cleaned = result["cleaned_data"]["rows"]
    positions = result.get("source_row_numbers")

    if not isinstance(positions, list):
        raise ValueError("缺少原始记录位置映射。")

    if len(positions) != len(cleaned):
        raise ValueError("原始记录位置与清洗结果不一致。")

    if len(set(positions)) != len(positions):
        raise ValueError("原始记录位置重复。")

    if text_field not in data["columns"]:
        raise ValueError("评论字段不存在。")

    if id_field == text_field:
        raise ValueError("ID字段与评论字段不能相同。")

    evidence = []
    excluded = []

    for position in positions:
        if type(position) is not int or not (
            1 <= position <= len(original)
        ):
            raise ValueError("无效的原始记录位置。")

        row = original[position - 1]
        raw_text = row.get(text_field)

        if not isinstance(raw_text, str) or not raw_text.strip():
            excluded.append(position)
            continue

        evidence.append({
            "comment_id": f"R{len(evidence) + 1:03d}",
            "source_record_number": position,
            "source_id": (
                str(row[id_field])
                if id_field and row.get(id_field) is not None
                else None
            ),
            "text": raw_text
        })

    if not evidence:
        raise ValueError("没有有效的评论原文。")

    # JSON preserves multiline text and record boundaries.
    review_text = json.dumps(
        [
            {
                "comment_id": x["comment_id"],
                "text": x["text"]
            }
            for x in evidence
        ],
        ensure_ascii=False,
        separators=(",", ":")
    )

    after = result.get("after_audit", {})

    summary = (
        f"本地Python实际审计：原始记录{len(original)}条；"
        f"清洗后记录{len(cleaned)}条；"
        f"送入AI的有效文本记录{len(evidence)}条；"
        f"排除空白或非文本记录{len(excluded)}条；"
        f"删除完全重复记录"
        f"{result.get('removed_duplicate_count', 0)}条；"
        f"清洗后审计状态"
        f"{after.get('audit_status', '未知')}。"
        "评论ID为系统生成的证据编号，"
        "不代表独立消费者。"
        "模型应以本次实际收到的有效文本记录数"
        "作为评论统计分母。"
        "资料性质及市场代表性需要另行确认。"
    )

    catalog = json.dumps(
        [
            {
                "evidence_id": x["comment_id"],
                "source_record": x["source_record_number"]
            }
            for x in evidence
        ],
        ensure_ascii=False,
        separators=(",", ":")
    )

    return {
        "source_file": data.get("file_name", ""),
        "sheet_name": data.get("sheet_name"),
        "file_sha256": file_hash,
        "text_field": text_field,
        "id_field": id_field,
        "original_count": len(original),
        "cleaned_count": len(cleaned),
        "excluded_records": excluded,
        "records": evidence,
        "consumer_reviews": review_text,
        "data_quality_summary": summary,
        "evidence_catalog": catalog
    }


def render_transfer(data, result, settings,
                    id_field, file_hash):

    st.subheader("选择评论原文，用于进一步分析")

    if result.get("cleaning_status") == "needs_review":
        st.warning("数据存在清洗错误，暂不允许自动传输。")
        return

    columns = data["columns"]

    if not columns:
        st.info("没有可映射的字段。")
        return

    candidates = [
        c for c in columns
        if str(c).strip().casefold() in TEXT_ALIASES
    ]

    protected = [
        c for c in settings.get("preserve_text_fields", [])
        if c in columns
    ]

    default = None

    if len(protected) == 1:
        default = protected[0]
    elif len(candidates) == 1:
        default = candidates[0]

    options = [None] + columns

    text_field = st.selectbox(
        "评论原文所在列",
        options,
        index=options.index(default),
        format_func=lambda x: (
            "请选择评论原文" if x is None else x
        ),
        key="v07_text_" + file_hash
    )

    mapped_id = st.selectbox(
        "原始记录编号字段（可选）",
        options,
        index=options.index(
            id_field if id_field in options else None
        ),
        format_func=lambda x: (
            "不指定，系统自动生成编号"
            if x is None else x
        ),
        key="v07_id_" + file_hash
    )

    if text_field is None:
        st.info("请选择实际包含消费者原文的字段。")
        return

    try:
        snapshot = build_snapshot(
            data, result, text_field,
            mapped_id, file_hash
        )
    except ValueError as exc:
        st.warning(str(exc))
        return

    cols = st.columns(3)

    cols[0].metric(
        "原始记录", snapshot["original_count"]
    )
    cols[1].metric(
        "有效文本", len(snapshot["records"])
    )
    cols[2].metric(
        "排除无效文本",
        len(snapshot["excluded_records"])
    )

    st.caption(
        "传入AI的是清洗后保留记录所对应的"
        "清洗前原文，而不是标准化后的文本。"
    )

    with st.expander("预览待传输的原始证据"):
        st.dataframe(
            snapshot["records"][:20],
            hide_index=True,
            width="stretch"
        )

    st.download_button("下载清洗后证据来源索引",json.dumps(snapshot["records"],ensure_ascii=False,indent=2),file_name="cleaned_evidence_index.json",mime="application/json",key="s110_clean_index_"+file_hash)

    confirmed = st.checkbox(
        "确认字段映射、数据审计及排除记录。",
        key="v07_confirm_" + file_hash
    )

    st.caption(
        "传输时会清除上一轮表单中的研究背景、"
        "竞品和摘要资料，以防不同项目的数据混用。"
        "本操作仅在本地填充表单，不调用云端AI。"
    )

    if st.button("将原文填入研究工作室（不调用 AI）",key="s110_clean_"+file_hash,disabled=not confirmed):
        try:
            from modules.material_intake import line,ensure_budget
            material=ensure_budget("\n".join(r["comment_id"]+"："+line(r["text"]) for r in snapshot["records"]))
            st.session_state["s092_bridge_pending"]=dict(research_mode="qualitative_analysis",research_topic="",brand_name="",market_scope="",research_objective="",product_context=snapshot["data_quality_summary"],target_population="",research_materials=material)
            st.session_state.pop("s083_current",None)
            st.success("原文已准备，请打开专业研究工作室；不会调用 AI。")
        except ValueError as exc:st.warning(str(exc))
    from modules.workbench_ui import legacy_configured
    if not legacy_configured():return
    if st.button(
        "一键传入 AI 研究分析中心",
        key="v07_transfer_" + file_hash,
        disabled=not confirmed
    ):
        try:
            from modules.dify_client import get_fields

            values = {
                "consumer_reviews":
                    snapshot["consumer_reviews"],
                "data_quality_summary":
                    snapshot["data_quality_summary"],
                "evidence_catalog":
                    snapshot["evidence_catalog"]
            }

            fields = get_fields()

            errors = []

            for field in fields:
                name = field["variable"]
                value = values.get(name, "")
                limit = field.get("max_length")

                if limit and len(value) > limit:
                    errors.append(
                        f"{name}：{len(value)}/{limit}字符"
                    )

            if errors:
                raise ValueError(
                    "资料超出Dify单次输入限制，"
                    "未截断、未传输。"
                    + "；".join(errors)
                )

            for field in fields:
                name = field["variable"]
                st.session_state["v05_" + name] = (
                    values.get(name, "")
                )

            st.session_state["v05_project"] = "新建研究项目"
            st.session_state.pop("v05_last_result", None)
            st.session_state[STATE_KEY] = snapshot

            st.success(
                "已传输至下方AI研究分析中心。"
                "请补充品牌、研究主题和市场等背景。"
            )

        except Exception as exc:
            st.error(str(exc))
