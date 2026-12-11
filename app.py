"""AI Consumer Insight & Market Strategy Platform - 最小可运行版本.

数据处理全部使用 Python 标准库 / openpyxl / Plotly，不依赖 DataFrame。
"""

import csv
import html
import sqlite3
from collections import defaultdict
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st
from openpyxl import load_workbook

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "data" / "reviews.csv"
XLSX_PATH = BASE_DIR / "data" / "reviews.xlsx"
DB_PATH = BASE_DIR / "data" / "insights.db"

st.set_page_config(
    page_title="INSIGHT AI | 消费者洞察与市场策略",
    page_icon="📊",
    layout="wide"
)
# INSIGHT AI Global Visual Design
st.markdown(
    """
    <style>
        .stApp {
            background-color: #F3F6FA;
        }

        .block-container {
            max-width: 1440px;
            padding-top: 2.5rem;
            padding-bottom: 3rem;
        }

        h1, h2, h3 {
            color: #11263D;
            letter-spacing: -0.3px;
        }

        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #DFE7EF;
            border-left: 4px solid #3979B5;
            border-radius: 12px;
            padding: 20px 24px;
            box-shadow: 0 3px 12px rgba(17, 38, 61, 0.04);
        }

        [data-testid="stMetricLabel"] {
            color: #64748B;
        }

        [data-testid="stMetricValue"] {
            color: #173B5B;
            font-weight: 700;
        }

        [data-testid="stSelectbox"] {
            background-color: #FFFFFF;
            border: 1px solid #DFE7EF;
            border-radius: 10px;
            padding: 10px 16px;
        }

        [data-testid="stFileUploader"] {
            background-color: #FFFFFF;
            border: 1px solid #DFE7EF;
            border-radius: 12px;
            padding: 16px;
        }

        [data-testid="stCaptionContainer"] {
            color: #64748B;
        }

        hr {
            border-color: #DCE5EE;
        }
        .insight-table-wrap { overflow-x: auto; background: white; border: 1px solid #DFE7EF; border-radius: 12px; }
        .insight-table { width: 100%; border-collapse: collapse; color: #22374D; font-size: 14px; }
        .insight-table th { background: #EAF0F7; color: #173B5B; text-align: left; padding: 12px; }
        .insight-table td { padding: 12px; border-bottom: 1px solid #E5EAF0; white-space: pre-wrap; overflow-wrap: anywhere; }
        .insight-table tr:nth-child(even) { background: #F8FAFC; }
        .insight-table td:nth-child(-n+5) { white-space: nowrap; }
        [data-testid="stMetric"] { min-height: 116px; }
        [data-testid="stMetricLabel"] p { font-size: 13px; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 12px; }
    </style>
    """,
    unsafe_allow_html=True
)


def load_csv_rows():
    """用 csv.DictReader 读取评论；utf-8-sig 兼容带或不带 BOM 的文件。"""
    if not CSV_PATH.exists():
        return []
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_excel_rows():
    """用 openpyxl 读取 Excel，返回字典列表。"""
    if not XLSX_PATH.exists():
        return []
    workbook = load_workbook(XLSX_PATH, read_only=True, data_only=True)
    sheet = workbook.active
    raw = list(sheet.iter_rows(values_only=True))
    workbook.close()
    if not raw:
        return []
    headers = [str(value) for value in raw[0]]
    return [dict(zip(headers, values)) for values in raw[1:]]


def sync_sqlite(rows):
    """用内置 sqlite3 写入并回读评审数据。"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS reviews (
               review_id TEXT PRIMARY KEY,
               product TEXT, rating INTEGER,
               channel TEXT, date TEXT, text TEXT
           )"""
    )
    cursor.executemany(
        "INSERT OR REPLACE INTO reviews VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                row["review_id"], row["product"], int(row["rating"]),
                row["channel"], row["date"], row["text"],
            )
            for row in rows
        ],
    )
    conn.commit()
    count = cursor.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    conn.close()
    return count


def summarize(rows):
    """用原生字典按产品聚合评分。"""
    buckets = defaultdict(list)
    for row in rows:
        buckets[row["product"]].append(int(row["rating"]))
    result = [
        {
            "产品": product,
            "评论数": len(scores),
            "平均评分": round(sum(scores) / len(scores), 2),
        }
        for product, scores in buckets.items()
    ]
    return sorted(result, key=lambda item: item["平均评分"], reverse=True)


def show_table(rows):
    """Display escaped source evidence without changing original values."""
    if not rows:
        st.info("当前筛选条件下没有数据。")
        return
    columns = list(rows[0].keys())
    labels = {"review_id": "证据编号", "product": "产品", "rating": "评分",
              "channel": "渠道", "date": "日期", "text": "消费者原文"}
    head = "".join(f"<th>{html.escape(labels.get(c, c))}</th>" for c in columns)
    body = "".join(
        "<tr>" + "".join(
            f"<td>{html.escape(str(row.get(c, '')))}</td>" for c in columns
        ) + "</tr>" for row in rows
    )
    st.markdown(
        f'<div class="insight-table-wrap"><table class="insight-table">'
        f'<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>',
        unsafe_allow_html=True,
    )


