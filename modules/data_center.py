"""
INSIGHT AI
网页数据导入与质量管理中心 V0.3
"""

import csv
import io
import json
import html

import streamlit as st

from modules.data_loader import load_data
from modules.data_audit import audit_data
from modules.data_cleaner import clean_data


def show_data_table(rows, columns, limit=20):
    """使用HTML展示数据，避免依赖DataFrame。"""

    if not rows:
        st.info("暂无可展示的数据。")
        return

    preview = rows[:limit]

    headers = "".join(
        f"<th>{html.escape(str(column))}</th>"
        for column in columns
    )

    body = ""

    for row in preview:

        cells = "".join(
            f"<td>{html.escape(str(row.get(column, '') if row.get(column) is not None else ''))}</td>"
            for column in columns
        )

        body += f"<tr>{cells}</tr>"

    table = (
        "<div style='overflow-x:auto;'>"
        "<table style='width:100%;"
        "border-collapse:collapse;'>"
        f"<thead><tr>{headers}</tr></thead>"
        f"<tbody>{body}</tbody>"
        "</table></div>"
    )

    st.markdown(
        table,
        unsafe_allow_html=True
    )

    st.caption(
        f"当前预览 {len(preview)} 条，"
        f"共 {len(rows)} 条记录。"
    )


def show_audit_summary(audit):
    """展示数据质量审计结果。"""

    status = audit.get("audit_status")

    if status == "passed":
        st.success("基础数据质量审计通过。")

    elif status == "warning":
        st.warning("数据存在质量警告，需要确认。")

    elif status == "failed":
        st.error("数据审计未通过，请处理问题。")

    else:
        st.info("当前数据需要进一步专项审核。")

    if audit.get("data_type") == "tabular":

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "记录数量",
            audit.get("row_count", 0)
        )

        c2.metric(
            "字段数量",
            audit.get("column_count", 0)
        )

        c3.metric(
            "缺失单元格",
            audit.get("missing_cell_count", 0)
        )

        c4.metric(
            "重复记录",
            audit.get("duplicate_row_count", 0)
        )

    issue_labels = {"missing_required_fields":"缺少必要列","missing_values":"存在空值","mixed_data_types":"同一列混用不同数据类型","duplicate_rows":"完全重复的记录","id_field_not_found":"指定编号列不存在","missing_ids":"记录编号缺失","duplicate_ids":"编号重复","empty_dataset":"没有数据记录","empty_text":"文本为空","schema_validation_required":"需要按实际数据结构检查"}
    levels={"error":"需处理","warning":"需核对","info":"提示"}
    if audit.get("issues"):
        st.dataframe([{"级别":levels.get(i.get("severity"),i.get("severity","")),"问题":issue_labels.get(i.get("type"),i.get("type","")),"涉及列":i.get("column") or i.get("field") or "、".join(i.get("fields",[])),"数量":i.get("count")} for i in audit["issues"]],hide_index=True,width="stretch")
        st.caption("请根据实际业务含义修正；空值与重复编号不一定可以直接删除。")
    with st.expander("查看完整审计报告（技术详情）"):

        st.code(
            json.dumps(
                audit,
                ensure_ascii=False,
                indent=2,
                default=str
            ),
            language="json"
        )


def export_csv(data):
    """将清洗后的表格数据转换为CSV。"""

    buffer = io.StringIO()

    writer = csv.DictWriter(
        buffer,
        fieldnames=data["columns"]
    )

    writer.writeheader()
    writer.writerows(data["rows"])

    return buffer.getvalue().encode("utf-8-sig")


