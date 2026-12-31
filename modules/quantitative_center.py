import json
import hashlib
from datetime import datetime, timezone

import streamlit as st
import plotly.graph_objects as go

from modules.data_loader import load_data
from modules.data_audit import audit_data
from modules.data_cleaner import clean_data
from modules.dify_client import get_fields

from modules.quantitative_engine import (
    frequency, describe, crosstab,
    positive_rate, satisfaction,
    importance_performance
)

from modules.quantitative_store import (
    save_report, list_reports
)

BLUE = "#3979B5"

def pct(value):
    return (
        f"{value:.1%}"
        if value is not None else "N/A"
    )

def fmt(value):
    return (
        f"{value:.2f}"
        if value is not None else "N/A"
    )

def plot_bar(labels, values, title, key):
    fig = go.Figure(go.Bar(
        x=labels,
        y=values,
        marker_color=BLUE,
        text=values,
        textposition="auto"
    ))

    fig.update_layout(
        title=title,
        template="plotly_white",
        height=320,
        margin=dict(l=30, r=30, t=55, b=45)
    )

    st.plotly_chart(
        fig, width="stretch", key=key
    )

def make_summary(report):
    lines = [
        "【Python 实际计算的定量研究结果】",
        "研究主题：" + report["topic"],
        "数据性质：" + report["data_nature"],
        "来源文件：" + report["source_file"],
        "SHA256：" + report["file_sha256"],
        "原始记录：" + str(report["original_n"]),
        "分析记录：" + str(report["analysis_n"]),
        "统计单位：答卷记录，不自动等同独立消费者。",
        "缺失值按各分析实际有效分母排除。",
        "以下为描述性统计，不自动推断市场总体、"
        "统计显著性或因果关系。",
        json.dumps(
            report["results"],
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":")
        )
    ]

    return "\n".join(lines)

