from modules.source_audit_view import render_source_audit
import json
from datetime import datetime
import streamlit as st
import plotly.graph_objects as go

BLUE = "#2563eb"
NAVY = "#17365d"
TEAL = "#0891b2"

LABELS = {
    "structural_pass": "基础结构检查通过",
    "review_required": "需要进一步审核",
    "running": "运行中",
    "execution_uncertain": "执行状态待确认",
    "succeeded": "运行成功",
    "failed": "运行失败"
}

EXCLUDED_PAIN = {
    "未发现明确痛点",
    "无明确痛点",
    "无法判断",
    "无痛点",
    "未提及痛点"
}

def status_label(value):
    return LABELS.get(value, value or "未知状态")

def local_time(value):
    try:
        return datetime.fromisoformat(
            value.replace("Z", "+00:00")
        ).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError, AttributeError):
        return value or "未知时间"

def obj(value):
    return value if isinstance(value, dict) else {}

def arr(value):
    return value if isinstance(value, list) else []

def records(value):
    return [x for x in arr(value) if isinstance(x, dict)]

def display(value):
    if value is None or value == "":
        return "未提供"
    if isinstance(value, list):
        return "；".join(display(x) for x in value) or "无记录"
    if isinstance(value, dict):
        return "；".join(
            str(k) + "：" + display(v)
            for k, v in value.items()
        ) or "无记录"
    return str(value)

def first(data, *keys):
    for key in keys:
        value = data.get(key)
        if value is not None and value != "":
            return value
    return None

def evidence_ids(value):
    found = set()
    keys = {
        "comment_id", "comment_ids",
        "source_comment_ids", "source_id",
        "evidence_refs", "evidence_ids"
    }
    if isinstance(value, dict):
        for key, item in value.items():
            if key in keys:
                for x in item if isinstance(item, list) else [item]:
                    if isinstance(x, str):
                        found.add(x)
                    elif isinstance(x, dict):
                        found.update(evidence_ids(x))
            else:
                found.update(evidence_ids(item))
    elif isinstance(value, list):
        for item in value:
            found.update(evidence_ids(item))
    return found

