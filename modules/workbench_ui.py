"""Read-only workbench data and translations; no model or network access."""
import csv, io, json
from pathlib import Path

VERSION="1.3.2"
PAGES=("工作台","数据质量与清洗","定量研究","零售交易","专业研究工作室","原有市场研究")
EN=("Overview","Data quality","Quantitative research","Retail analytics","Research studio","Advanced compatibility (Dify)")
DESCRIPTIONS=(
    ("已有原始数据？智能体检、选择清洗规则、关联表格，导出审计底稿与清洗数据。","Have raw data? Check missing values, duplicates and formats; export cleaned tables."),
    ("已有回收的问卷？计算选项占比、群体差异、满意度和购买意愿。","Have survey responses? Calculate option shares, group differences, satisfaction and purchase intention."),
    ("已有订单明细？查看销售趋势、客户分组和观察期复购，导出图表报告（指定表格格式）。","Have transaction records? Explore sales trends, customer groups and observed repeats; export reports (required schema)."),
    ("需要设计问卷或访谈、处理评论及录音、解读统计结果？在这里准备资料、选用 AI 并导出研究成果。","Design surveys and interviews, prepare comments and recordings, interpret statistics with optional AI."),
)
def label(page,english=False):
    return EN[PAGES.index(page)] if english else ("高级兼容 · Dify" if page==PAGES[-1] else page)
def public_case():
    return json.loads(Path(__file__).with_name("retail_case.json").read_text(encoding="utf-8"))
def metrics(case):
    s=case["summary"]
    return (f"£{s['positive_gbp']:,.2f}",f"{s['orders']:,}",f"{s['identified_customers']:,}",
            "—" if s["repeat_pct"] is None else f"{s['repeat_pct']:.2f}%")
def survey_demo():
    """Explicitly synthetic example; no original consumer information."""
    rows=[["synthetic_id","channel","satisfaction","repurchase","importance_price","performance_price"],
          ["S01","Online",5,"Yes",5,4],["S02","Store",4,"Yes",4,4],
          ["S03","Online",3,"No",5,2],["S04","Store",4,"Yes",4,3],
          ["S05","Online",2,"No",5,2],["S06","Store",5,"Yes",3,4],
          ["S07","Online",4,"Yes",4,3],["S08","Store",3,"No",4,3],
          ["S09","Online","","Unknown",5,""],["S10","Store",4,"Yes",4,4]]
    f=io.StringIO(newline="");csv.writer(f).writerows(rows)
    return f.getvalue().encode("utf-8-sig")


def legacy_configured():
    """Read-only local check; do not contact Dify or disclose configuration."""
    from modules.dify_client import config, get_fields
    try:
        config()
        get_fields()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False
    return True