def render_report(report, prefix):
    result = report.get("results", {})

    st.subheader(report.get("topic", "定量研究报告"))

    st.caption(
        "数据性质：" + report.get("data_nature", "未确认")
        + " | 文件：" + report.get("source_file", "")
    )

    cols = st.columns(4)

    cols[0].metric("原始记录", report["original_n"])
    cols[1].metric("分析记录", report["analysis_n"])
    cols[2].metric("分析字段", len(report["variables"]))
    cols[3].metric(
        "删除完全重复记录",
        report.get("removed_duplicates", 0)
    )

    st.caption(
        "不同指标使用各自有效分母。"
        "没有有效记录时显示N/A，不以0代替缺失。"
    )

    tabs = st.tabs([
        "描述性统计",
        "交叉分析",
        "满意度与意愿",
        "机会矩阵",
        "报告及研究限制"
    ])

    with tabs[0]:
        for i, item in enumerate(
            result.get("frequencies", [])
        ):
            with st.container(border=True):
                st.markdown("**" + item["field"] + "**")

                st.caption(
                    f"有效记录：{item['valid_n']}；"
                    f"缺失记录：{item['missing_n']}"
                )

                records = item["distribution"]

                if records:
                    st.dataframe([
                        {
                            "选项": x["option"],
                            "频数": x["count"],
                            "有效比例": pct(x["ratio"])
                        }
                        for x in records
                    ], hide_index=True, width="stretch")

                    if len(records) <= 30:
                        plot_bar(
                            [x["option"] for x in records],
                            [x["count"] for x in records],
                            item["field"] + " · 频数分布",
                            prefix + "_freq_" + str(i)
                        )
                    else:
                        st.info(
                            "选项超过30个，保留完整统计表，"
                            "不绘制过度拥挤的图表。"
                        )

        numerical = result.get("numerical", [])

        if numerical:
            st.subheader("数值及量表统计")

            st.dataframe([
                {
                    "字段": x["field"],
                    "有效数": x["valid_n"],
                    "缺失数": x["missing_n"],
                    "非法值": x["invalid_n"],
                    "越界值": x["out_of_range_n"],
                    "均值": fmt(x["mean"]),
                    "中位数": fmt(x["median"]),
                    "样本标准差": fmt(x["sample_sd"]),
                    "最小值": fmt(x["min"]),
                    "最大值": fmt(x["max"])
                }
                for x in numerical
            ], hide_index=True, width="stretch")

            st.caption(
                "顺序量表的均值和标准差采用近似等距编码假设；"
                "应同时查看频数、中位数与有效样本量。"
            )

    with tabs[1]:
        cross = result.get("cross")

        if not cross:
            st.info("本次没有配置交叉分析。")
        else:
            st.markdown(
                "**" + cross["row_field"]
                + " × " + cross["column_field"] + "**"
            )

            st.caption(
                f"双方均非空的有效记录："
                f"{cross['valid_pair_n']}；"
                f"排除记录：{cross['excluded_n']}"
            )

            if cross["cells"]:
                mode = st.radio(
                    "统计口径",
                    ["频数", "行百分比", "列百分比", "总百分比"],
                    horizontal=True,
                    key=prefix + "_cross_mode"
                )

                fields = {
                    "频数": "count",
                    "行百分比": "row_ratio",
                    "列百分比": "column_ratio",
                    "总百分比": "total_ratio"
                }

                field = fields[mode]
                cell_map = {
                    (x["row"], x["column"]): x
                    for x in cross["cells"]
                }

                rs = list(cross["row_totals"])
                cs = list(cross["column_totals"])

                z = [
                    [
                        cell_map[(r, c)][field]
                        for c in cs
                    ]
                    for r in rs
                ]

                table = []

                for r in rs:
                    item = {"分组": r}
                    for c in cs:
                        v = cell_map[(r, c)][field]
                        item["选项：" + c] = (
                            v if mode == "频数" else pct(v)
                        )
                    table.append(item)

                st.dataframe(
                    table, hide_index=True, width="stretch"
                )

                if len(rs) * len(cs) <= 400:
                    texts = [
                        [
                            str(v) if mode == "频数" else pct(v)
                            for v in row
                        ]
                        for row in z
                    ]

                    fig = go.Figure(go.Heatmap(
                        x=cs, y=rs, z=z,
                        text=texts,
                        texttemplate="%{text}",
                        colorscale="Blues",
                        zmin=0
                    ))

                    fig.update_layout(
                        height=max(320, len(rs) * 40),
                        title=mode + " · 交叉分析"
                    )

                    st.plotly_chart(
                        fig,
                        width="stretch",
                        key=prefix + "_heatmap"
                    )

            st.caption(
                "行百分比以所在行的有效记录为分母；"
                "列百分比以所在列为分母。"
                "交叉差异不等于统计显著性或因果关系。"
            )

    with tabs[2]:
        sat = result.get("satisfaction")
        intent = result.get("intent")

        if sat:
            st.subheader("满意度分析")
            st.write(sat["field"])

            a, b, c = st.columns(3)

            a.metric("满意度均值", fmt(sat["mean"]))
            b.metric("高满意度比例", pct(sat["high_ratio"]))
            c.metric("有效记录", sat["valid_n"])

            st.caption(
                f"量表：{sat['scale_min']}至{sat['scale_max']}；"
                f"高满意度阈值：{sat['high_threshold']}及以上。"
            )

            st.write(
                "缺失记录：", sat["missing_n"],
                "非法值：", sat["invalid_n"],
                "超出量表范围：", sat["out_of_range_n"]
            )

        if intent:
            st.subheader("购买意愿分析")
            st.write(intent["field"])

            a, b, c = st.columns(3)

            a.metric("正向意愿率", pct(intent["rate"]))
            b.metric("正向记录", intent["positive_n"])
            c.metric("有效记录", intent["valid_n"])

            st.caption(
                "正向选项："
                + "、".join(intent["positive_options"])
            )

            st.caption(
                "购买意愿为自我报告态度，"
                "不等于实际购买或复购转化。"
            )

        if not sat and not intent:
            st.info("本次未配置满意度或购买意愿指标。")

    with tabs[3]:
        ipa = result.get("ipa")

        if not ipa:
            st.info("本次未配置重要性与满意度矩阵。")
        else:
            attributes = ipa["attributes"]

            st.dataframe([
                {
                    "研究属性": x["attribute"],
                    "有效配对": x["valid_pair_n"],
                    "重要性均值": fmt(x["importance_mean"]),
                    "满意度均值": fmt(x["performance_mean"]),
                    "差值": fmt(x["gap"])
                }
                for x in attributes
            ], hide_index=True, width="stretch")

            valid = [
                x for x in attributes
                if x["valid_pair_n"] > 0
            ]

            if valid:
                fig = go.Figure(go.Scatter(
                    x=[x["performance_mean"] for x in valid],
                    y=[x["importance_mean"] for x in valid],
                    text=[x["attribute"] for x in valid],
                    mode="markers+text",
                    textposition="top center",
                    marker=dict(size=14, color=BLUE)
                ))

                fig.add_hline(
                    y=ipa["cutoff"], line_dash="dash"
                )
                fig.add_vline(
                    x=ipa["cutoff"], line_dash="dash"
                )

                fig.update_layout(
                    title="重要性 × 满意度",
                    xaxis_title="满意度",
                    yaxis_title="重要性",
                    height=430,
                    xaxis_range=[
                        ipa["scale_min"], ipa["scale_max"]
                    ],
                    yaxis_range=[
                        ipa["scale_min"], ipa["scale_max"]
                    ]
                )

                st.plotly_chart(
                    fig, width="stretch",
                    key=prefix + "_ipa"
                )

                st.caption(
                    "虚线采用量表中点作为探索性分界。"
                    "高重要性、低满意度属性可优先研究，"
                    "但并不自动代表最高商业投资回报。"
                )

    with tabs[4]:
        st.markdown("**研究方法与限制**")

        for line in [
            "统计单位为答卷记录。",
            "不同指标采用各自有效样本分母。",
            "分类变量按实际选项统计，不默认拆分多选题。",
            "数值和量表计算排除无法转换的非法值。",
            "重要性与满意度采用同一记录的有效配对。",
            "未进行抽样权重、显著性检验或因果识别。",
            "抽样代表性、问卷效度及语义编码仍需审核。"
        ]:
            st.write("- " + line)

        summary = make_summary(report)

        with st.expander("查看完整统计摘要"):
            st.code(summary, language="text")

        st.download_button(
            "下载定量研究报告 JSON",
            json.dumps(
                report,
                ensure_ascii=False,
                indent=2,
                allow_nan=False
            ),
            file_name="quantitative_report.json",
            mime="application/json",
            key=prefix + "_download_json"
        )

        st.download_button(
            "下载统计摘要（TXT，可用于报告写作）",
            summary,
            file_name="quantitative_summary.txt",
            mime="text/plain",
            key=prefix + "_download_summary"
        )