def bar_chart(labels, values, title, suffix="", key=None):
    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=BLUE,
            text=[f"{v:g}{suffix}" for v in values],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x}<extra></extra>"
        )
    )
    fig.update_layout(
        title=title,
        height=max(270, len(labels) * 48 + 100),
        margin=dict(l=15, r=65, t=60, b=25),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(size=13),
        showlegend=False
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(rangemode="tozero")
    st.plotly_chart(fig, width="stretch", key=key)

def section(title, caption=None):
    st.subheader(title)
    if caption:
        st.caption(caption)

def detail(label, value):
    if value is not None and value != "":
        st.markdown("**" + label + "**")
        st.write(display(value))

def render_dashboard(validation, prefix="current"):
    if not isinstance(validation, dict):
        st.error("分析记录格式不正确。")
        return

    stages = obj(validation.get("stages"))
    metrics = obj(validation.get("metrics"))

    consumer = obj(stages.get("consumer"))
    persona = obj(stages.get("persona"))
    competitor = obj(stages.get("competitor"))
    strategy = obj(stages.get("strategy"))

    context = obj(consumer.get("research_context"))
    reviews = records(consumer.get("consumer_reviews"))
    review_map = {
        x["comment_id"]: x.get("text", "")
        for x in reviews
        if isinstance(x.get("comment_id"), str)
    }

    st.markdown("## INSIGHT AI | 研究决策驾驶舱")
    st.caption("CONSUMER & MARKET INTELLIGENCE")

    brand = first(context, "brand", "brand_name")
    topic = context.get("research_topic")

    if brand:
        st.markdown("### " + str(brand))
    if topic:
        st.write(topic)

    if validation.get("status") == "structural_pass":
        st.success("基础结构检查通过，商业结论仍需独立验证。")
    else:
        st.warning("当前结果需要审核，不可直接作为正式商业决策依据。")
        for issue in arr(validation.get("issues")):
            st.write("- " + str(issue))

    if not stages:
        st.info("当前记录没有可用于可视化的结构化分析结果。")
        return

    pain_categories = records(
        obj(consumer.get("pain_point_analysis")).get("categories")
    )

    valid = metrics.get("valid_reviews")
    pain_ids = set()
    pain_rows = []
    pain_valid = (
        type(valid) is int
        and valid > 0
        and valid == len(review_map)
        and bool(pain_categories)
    )

    for row in pain_categories:
        name = row.get("category")

        if name in EXCLUDED_PAIN:
            continue

        ids = evidence_ids(row)
        count = row.get("count")

        if (
            not isinstance(name, str)
            or not name.strip()
            or type(count) is not int
            or count < 0
            or count != len(ids)
            or not ids.issubset(review_map)
        ):
            pain_valid = False

        pain_ids.update(ids)

        if type(count) is int and count > 0:
            pain_rows.append({
                "痛点类别": name or "未命名类别",
                "提及数": count,
                "证据编号": "、".join(sorted(ids))
            })

    pain_rate = (
        len(pain_ids) / valid * 100
        if pain_valid else None
    )

    cols = st.columns(5)
    values = [
        ("有效样本", valid),
        (
            "明确痛点比例",
            f"{pain_rate:.1f}%" if pain_rate is not None else None
        ),
        ("已验证分群", metrics.get("validated_segments")),
        ("竞品数量", metrics.get("competitors")),
        ("候选策略", metrics.get("strategies"))
    ]

    for col, (label, value) in zip(cols, values):
        col.metric(label, value if value is not None else "N/A")

    strategies = records(strategy.get("strategic_recommendations"))
    strategy_map = {
        x["strategy_id"]: x
        for x in strategies
        if isinstance(x.get("strategy_id"), str)
    }

    priority = obj(strategy.get("recommended_priority"))
    pid = priority.get("strategy_id")
    selected_strategy = (
        obj(strategy_map.get(pid))
        if isinstance(pid, str) else {}
    )

    section("优先验证策略")

    if selected_strategy:
        st.markdown(
            "### " + display(selected_strategy.get("strategy_name"))
        )
        detail("选择理由", priority.get("rationale"))
        detail("待满足条件", priority.get("required_conditions"))
    else:
        st.info("尚无可关联的优先策略。")

    tabs = st.tabs([
        "消费者洞察",
        "用户画像",
        "竞品研究",
        "商业策略",
        "路线图与KPI",
        "证据与完整报告"
    ])

    with tabs[0]:
        section(
            "消费者痛点分布",
            "同一评论可以包含多个痛点；分类提及数不能直接相加为人数。"
        )

        if pain_valid and pain_rows:
            bar_chart(
                [x["痛点类别"] for x in pain_rows],
                [
                    x["提及数"] / valid * 100
                    for x in pain_rows
                ],
                "各痛点评论提及比例",
                "%", key=prefix + "_pain_chart"
            )
            st.dataframe(
                pain_rows,
                hide_index=True,
                width="stretch"
            )
        elif pain_valid:
            st.info("本次样本未识别出明确痛点。")
        else:
            st.warning("痛点统计缺少有效证据或口径不一致，暂不绘图。")

        section("购买动机与选择因素")

        motivation = obj(
            consumer.get("purchase_motivation_analysis")
        )

        detail("分析状态", motivation.get("status"))
        detail("解释", motivation.get("interpretation"))

        motivation_rows = [
            {
                "分类": x.get("category"),
                "提及数": x.get("count"),
                "证据": "、".join(sorted(evidence_ids(x)))
            }
            for x in records(motivation.get("categories"))
        ]

        if motivation_rows:
            st.dataframe(
                motivation_rows,
                hide_index=True,
                width="stretch"
            )

        section("核心消费者洞察")

        for i, insight in enumerate(
            records(consumer.get("core_consumer_insights")), 1
        ):
            with st.container(border=True):
                st.markdown(
                    f"**洞察 {i} | "
                    + display(insight.get("evidence_level"))
                    + "**"
                )
                st.write(
                    first(insight, "insight", "finding")
                    or "未提供"
                )
                st.caption(
                    "证据：" + "、".join(sorted(evidence_ids(insight)))
                )

        with st.expander("核心需求及潜在机会"):
            st.json(consumer.get("core_needs_analysis", {}))
            st.json(consumer.get("unmet_needs_analysis", {}))

    with tabs[1]:
        section("消费者画像与分群")

        quality = obj(persona.get("segmentation_quality_control"))

        detail("分群质量", quality.get("status"))

        segments = records(persona.get("user_segments"))

        if not segments:
            st.info("未生成可展示的候选群体。")

        for segment in segments:
            with st.container(border=True):
                st.markdown(
                    "### " + display(segment.get("segment_name"))
                )
                st.caption(
                    display(segment.get("segment_status"))
                    + " | 置信度："
                    + display(segment.get("confidence_level"))
                )
                detail(
                    "支持证据",
                    "、".join(sorted(evidence_ids(segment)))
                )
                detail("核心需求", segment.get("core_needs"))
                detail("购买动机", segment.get("purchase_motivations"))
                detail("痛点", segment.get("pain_points"))
                with st.expander("详细用户画像"):
                    st.json(segment.get("user_persona", {}))

        st.caption(
            "评论记录不等同于独立消费者；候选群体不等同于已验证市场细分。"
        )

    with tabs[2]:
        section("竞品定位与价格")

        competitors = records(competitor.get("competitor_list"))
        price_groups = {}
        rows = []

        for item in competitors:
            name = display(item.get("name"))
            price = item.get("price")
            amount = None
            currency = None
            basis = None

            if isinstance(price, dict):
                amount = price.get("amount")
                currency = price.get("currency")
                basis = price.get("basis")
            elif item.get("simulated_price_sgd") is not None:
                amount = item.get("simulated_price_sgd")
                currency = "SGD"
                basis = "模拟资料"

            rows.append({
                "竞品": name,
                "定位": display(
                    first(item, "positioning", "simulated_positioning")
                ),
                "价格": display(amount if amount is not None else price),
                "币种": display(currency),
                "价格口径": display(basis),
                "证据编号": display(item.get("source_id")),
                "资料状态": display(item.get("comparison_status"))
            })

            if (
                type(amount) in (int, float)
                and amount >= 0
                and isinstance(currency, str)
                and currency.strip()
            ):
                price_groups.setdefault(currency, []).append(
                    (name, amount)
                )

        if rows:
            st.dataframe(
                rows,
                hide_index=True,
                width="stretch"
            )

        for currency, items in price_groups.items():
            if len(items) >= 2:
                bar_chart(
                    [x[0] for x in items],
                    [x[1] for x in items],
                    "输入资料所列金额：" + currency,
                    key=prefix + "_price_" + currency
                )

        st.caption(
            "仅展示原始资料中的金额；同币种不代表型号、税费、时间或交易口径可比。"
        )

        for title, key in [
            ("品牌定位", "brand_positioning_comparison"),
            ("竞争优势", "competitive_advantages"),
            ("竞争短板", "competitive_weaknesses"),
            ("市场机会", "market_opportunities")
        ]:
            with st.expander(title):
                st.json(competitor.get(key, {}))

    with tabs[3]:
        section("商业策略与验证方案")

        if not strategies:
            st.info("暂无可展示策略。")

        for item in strategies:
            with st.container(border=True):
                st.markdown(
                    "### " + display(item.get("strategy_name"))
                )

                if item.get("strategy_id") == pid:
                    st.caption("优先验证策略")

                for title, key in [
                    ("目标对象", "target_segment"),
                    ("待解决问题", "problem"),
                    ("核心行动", "strategic_action"),
                    ("预期价值", "expected_value"),
                    ("实施步骤", "implementation_steps"),
                    ("验证方法", "validation_method"),
                    ("相关指标", "KPI"),
                    ("执行风险", "risks")
                ]:
                    detail(title, item.get(key))

                st.caption(
                    "证据编号：" + "、".join(sorted(evidence_ids(item)))
                )

        section("策略对比")

        comparison = records(strategy.get("strategy_comparison"))

        if comparison:
            st.dataframe([
                {
                    "策略": display(
                        obj(strategy_map.get(x.get("strategy_id")))
                        .get("strategy_name")
                    ) if isinstance(x.get("strategy_id"), str)
                    else "未关联策略",
                    "消费者价值": display(x.get("consumer_value")),
                    "潜在商业价值": display(x.get("potential_commercial_value")),
                    "实施难度": display(x.get("implementation_difficulty")),
                    "风险": display(x.get("execution_risk"))
                }
                for x in comparison
            ], hide_index=True, width="stretch")

    with tabs[4]:
        section("实施路线图")

        phases = records(
            obj(strategy.get("implementation_roadmap")).get("phases")
        )

        for i, phase in enumerate(phases, 1):
            with st.container(border=True):
                st.markdown(
                    f"### 阶段 {i} | " + display(phase.get("phase"))
                )
                detail("关键行动", phase.get("actions"))
                detail("依赖与限制", phase.get("dependencies_and_blockers"))
                detail("决策条件", phase.get("decision_gate"))

        section("KPI 指标体系")

        kpis = records(
            obj(strategy.get("KPI_framework")).get("metrics")
        )

        for item in kpis:
            with st.expander(
                display(item.get("kpi_id"))
                + " | " + display(item.get("name"))
            ):
                for label, key in [
                    ("计算公式", "formula"),
                    ("分子", "numerator"),
                    ("分母", "denominator"),
                    ("统计周期", "time_window"),
                    ("数据来源", "data_sources"),
                    ("采集可行性", "current_collectability"),
                    ("基线建立方法", "baseline_method"),
                    ("目标值", "target")
                ]:
                    detail(label, item.get(key))

        st.caption("KPI定义不等于已经产生实际业务绩效。")

    with tabs[5]:
        render_source_audit(validation, prefix)

        section("证据目录")

        if reviews:
            st.dataframe(
                [
                    {
                        "评论ID": row.get("comment_id"),
                        "模型回传原文": row.get("text")
                    }
                    for row in reviews
                ],
                hide_index=True,
                width="stretch"
            )

        st.warning(
            "以上证据来自模型回传记录，尚未完成与独立原始文件的逐条核验。"
        )

        section("研究限制")

        for item in arr(strategy.get("risks_and_limitations")):
            st.write("- " + display(item))

        report = validation.get("report", "")

        if report:
            with st.expander("查看完整 Markdown 研究报告"):
                st.markdown(report, unsafe_allow_html=False)

            st.download_button(
                "下载完整研究报告",
                report,
                file_name="insight_ai_report.md",
                mime="text/markdown",
                key=prefix + "_dashboard_md"
            )

        st.download_button(
            "下载结构化分析数据",
            json.dumps(
                stages,
                ensure_ascii=False,
                indent=2
            ),
            file_name="insight_ai_research.json",
            mime="application/json",
            key=prefix + "_dashboard_json"
        )

        with st.expander("查看四阶段原始 JSON"):
            st.json(stages)
