import json
import streamlit as st

def render_source_audit(validation, prefix):
    st.subheader("独立原始证据核验")

    audit = validation.get("source_audit", {})
    status = audit.get("status", "not_checked")

    if status == "source_checks_pass":
        st.success(
            "已通过原始评论快照及指定统计规则核验。"
            "商业结论仍需专业审核。"
        )

    elif status == "source_checks_failed":
        st.error("原始证据核验未通过。")

        for issue in audit.get("issues", []):
            st.write("- " + issue)

    else:
        st.info(
            audit.get(
                "scope",
                "该历史记录尚未执行独立原始证据核验。"
            )
        )
        return

    cols = st.columns(4)

    for col, (label, key) in zip(
        cols,
        [
            ("原始有效记录", "source_record_count"),
            ("模型回传记录", "returned_record_count"),
            ("原文引用数", "quote_count"),
            ("成功匹配引用", "matched_quotes")
        ]
    ):
        value = audit.get(key)
        col.metric(
            label,
            value if value is not None else "N/A"
        )

    st.caption(audit.get("scope", ""))

    snapshot = validation.get("source_snapshot", {})

    if snapshot:
        with st.expander("查看独立原始证据目录"):
            st.caption(
                "来源文件：" + snapshot.get("source_file", "")
            )

            st.caption(
                "文件SHA256：" + str(snapshot.get("file_sha256"))
            )

            st.dataframe(
                snapshot.get("records", []),
                hide_index=True,
                width="stretch"
            )

            st.caption(
                "原始记录位置指数据读取后的记录序号，"
                "不一定等于Excel物理行号。"
            )

        st.download_button(
            "下载独立证据核验记录",
            json.dumps(
                {
                    "audit": audit,
                    "source_snapshot": snapshot
                },
                ensure_ascii=False,
                indent=2
            ),
            file_name="source_evidence_audit.json",
            mime="application/json",
            key=prefix + "_source_audit_download"
        )