def transfer_summary(report, prefix):
    st.markdown("**与专业研究工作室联动**")
    st.caption("将已有统计摘要填入研究工作室，替换该工作室当前研究草稿；不会自动调用 AI。")
    if st.button("将统计摘要填入研究工作室",key=prefix+"_transfer"):
        try:
            from modules.research_studio_core import LIMITS
            values=dict(research_mode="quantitative_analysis",research_topic=report["topic"],
                        brand_name=report.get("brand",""),market_scope=report.get("market",""),
                        research_objective=report.get("objective",""),product_context="",target_population="",
                        research_materials=make_summary(report))
            if any(not isinstance(v,str) or len(v)>LIMITS[k] for k,v in values.items()):
                raise ValueError("统计摘要或字段超过限制，未截断。")
            st.session_state["s092_bridge_pending"]=values
            st.session_state.pop("s083_current",None)
            st.success("已准备摘要，请打开左侧专业研究工作室并补充背景。")
        except ValueError as e:st.warning(str(e))
    from modules.workbench_ui import legacy_configured
    if legacy_configured():
        with st.expander("可选旧 Dify 工作流"):transfer_legacy_summary(report,prefix)

def transfer_legacy_summary(report, prefix):
    st.markdown("**与AI商业研究引擎联动**")

    st.caption(
        "仅填充Python统计摘要，不调用Dify。"
        "将清除上一项目的评论、竞品、证据快照"
        "及其他研究资料，避免数据混用。"
    )

    if st.button(
        "传入 AI 研究分析中心",
        key=prefix + "_legacy_transfer"
    ):
        try:
            fields = get_fields()
            summary = make_summary(report)

            values = {
                "research_topic": report["topic"],
                "brand_name": report.get("brand", ""),
                "market_scope": report.get("market", ""),
                "research_objective": report.get("objective", ""),
                "quantitative_summary": summary
            }

            supported = {
                f["variable"] for f in fields
            }

            if "quantitative_summary" not in supported:
                raise ValueError(
                    "Dify缺少定量研究摘要字段。"
                )

            for field in fields:
                value = values.get(field["variable"], "")
                limit = field.get("max_length")

                if limit and len(value) > limit:
                    raise ValueError(
                        field["variable"]
                        + " 超出接口长度限制，未传输。"
                    )

            for field in fields:
                name = field["variable"]
                st.session_state["v05_" + name] = (
                    values.get(name, "")
                )

            st.session_state["v05_project"] = "新建研究项目"
            st.session_state.pop("v07_source_snapshot", None)
            st.session_state.pop("v05_last_result", None)

            st.success(
                "统计摘要已传入下方AI研究分析中心。"
            )

            st.info(
                "当前Dify主工作流仍以消费者评论研究为主。"
                "定量独立AI报告及混合研究联动"
                "将在专项工作流完成后正式验收。"
            )

        except Exception as exc:
            st.error(str(exc))

