"""
INSIGHT AI
研究场景专项配置模块 V0.3

根据研究类型推荐字段及处理规则。
不自动修改数据，不强制转换字段。
"""

from copy import deepcopy


RESEARCH_PROFILES = {

    "消费者评论": {
        "profile_id": "consumer_reviews",
        "research_method": "consumer_insight",
        "description": "消费者需求、痛点及购买行为研究",
        "supported_data_types": ["tabular", "text"],
        "field_aliases": {
            "review_id": [
                "review_id", "评论ID", "评论编号"
            ],
            "product": [
                "product", "产品", "产品名称"
            ],
            "rating": [
                "rating", "评分", "星级"
            ],
            "channel": [
                "channel", "渠道", "来源平台"
            ],
            "date": [
                "date", "日期", "评论日期"
            ],
            "text": [
                "text", "评论内容", "评论原文",
                "review", "content"
            ]
        },
        "required_roles": ["text"],
        "id_role": "review_id",
        "numeric_roles": ["rating"],
        "date_roles": ["date"],
        "preserve_text_roles": ["text"],
        "remove_exact_duplicates": False
    },

    "定量问卷数据": {
        "profile_id": "quantitative_survey",
        "research_method": "quantitative",
        "description": "问卷统计、交叉分析及消费者分群",
        "supported_data_types": ["tabular"],
        "field_aliases": {
            "respondent_id": [
                "respondent_id", "response_id",
                "受访者编号", "问卷编号",
                "样本编号", "答卷编号"
            ],
            "submission_time": [
                "submission_time",
                "提交时间", "填写时间"
            ],
            "duration": [
                "duration", "答题时长",
                "填写时长"
            ]
        },
        "required_roles": [],
        "id_role": "respondent_id",
        "numeric_roles": [],
        "date_roles": ["submission_time"],
        "preserve_text_roles": [],
        "remove_exact_duplicates": False
    },

    "定性访谈资料": {
        "profile_id": "qualitative_interview",
        "research_method": "qualitative",
        "description": "访谈编码、主题分析及深层需求研究",
        "supported_data_types": ["tabular", "text"],
        "field_aliases": {
            "participant_id": [
                "participant_id",
                "interviewee_id",
                "受访者编号", "访谈对象编号"
            ],
            "transcript": [
                "transcript", "text",
                "访谈原文", "访谈内容",
                "访谈逐字稿", "回答内容"
            ],
            "question": [
                "question", "访谈问题", "问题"
            ],
            "interview_date": [
                "interview_date", "访谈日期"
            ]
        },
        "required_roles": ["transcript"],
        "id_role": None,
        "numeric_roles": [],
        "date_roles": ["interview_date"],
        "preserve_text_roles": ["transcript"],
        "remove_exact_duplicates": False
    },

    "企业及产品资料": {
        "profile_id": "company_product",
        "research_method": "business_research",
        "description": "企业背景及产品信息研究",
        "supported_data_types": [
            "tabular", "text", "structured"
        ],
        "field_aliases": {},
        "required_roles": [],
        "id_role": None,
        "numeric_roles": [],
        "date_roles": [],
        "preserve_text_roles": [],
        "remove_exact_duplicates": False
    },

    "市场与竞品资料": {
        "profile_id": "market_competitor",
        "research_method": "market_research",
        "description": "市场环境及竞品研究",
        "supported_data_types": [
            "tabular", "text", "structured"
        ],
        "field_aliases": {},
        "required_roles": [],
        "id_role": None,
        "numeric_roles": [],
        "date_roles": [],
        "preserve_text_roles": [],
        "remove_exact_duplicates": False
    },

    "其他研究数据": {
        "profile_id": "general_research",
        "research_method": "general",
        "description": "其他商业研究资料",
        "supported_data_types": [
            "tabular", "text", "structured"
        ],
        "field_aliases": {},
        "required_roles": [],
        "id_role": None,
        "numeric_roles": [],
        "date_roles": [],
        "preserve_text_roles": [],
        "remove_exact_duplicates": False
    }
}


def get_research_profile(research_type):
    """获取独立的研究场景配置副本。"""

    if research_type not in RESEARCH_PROFILES:
        raise ValueError(
            f"未知研究类型：{research_type}"
        )

    return deepcopy(
        RESEARCH_PROFILES[research_type]
    )


def normalize_field_name(name):
    """统一字段名称的匹配形式。"""

    return str(name).strip().casefold()


def match_fields(columns, field_aliases):
    """匹配字段角色，不强行解决歧义。"""

    matched = {}
    ambiguous = {}

    for role, aliases in field_aliases.items():

        normalized_aliases = {
            normalize_field_name(alias)
            for alias in aliases
        }

        candidates = [
            column
            for column in columns
            if normalize_field_name(column)
            in normalized_aliases
        ]

        if len(candidates) == 1:

            matched[role] = candidates[0]

        elif len(candidates) > 1:

            ambiguous[role] = candidates

    return matched, ambiguous


def recommend_settings(research_type, data):
    """根据研究类型推荐数据处理设置。"""

    profile = get_research_profile(
        research_type
    )

    data_type = data.get("data_type")

    columns = data.get("columns", [])

    compatible = (
        data_type
        in profile["supported_data_types"]
    )

    matched, ambiguous = match_fields(
        columns,
        profile["field_aliases"]
    )

    required_fields = []
    missing_required_roles = []

    if data_type == "tabular":

        for role in profile["required_roles"]:

            if role in matched:

                required_fields.append(
                    matched[role]
                )

            else:

                missing_required_roles.append(
                    role
                )

    numeric_fields = [
        matched[role]
        for role in profile["numeric_roles"]
        if role in matched
    ]

    date_fields = [
        matched[role]
        for role in profile["date_roles"]
        if role in matched
    ]

    preserve_text_fields = [
        matched[role]
        for role in profile["preserve_text_roles"]
        if role in matched
    ]

    id_field = matched.get(
        profile["id_role"]
    )

    notes = []

    if not compatible:
        notes.append(
            "当前文件数据类型与研究场景不匹配。"
        )

    if ambiguous:
        notes.append(
            "存在多个候选字段，需要人工确认。"
        )

    if missing_required_roles:
        notes.append(
            "部分必要字段尚未匹配，需要人工确认。"
        )

    if research_type == "定量问卷数据":

        notes.append(
            "问卷变量类型需结合问卷题目及编码规则确认，"
            "不能仅依据数字外观自动转换。"
        )

    if research_type == "定性访谈资料":

        notes.append(
            "同一受访者可能对应多条访谈记录，"
            "不能直接将受访者编号视为唯一行标识。"
        )

    return {
        "research_type": research_type,
        "profile_id": profile["profile_id"],
        "research_method": profile["research_method"],
        "compatible_data_type": compatible,
        "matched_fields": matched,
        "ambiguous_fields": ambiguous,
        "missing_required_roles": (
            missing_required_roles
        ),
        "recommended_id_field": id_field,
        "recommended_required_fields": (
            required_fields
        ),
        "recommended_numeric_fields": (
            numeric_fields
        ),
        "recommended_date_fields": date_fields,
        "preserve_text_fields": (
            preserve_text_fields
        ),
        "remove_exact_duplicates": False,
        "notes": notes
    }
