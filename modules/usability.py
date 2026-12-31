"""User-facing labels and safe local draft preparation. No network."""
import io
from pathlib import Path
OCR_LANG={"chi_sim+eng":"中文与英文混合","eng":"英文","chi_sim":"简体中文"}
OCR_QUALITY={2:"快速识别（耗时较短）",3:"标准识别（推荐）",4:"高精度识别（耗时较长）"}
VARIABLE_TYPES={"分类变量":"分类选项（如职业、渠道）","顺序量表（数值编码）":"等级评分（如满意度 1–5 分）","连续数值":"数值（如年龄、消费金额）","不分析":"跳过此列"}
MODE_HELP={
"survey_design":"适合还未开始收集答卷：生成问卷、选项、编码表和分析计划。设计草案不代表真实调查结果。",
"interview_design":"适合还未开始访谈：生成访谈提纲、追问、时间安排及研究计划。",
"quantitative_analysis":"适合已有统计结果：解释指标与差异，形成商业建议。原始答卷或订单先在定量研究或零售交易计算。",
"qualitative_analysis":"适合已有评论或访谈：提炼主题、痛点及可追溯的原文证据。片段数不等于受访人数。"}
FIELD_EXAMPLES={
"research_topic":"例如：新加坡潮玩消费者需求与痛点分析",
"brand_name":"例如：模拟潮玩品牌（没有特定品牌可填不适用）",
"product_context":"例如：品牌经营线上商城与实体店，近期希望优化新品预约。",
"market_scope":"例如：新加坡",
"research_objective":"例如：了解购买障碍，为门店库存展示与预约功能提供决策依据。",
"target_population":"例如：近期购买或关注该品类的成年消费者"}
ROLE_LABELS={"text":"评论原文","review_id":"评论编号","rating":"评分","date":"日期","respondent_id":"答卷编号","submission_time":"提交时间","transcript":"访谈原文","interview_date":"访谈日期","participant_id":"受访者编号","brand":"品牌","product":"产品","source":"来源","channel":"渠道","platform":"平台"}
INTAKE_COLUMNS={"file":"文件","count":"原始记录/片段","valid":"有效片段","blank":"空白","duplicate_text":"重复文本","note":"说明","id":"证据编号","location":"原文位置","text":"原文"}
def rows_in_chinese(rows, labels):
    return [{labels.get(k,k):v for k,v in r.items()} for r in rows]
def retail_template():
    from openpyxl import Workbook
    from modules.retail_engine import HEADERS
    w=Workbook(); ws=w.active; ws.title="Transactions"; ws.append(list(HEADERS)); ws.freeze_panes="A2"
    for col in ws.columns: ws.column_dimensions[col[0].column_letter].width=22
    buf=io.BytesIO();w.save(buf);w.close();return buf.getvalue()
def draft_payload(text):
    if not text.strip():raise ValueError("没有可导入的文字。")
    # Deliberately reset old research context to prevent cross-project mixing.
    return dict(research_mode="qualitative_analysis",research_topic="",brand_name="",product_context="",market_scope="",research_objective="",target_population="",research_materials=text)