DEMO = [
    {"ID":"Q01","职业":"学生","使用场景":"学习",
     "满意度":4,"购买意愿":"愿意",
     "降噪重要性":5,"降噪满意度":4},
    {"ID":"Q02","职业":"学生","使用场景":"学习",
     "满意度":3,"购买意愿":"不确定",
     "降噪重要性":5,"降噪满意度":3},
    {"ID":"Q03","职业":"职员","使用场景":"通勤",
     "满意度":5,"购买意愿":"非常愿意",
     "降噪重要性":5,"降噪满意度":5},
    {"ID":"Q04","职业":"职员","使用场景":"通勤",
     "满意度":2,"购买意愿":"不愿意",
     "降噪重要性":4,"降噪满意度":2},
    {"ID":"Q05","职业":"职员","使用场景":"会议",
     "满意度":4,"购买意愿":"愿意",
     "降噪重要性":3,"降噪满意度":4},
    {"ID":"Q06","职业":"学生","使用场景":"通勤",
     "满意度":None,"购买意愿":None,
     "降噪重要性":4,"降噪满意度":None}
]

def render_quantitative_center():
    st.divider()
    st.header("定量研究中心")
    st.caption("适合已经回收的问卷数据。无需 AI 密钥即可计算选项占比、群体差异、满意度、购买意愿等指标。")
    st.info("首次使用可选择内置模拟问卷：核对评分范围 → 确认分析任务 → 生成报告。真实问卷请按实际题目和编码配置。")

    new_tab, history_tab = st.tabs([
        "问卷数据分析", "历史定量研究"
    ])

    with new_tab:
        mode = st.radio(
            "数据来源",
            ["上传问卷数据", "内置模拟问卷"],
            horizontal=True,
            key="q081_source"
        )

        data = None

        if mode == "内置模拟问卷":
            raw = json.dumps(
                DEMO, ensure_ascii=False
            ).encode("utf-8")

            data = load_data(
                "simulated_survey.json", raw
            )

            nature = "人工构造模拟问卷"

            st.info(
                "内置6条模拟答卷，用于验证统计程序，"
                "不代表真实消费者研究。"
            )

        else:
            uploaded = st.file_uploader(
                "上传回收后的问卷数据",
                type=["csv", "xlsx", "json"],
                key="q081_upload"
            )

            st.caption("表格第一行为题目或变量名，每行一份答卷；数字编码请保留原问卷的含义。")
            nature = st.selectbox(
                "资料性质",
                ["未确认", "真实研究资料", "模拟研究资料"],
                key="q081_nature"
            )

            if uploaded is not None:
                raw = uploaded.getvalue()

                try:
                    data = load_data(uploaded.name, raw)
                except Exception as exc:
                    st.error("文件读取失败：" + str(exc))

        if data is not None:
            if data.get("data_type") != "tabular":
                st.error("问卷数据必须为表格结构。")
            else:
                render_workspace(data, raw, nature)

    with history_tab:
        history = list_reports()

        if not history:
            st.info("暂无定量研究历史记录。")
        else:
            lookup = {
                x["report_id"]: x for x in history
            }

            selected = st.selectbox(
                "选择历史定量报告",
                list(lookup),
                format_func=lambda x: (
                    lookup[x]["topic"] + " | "
                    + lookup[x].get("saved_at", "")[:19]
                ),
                key="q081_history"
            )

            report = lookup[selected]

            render_report(report, "q_history")
            transfer_summary(report, "q_history")

