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

st.set_page_config(page_title="消费者洞察 · 最小版", page_icon="📊", layout="wide")


def load_csv_rows():
    """用 csv.DictReader 读取评论；utf-8-sig 兼容带或不带 BOM 的文件。"""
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
    """用 HTML 表格显示字典列表（st.table 内部依赖 pandas，此处不用）。"""
    if not rows:
        st.info("当前筛选条件下没有数据。")
        return
    columns = list(rows[0].keys())
    head = "".join(
        f"<th style='padding:8px;border-bottom:2px solid #ddd;text-align:left'>{html.escape(str(column))}</th>"
        for column in columns
    )
    body = "".join(
        "<tr>"
        + "".join(
            f"<td style='padding:8px;border-bottom:1px solid #eee'>{html.escape(str(row.get(column, '')))}</td>"
            for column in columns
        )
        + "</tr>"
        for row in rows
    )
    st.markdown(
        f"<table style='width:100%;border-collapse:collapse'>"
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>",
        unsafe_allow_html=True,
    )


csv_rows = load_csv_rows()
excel_rows = load_excel_rows()
db_count = sync_sqlite(csv_rows)

st.title("AI 消费者洞察 · 最小版")
st.caption("csv → openpyxl → sqlite3 → Plotly，全程不加载 DataFrame")

products = sorted({row["product"] for row in csv_rows})
channels = sorted({row["channel"] for row in csv_rows})
selected_product = st.selectbox("选择产品", ["全部"] + products)
selected_channel = st.selectbox("选择渠道", ["全部"] + channels)

filtered = [
    row
    for row in csv_rows
    if (selected_product == "全部" or row["product"] == selected_product)
    and (selected_channel == "全部" or row["channel"] == selected_channel)
]

summary = summarize(filtered)
col1, col2, col3 = st.columns(3)
col1.metric("评论总数", len(filtered))
col2.metric("平均评分", round(sum(row["平均评分"] * row["评论数"] for row in summary) / len(filtered), 2) if filtered else 0)
col3.metric("SQLite 记录数", db_count)
st.caption(f"openpyxl 从 Excel 读取 {len(excel_rows)} 行")

st.subheader("评论明细")
show_table(filtered)

st.subheader("各产品平均评分")
if summary:
    figure = go.Figure(
        go.Bar(
            x=[item["产品"] for item in summary],
            y=[item["平均评分"] for item in summary],
            marker_color=["#0ea5e9", "#6366f1", "#f59e0b"],
        )
    )
    figure.update_layout(
        title="平均评分对比",
        xaxis_title="产品",
        yaxis_title="平均评分",
        yaxis=dict(range=[0, 5]),
    )
    st.plotly_chart(figure, width="stretch")
else:
    st.info("没有可绘制的数据。")

# INSIGHT AI V0.3 数据管理中心
from modules.data_center import render_data_center

st.divider()

render_data_center()