def render_data_center():
    """网页数据管理中心主入口。"""

    st.header("数据导入与质量管理中心")

    st.caption("适合已有原始资料：检查空白、重复、编号和数据格式，查看清洗前后差异，再导出新文件。全程在本机执行，不改动原文件。")
    st.info("操作顺序：选择资料类型 → 上传文件 → 核对字段 → 查看清洗结果 → 下载。")

    research_type = st.selectbox(
        "选择研究数据类型",
        [
            "消费者评论",
            "定量问卷数据",
            "定性访谈资料",
            "企业及产品资料",
            "市场与竞品资料",
            "其他研究数据"
        ],
        key="dc_research_type"
    )

    from modules.workbench_ui import survey_demo
    from pathlib import Path
    with st.expander("没有文件？下载模拟资料练习"):
        st.download_button("下载模拟评论 CSV", (Path(__file__).resolve().parents[1]/"docs"/"synthetic_reviews.csv").read_bytes(), "synthetic_reviews.csv", "text/csv",key="dc_demo_reviews")
        st.download_button("下载模拟问卷 CSV",survey_demo(),"synthetic_survey_demo.csv","text/csv",key="dc_demo_survey")
        st.caption("示例均为虚构数据。下载后将类型切换为对应资料，再上传；不会生成真实市场结论。")
    st.caption("支持 CSV、Excel（XLSX）、JSON 和 TXT；表格首行应为列名，后续每行一条记录。Word/文本 PDF 请到专业研究工作室。")
    uploaded_file = st.file_uploader(
        "上传研究数据文件",
        type=["csv", "xlsx", "json", "txt"],
        key="dc_upload"
    )

    if uploaded_file is None:

        st.info("请先上传研究数据。")
        return

    try:

        data = load_data(
            uploaded_file.name,
            uploaded_file.getvalue()
        )

    except Exception as exc:

        st.error(f"文件读取失败：{exc}")
        return

    st.success(
        f"文件读取成功：{uploaded_file.name}"
    )

    st.caption(
        f"研究类型：{research_type} | "
        f"数据格式：{data['file_format']}"
    )

    data_type = data["data_type"]

    # INSIGHT AI 研究场景智能匹配

    from modules.research_profiles import recommend_settings

    settings = recommend_settings(
        research_type,
        data
    )

    st.subheader("研究场景识别与配置推荐")

    if not settings["compatible_data_type"]:

        st.error(
            "当前文件类型与所选研究场景不匹配，"
            "请重新选择研究类型或上传适合的数据文件。"
        )

        return

    st.success(
        "当前文件类型与所选研究场景匹配。"
    )

    st.caption(
        f"研究方法：{settings['research_method']}"
    )

    for note in settings["notes"]:
        st.info(note)

    if settings["ambiguous_fields"]:

        st.warning(
            "存在多个候选字段，需要人工确认。"
        )

    if settings["missing_required_roles"]:

        st.warning(
            "部分必要字段尚未匹配，请检查数据结构。"
        )

    from modules.usability import ROLE_LABELS
    if settings["matched_fields"]:
        st.dataframe([{"业务含义":ROLE_LABELS.get(role,role),"对应表格列":field} for role,field in settings["matched_fields"].items()],hide_index=True,width="stretch")
    if settings["missing_required_roles"]:
        st.caption("尚未匹配："+ "、".join(ROLE_LABELS.get(r,r) for r in settings["missing_required_roles"]))
    with st.expander(
        "高级详情：字段匹配与推荐配置",
        expanded=False
    ):

        st.code(
            json.dumps(
                settings,
                ensure_ascii=False,
                indent=2,
                default=str
            ),
            language="json"
        )


    if data_type == "tabular":

        columns = data["columns"]

        st.subheader("01 原始数据预览")

        show_data_table(
            data["rows"],
            columns
        )

        st.subheader("02 数据质量审计")

        import hashlib

        config_key = hashlib.sha256(
            uploaded_file.getvalue()
        ).hexdigest() + "_" + settings["profile_id"]

        default_id = settings[
            "recommended_id_field"
        ]

        id_options = [None] + columns

        if default_id not in id_options:
            default_id = None

        id_field = st.selectbox(
            "每条记录的唯一编号列（可选）",
            id_options,
            index=id_options.index(default_id),
            format_func=lambda x: (
                "不指定" if x is None else x
            ),
            key=f"dc_id_field_{config_key}"
        )

        required_fields = st.multiselect(
            "不能留空的关键列（可选）",
            columns,
            default=settings[
                "recommended_required_fields"
            ],
            key=f"dc_required_fields_{config_key}"
        )
        audit = audit_data(
            data,
            required_fields=required_fields,
            id_field=id_field,
            preserve_text_fields=settings["preserve_text_fields"]
        )

        show_audit_summary(audit)

        st.subheader("03 数据清洗配置")

        available_fields = [
            column for column in columns
            if column != id_field
            and column not in settings["preserve_text_fields"]
        ]

        default_numeric = [
            column
            for column in settings["recommended_numeric_fields"]
            if column in available_fields
        ]

        numeric_fields = st.multiselect(
            "需要转成数字的列（如评分、金额）",
            available_fields,
            default=default_numeric,
            key=f"dc_numeric_fields_{config_key}_{id_field}"
        )

        available_date_fields = [
            column
            for column in available_fields
            if column not in numeric_fields
        ]

        default_dates = [
            column
            for column in settings["recommended_date_fields"]
            if column in available_date_fields
        ]

        date_fields = st.multiselect(
            "需要统一日期格式的列",
            available_date_fields,
            default=default_dates,
            key=f"dc_date_fields_{config_key}_{id_field}_{numeric_fields}"
        )

        remove_duplicates = st.checkbox(
            "删除完全重复的记录",
            value=False,
            key=f"dc_remove_duplicates_{config_key}"
        )
        st.caption(
            "默认保留原始记录，不自动填补缺失值，"
            "不自动合并重复ID。"
        )

        st.subheader("04 清洗结果")

        try:

            result = clean_data(
                data,
                numeric_fields=numeric_fields,
                date_fields=date_fields,
                required_fields=required_fields,
                id_field=id_field,
                remove_exact_duplicates=(
                    remove_duplicates
                ),
                preserve_text_fields=(
                    settings["preserve_text_fields"]
                )
            )
        except Exception as exc:

            st.error(f"数据清洗失败：{exc}")
            return

        status = result["cleaning_status"]

        if status == "needs_review":

            st.warning(
                "清洗后的数据仍需人工确认，"
                "暂不能视为合格分析数据。"
            )

        elif status == "warning":

            st.warning("清洗完成，但仍存在质量警告。")

        else:

            st.success("基础数据清洗完成。")

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "清洗后记录",
            result["cleaned_row_count"]
        )

        c2.metric(
            "单元格标准化操作",
            result["modified_cell_count"]
        )

        c3.metric(
            "删除重复记录",
            result["removed_duplicate_count"]
        )

        c4.metric(
            "转换错误",
            result["conversion_error_count"]
        )

        cleaned = result["cleaned_data"]

        show_data_table(
            cleaned["rows"],
            cleaned["columns"]
        )

        st.subheader("05 清洗后质量审计")

        show_audit_summary(
            result["after_audit"]
        )

        with st.expander("查看清洗日志"):

            st.code(
                json.dumps(
                    result["cleaning_log"],
                    ensure_ascii=False,
                    indent=2,
                    default=str
                ),
                language="json"
            )

        if result["conversion_errors"]:

            with st.expander(
                "查看数据转换错误",
                expanded=True
            ):

                st.code(
                    json.dumps(
                        result["conversion_errors"],
                        ensure_ascii=False,
                        indent=2,
                        default=str
                    ),
                    language="json"
                )

        # V07 SOURCE BRIDGE
        if research_type == "消费者评论":
            from modules.research_bridge import render_transfer

            render_transfer(
                data,
                result,
                settings,
                id_field,
                config_key
            )

        st.subheader("下载清洗结果")

        if status == "needs_review":
            st.warning(
                "下载文件仅供人工检查，"
                "尚未达到正式分析要求。"
            )

        st.download_button(
            "下载清洗后表格（CSV，可用 Excel 打开）",
            data=export_csv(cleaned),
            file_name="cleaned_data.csv",
            mime="text/csv",
            key="dc_download_csv"
        )

        st.download_button(
            "下载完整处理记录（JSON，供复核）",
            data=json.dumps(
                result,
                ensure_ascii=False,
                indent=2,
                default=str
            ).encode("utf-8"),
            file_name="data_processing_report.json",
            mime="application/json",
            key="dc_download_json"
        )

    elif data_type == "text":

        st.subheader("原始文本预览")

        st.text_area(
            "研究资料原文",
            value=data["content"],
            height=350,
            disabled=True,
            key="dc_text_preview"
        )

        st.metric(
            "文本字符数量",
            data["character_count"]
        )

        audit = audit_data(data)

        show_audit_summary(audit)

        st.info(
            "原始文本保持不变。"
            "如需从原文分析观点与痛点，请在专业研究工作室选择定性资料分析，上传或粘贴原文。"
        )

    else:

        st.subheader("结构化数据预览")

        st.code(
            json.dumps(
                data["content"],
                ensure_ascii=False,
                indent=2,
                default=str
            ),
            language="json"
        )

        show_audit_summary(
            audit_data(data)
        )