def render_workspace(data, raw, nature):
    columns = data["columns"]

    if not columns or not data["rows"]:
        st.warning("文件中没有有效的表格记录。")
        return

    fingerprint = hashlib.sha256(raw).hexdigest()
    prefix = "q081_" + fingerprint[:16]
    demo = nature == "人工构造模拟问卷"

    st.subheader("01 研究背景")

    topic = st.text_input(
        "研究主题",
        placeholder="例如：消费者满意度调查",
        value="模拟耳机消费者问卷分析" if demo else "",
        key=prefix + "_topic"
    )

    brand = st.text_input(
        "研究品牌",
        placeholder="例如：某耳机品牌（可选）",
        value="NovaSound（模拟品牌）" if demo else "",
        key=prefix + "_brand"
    )

    market = st.text_input(
        "研究市场",
        placeholder="例如：新加坡（可选）",
        value="模拟市场" if demo else "",
        key=prefix + "_market"
    )

    objective = st.text_area(
        "研究目标",
        placeholder="例如：比较线上与门店用户的满意度（可选）",
        value="分析满意度、购买意愿及使用场景差异" if demo else "",
        key=prefix + "_objective"
    )

    st.subheader("02 样本质量与清洗")

    options = [None] + columns

    id_field = st.selectbox(
        "答卷唯一编号",
        options,
        index=options.index("ID") if demo else 0,
        format_func=lambda x: x if x is not None else "不指定",
        key=prefix + "_id"
    )

    remove = st.checkbox(
        "删除完全重复答卷",
        value=False,
        key=prefix + "_duplicates"
    )

    try:
        cleaned = clean_data(
            data,
            id_field=id_field,
            remove_exact_duplicates=remove,
            preserve_text_fields=columns
        )
    except Exception as exc:
        st.error("数据清洗失败：" + str(exc))
        return

    rows = cleaned["cleaned_data"]["rows"]
    audit = cleaned["after_audit"]

    cols = st.columns(4)
    cols[0].metric("原始记录", len(data["rows"]))
    cols[1].metric("清洗后记录", len(rows))
    cols[2].metric("缺失单元格", audit["missing_cell_count"])
    cols[3].metric("完全重复记录", audit["duplicate_row_count"])

    with st.expander("查看数据质量及清洗报告"):
        st.json(audit)

    if cleaned["cleaning_status"] == "needs_review":
        st.error("请先处理编号或其他数据质量错误。")
        return

    if not rows:
        st.warning("清洗后没有可分析记录。")
        return

    st.subheader("03 告诉系统每一列代表什么")
    st.caption("例如：职业属于分类选项；1–5 分满意度属于等级评分；消费金额属于数值。不要仅根据数字外观判断题型。")
    from modules.usability import VARIABLE_TYPES

    analysis_columns = [
        c for c in columns if c != id_field
    ]

    if not analysis_columns:
        st.warning("没有可分析变量。")
        return

    types = {}
    scale_limits = {}

    with st.expander("设置问卷变量类型", expanded=True):
        for i, field in enumerate(analysis_columns):
            default_type = 0

            if demo and (
                "满意度" in field or "重要性" in field
            ):
                default_type = 1

            kind = st.selectbox(
                field,
                ["分类变量", "顺序量表（数值编码）",
                 "连续数值", "不分析"],
                index=default_type,
                format_func=VARIABLE_TYPES.get,
                key=prefix + "_type_" + str(i)
            )

            types[field] = kind

            if kind == "顺序量表（数值编码）":
                a, b = st.columns(2)

                lower = a.number_input(
                    field + " 最小值",
                    value=1.0,
                    key=prefix + "_scale_min_" + str(i)
                )

                upper = b.number_input(
                    field + " 最大值",
                    value=5.0,
                    key=prefix + "_scale_max_" + str(i)
                )

                scale_limits[field] = (lower, upper)

    if any(a >= b for a, b in scale_limits.values()):
        st.error("量表最小值必须小于最大值。")
        return

    cat_fields = [
        f for f, t in types.items()
        if t in ("分类变量", "顺序量表（数值编码）")
    ]

    numeric_fields = [
        f for f, t in types.items()
        if t in ("连续数值", "顺序量表（数值编码）")
    ]

    st.subheader("04 选择你想分析的问题")
    st.caption("交叉分析用于比较不同人群的回答，例如职业 × 使用场景；满意度和购买意愿按实际题目设置。不需要的选项可保留“不分析”。")

    cross_fields = [None] + cat_fields

    row_field = st.selectbox(
        "交叉分析 · 第一列（如职业）",
        cross_fields,
        index=cross_fields.index("职业")
        if demo and "职业" in cross_fields else 0,
        format_func=lambda x: x if x else "不分析",
        key=prefix + "_cross_row"
    )

    column_field = st.selectbox(
        "交叉分析 · 第二列（如使用场景）",
        cross_fields,
        index=cross_fields.index("使用场景")
        if demo and "使用场景" in cross_fields else 0,
        format_func=lambda x: x if x else "不分析",
        key=prefix + "_cross_col"
    )

    sat_options = [None] + numeric_fields

    sat_field = st.selectbox(
        "满意度指标字段",
        sat_options,
        index=sat_options.index("满意度")
        if demo and "满意度" in sat_options else 0,
        format_func=lambda x: x if x else "不分析",
        key=prefix + "_sat"
    )

    sat_config = None

    if sat_field:
        default_lower, default_upper = scale_limits.get(
            sat_field, (1.0, 5.0)
        )

        a, b, c = st.columns(3)

        lower = a.number_input(
            "满意度最小值",
            value=default_lower,
            key=prefix + "_sat_min_" + sat_field
        )

        upper = b.number_input(
            "满意度最大值",
            value=default_upper,
            key=prefix + "_sat_max_" + sat_field
        )

        threshold = c.number_input(
            "多少分及以上算高满意度",
            value=4.0,
            key=prefix + "_sat_threshold_" + sat_field
        )

        sat_config = (lower, upper, threshold)

    intent_options = [None] + cat_fields

    intent_field = st.selectbox(
        "购买或复购意愿字段",
        intent_options,
        index=intent_options.index("购买意愿")
        if demo and "购买意愿" in intent_options else 0,
        format_func=lambda x: x if x else "不分析",
        key=prefix + "_intent"
    )

    positive = []

    if intent_field:
        available = [
            x["option"]
            for x in frequency(
                rows, intent_field
            )["distribution"]
        ]

        positive = st.multiselect(
            "选择属于正向意愿的实际选项",
            available,
            default=[
                x for x in available
                if demo and x in ("愿意", "非常愿意")
            ],
            key=prefix + "_positive_" + intent_field
        )

    use_ipa = st.checkbox(
        "识别优先改进事项（重要性－满意度分析，IPA）",
        value=demo,
        key=prefix + "_ipa"
    )

    pairs = []
    ipa_config = None

    if use_ipa:
        if len(numeric_fields) < 2:
            st.warning("至少需要两个数值或量表变量。")
        else:
            st.caption(
                "例如价格重要性与价格满意度均为 1–5 分。请仅匹配同一属性、同方向、同量表的"
                "重要性与满意度字段。"
            )

            a, b = st.columns(2)

            lower = a.number_input(
                "统一量表最小值",
                value=1.0,
                key=prefix + "_ipa_min"
            )

            upper = b.number_input(
                "统一量表最大值",
                value=5.0,
                key=prefix + "_ipa_max"
            )

            pair_count = st.number_input(
                "需要分析的属性数量",
                min_value=1,
                max_value=20,
                value=1,
                step=1,
                key=prefix + "_ipa_count"
            )

            for i in range(int(pair_count)):
                name = st.text_input(
                    f"属性 {i+1} 名称",
                    value="降噪" if demo and i == 0 else "",
                    key=prefix + "_ipa_name_" + str(i)
                )

                importance = st.selectbox(
                    "重要性字段",
                    numeric_fields,
                    index=numeric_fields.index("降噪重要性")
                    if demo and "降噪重要性" in numeric_fields else 0,
                    key=prefix + "_ipa_i_" + str(i)
                )

                performance = st.selectbox(
                    "满意度字段",
                    numeric_fields,
                    index=numeric_fields.index("降噪满意度")
                    if demo and "降噪满意度" in numeric_fields else 1,
                    key=prefix + "_ipa_p_" + str(i)
                )

                pairs.append({
                    "attribute": name,
                    "importance": importance,
                    "performance": performance
                })

            confirmed = st.checkbox(
                "确认所有配对字段含义一致、量表可比",
                key=prefix + "_ipa_confirmed"
            )

            ipa_config = (lower, upper, confirmed)

    st.subheader("05 生成统计报告")
    configuration = hashlib.sha256(json.dumps([nature,topic,brand,market,objective,id_field,remove,types,scale_limits,row_field,column_field,sat_config,sat_field,intent_field,positive,use_ipa,pairs,ipa_config],ensure_ascii=False,sort_keys=True,default=str).encode("utf-8")).hexdigest()
    st.caption("结果仅依据有效答卷计算，不自动判断抽样代表性或因果关系。生成报告不会调用 AI。")

    if st.button(
        "生成定量研究报告",
        type="primary",
        key=prefix + "_run"
    ):
        try:
            if not topic.strip():
                raise ValueError("请填写研究主题。")

            if (row_field is None) != (column_field is None):
                raise ValueError("交叉分析需要两个变量。")

            if intent_field and not positive:
                raise ValueError("请明确选择正向意愿选项。")

            if use_ipa:
                if not ipa_config or not ipa_config[2]:
                    raise ValueError("请确认IPA字段配置。")

                if any(
                    not x["attribute"].strip()
                    or x["importance"] == x["performance"]
                    for x in pairs
                ):
                    raise ValueError("IPA属性或配对字段无效。")

            analysis_rows = []

            # Invalid ordinal values are excluded from statistics,
            # but the source records are never overwritten.
            for row in rows:
                copied = dict(row)

                for field, (lower, upper) in scale_limits.items():
                    from modules.quantitative_engine import number

                    x = number(row.get(field))

                    copied[field] = (
                        x if x is not None
                        and lower <= x <= upper
                        else None
                    )

                analysis_rows.append(copied)

            results = {
                "frequencies": [
                    frequency(analysis_rows, f)
                    for f in cat_fields
                ],
                "numerical": [
                    describe(
                        rows, f,
                        *scale_limits.get(f, (None, None))
                    )
                    for f in numeric_fields
                ],
                "cross": (
                    crosstab(
                        analysis_rows, row_field, column_field
                    )
                    if row_field and column_field else None
                ),
                "satisfaction": (
                    satisfaction(rows, sat_field, *sat_config)
                    if sat_field else None
                ),
                "intent": (
                    positive_rate(
                        analysis_rows, intent_field, positive
                    )
                    if intent_field else None
                ),
                "ipa": (
                    importance_performance(
                        rows, pairs,
                        ipa_config[0], ipa_config[1]
                    )
                    if use_ipa else None
                )
            }

            report = {
                "version": "V0.8.1",
                "created_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "topic": topic,
                "brand": brand,
                "market": market,
                "objective": objective,
                "data_nature": nature,
                "source_file": data["file_name"],
                "file_sha256": fingerprint,
                "original_n": len(data["rows"]),
                "analysis_n": len(rows),
                "removed_duplicates":
                    cleaned["removed_duplicate_count"],
                "variables": types,
                "scale_limits": scale_limits,
                "audit": audit,
                "results": results
            }

            st.session_state[prefix + "_report"] = report
            st.session_state[prefix + "_report_config"] = configuration

        except Exception as exc:
            st.error("分析失败：" + str(exc))

    report = st.session_state.get(prefix + "_report")

    if report and st.session_state.get(prefix + "_report_config") != configuration:
        st.warning("当前配置已变化。请重新生成报告后再下载、保存或交给 AI 解读。之前已保存的报告仍在历史记录。")
        return
    if report:
        st.divider()

        st.caption(
            "以下结果对应上一次点击生成时的配置。"
            "修改变量后请重新生成报告。"
        )

        render_report(report, "q_current")

        if st.button(
            "保存至定量研究历史",
            key=prefix + "_save"
        ):
            try:
                saved = save_report(report)
                st.success(
                    "已保存报告：" + saved["report_id"][:12]
                )
            except Exception as exc:
                st.error("保存失败：" + str(exc))

        transfer_summary(report, "q_current")