csv_rows = load_csv_rows()
excel_rows = load_excel_rows()
db_count = sync_sqlite(csv_rows)

st.markdown(
    """
    <div style="background: linear-gradient(110deg, #11263D 0%, #1C4265 100%);
                padding: 24px 30px;
                border-radius: 14px;
                margin-bottom: 8px;
                border: 1px solid #294967;">
        <div style="color: #A9C5DF;
                    font-size: 12px;
                    letter-spacing: 2.5px;
                    font-weight: 600;">
            CONSUMER INTELLIGENCE PLATFORM
        </div>
        <div style="color: #FFFFFF;
                    font-size: 36px;
                    font-weight: 750;
                    margin-top: 12px;
                    letter-spacing: 1px;">
            INSIGHT AI
        </div>
        <div style="color: #E1EAF4;
                    font-size: 23px;
                    font-weight: 600;
                    margin-top: 4px;">
            AI 消费者洞察与市场策略驾驶舱
        </div>
        <div style="color: #B8CDE0;
                    font-size: 14px;
                    margin-top: 12px;">
            From Consumer Evidence to Business Strategy
        </div>
        <div style="border-top: 1px solid #41617E;
                    margin-top: 22px;
                    padding-top: 14px;
                    color: #A9C5DF;
                    font-size: 12px;
                    letter-spacing: 1px;">
            V0.3 DEVELOPMENT EDITION | DEMONSTRATION DATA
        </div>
    </div>
    """,
    unsafe_allow_html=True
)
products = sorted({row["product"] for row in csv_rows})
channels = sorted({row["channel"] for row in csv_rows})
st.caption("DEMO DATA | 首页展示本地演示数据；下方数据管理中心单独处理上传资料。")
if not CSV_PATH.exists():
    st.info("未找到本地演示评论文件 data/reviews.csv。可继续使用下方数据管理中心上传研究资料。")
filter_left, filter_right = st.columns(2)
selected_product = filter_left.selectbox("研究产品 · Product", ["全部"] + products)
selected_channel = filter_right.selectbox("反馈渠道 · Channel", ["全部"] + channels)

filtered = [
    row
    for row in csv_rows
    if (selected_product == "全部" or row["product"] == selected_product)
    and (selected_channel == "全部" or row["channel"] == selected_channel)
]

summary = summarize(filtered)

# Executive Overview
st.subheader("01 | Executive Overview · 核心研究指标")
st.caption("Research Metrics | 当前筛选范围")

review_count = len(filtered)

average_rating = (
    sum(int(row["rating"]) for row in filtered) / review_count
    if review_count else None
)

product_count = len({
    row["product"] for row in filtered
})

channel_count = len({
    row["channel"] for row in filtered
})

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "评论样本 · Reviews",
    review_count
)

col2.metric(
    "平均评分 · Rating",
    f"{average_rating:.2f}" if average_rating is not None else "N/A"
)

col3.metric(
    "研究产品 · Products",
    product_count
)

col4.metric(
    "覆盖渠道 · Channels",
    channel_count
)

st.caption(
    f"数据运行状态 | SQLite 存储记录：{db_count} 条"
    f" | Excel 读取记录：{len(excel_rows)} 条"
)

st.subheader("02 | Product Performance · 产品表现")
st.caption("按当前筛选范围计算；评分为 1–5 分制，样本量较小，仅供演示。")
if summary:
    figure = go.Figure(go.Bar(
        x=[item["产品"] for item in summary],
        y=[item["平均评分"] for item in summary],
        customdata=[item["评论数"] for item in summary],
        text=[f'{item["平均评分"]:.2f}' for item in summary],
        textposition="outside",
        cliponaxis=False,
        marker_color="#3979B5",
        hovertemplate="%{x}<br>平均评分：%{y:.2f}<br>评论样本：%{customdata}<extra></extra>",
    ))
    figure.update_layout(
        template="plotly_white", height=340,
        margin=dict(l=48, r=30, t=32, b=54),
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
        font=dict(color="#22374D", size=13),
        bargap=0.55, showlegend=False,
        xaxis=dict(title=None, fixedrange=True),
        yaxis=dict(title="平均评分 / 5", range=[0, 5.5], tickvals=[0,1,2,3,4,5], gridcolor="#E5EAF0", fixedrange=True),
    )
    st.plotly_chart(figure, width="stretch", theme=None)
else:
    st.info("当前筛选范围没有可绘制的数据。")

st.subheader("03 | Consumer Evidence · 消费者原始证据")
st.caption(f"当前展示 {review_count} 条评论；保留原始记录编号及文本内容。")
show_table(filtered)

# INSIGHT AI V0.3 数据管理中心
from modules.data_center import render_data_center

st.divider()
st.caption("04 | DATA ENGINEERING · 研究数据工程")
render_data_center()
