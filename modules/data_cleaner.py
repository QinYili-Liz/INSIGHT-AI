"""
INSIGHT AI
通用数据清洗与标准化模块 V0.3

保护原始数据，记录清洗过程。
不自动填补缺失值，不自动删除重复ID。
"""

import json
import math

from copy import deepcopy
from datetime import date, datetime

from modules.data_audit import audit_data, is_missing


def normalize_text(value):
    """清理文本首尾空格，统一缺失值。"""

    if is_missing(value):
        return None

    if isinstance(value, str):
        return value.strip()

    return value


def normalize_numeric(value):
    """转换明确指定的数值字段。"""

    if is_missing(value):
        return None

    if isinstance(value, bool):
        raise ValueError("布尔值不能直接作为数值。")

    number = float(value)

    if not math.isfinite(number):
        raise ValueError("数值不是有限数字。")

    if number.is_integer():
        return int(number)

    return number


def normalize_date(value):
    """将明确指定的日期字段转换为 ISO 格式。"""

    if is_missing(value):
        return None

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, date):
        return value.isoformat()

    if not isinstance(value, str):
        raise ValueError("无法识别日期类型。")

    text = value.strip()

    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        pass

    try:
        return datetime.fromisoformat(text).isoformat()
    except ValueError:
        pass

    formats = [
        "%Y/%m/%d",
        "%Y年%m月%d日"
    ]

    for fmt in formats:

        try:
            return datetime.strptime(
                text, fmt
            ).date().isoformat()

        except ValueError:
            continue

    raise ValueError(
        f"无法识别日期格式：{text}"
    )


def value_changed(old_value, new_value):
    """判断数据内容或类型是否发生变化。"""

    if type(old_value) is not type(new_value):
        return True

    return old_value != new_value


def clean_tabular(
    data,
    numeric_fields=None,
    date_fields=None,
    required_fields=None,
    id_field=None,
    remove_exact_duplicates=False,
    preserve_text_fields=None
):
    """清洗表格数据并保留完整操作日志。"""

    numeric_fields = set(numeric_fields or [])
    date_fields = set(date_fields or [])
    preserve_text_fields = set(preserve_text_fields or [])

    if preserve_text_fields & (numeric_fields | date_fields):
        raise ValueError(
            "受保护的原文字段不能进行数值或日期转换。"
        )

    original = deepcopy(data)
    cleaned = deepcopy(data)

    columns = cleaned.get("columns", [])
    rows = cleaned.get("rows", [])

    if numeric_fields & date_fields:
        raise ValueError(
            "同一字段不能同时指定为数值和日期。"
        )

    if id_field in numeric_fields | date_fields:
        raise ValueError(
            "唯一ID字段不能自动转换类型。"
        )

    unknown_fields = (
        numeric_fields | date_fields
    ) - set(columns)

    if unknown_fields:
        raise ValueError(
            f"指定的字段不存在：{sorted(unknown_fields)}"
        )

    before_audit = audit_data(
        original,
        required_fields=required_fields,
        id_field=id_field,
        preserve_text_fields=preserve_text_fields
    )
    cleaning_log = []
    conversion_errors = []

    cleaned_rows = []
    source_row_numbers = []
    seen = {}

    removed_duplicate_count = 0

    for row_number, row in enumerate(
        rows, start=1
    ):

        new_row = {}

        for column in columns:

            old_value = row.get(column)

            if column in preserve_text_fields:
                new_value = deepcopy(old_value)
            else:
                new_value = normalize_text(old_value)
            try:

                if column in numeric_fields:

                    new_value = normalize_numeric(
                        new_value
                    )

                elif column in date_fields:

                    new_value = normalize_date(
                        new_value
                    )

            except (
                ValueError,
                TypeError,
                OverflowError
            ) as exc:

                conversion_errors.append({
                    "source_row": row_number,
                    "column": column,
                    "value": old_value,
                    "reason": str(exc)
                })

            new_row[column] = new_value

            if value_changed(
                old_value, new_value
            ):

                cleaning_log.append({
                    "action": "normalize_value",
                    "source_row": row_number,
                    "column": column,
                    "before": old_value,
                    "after": new_value
                })

        # 使用原始记录判断完全重复，
        # 不因清洗后相似而自动删除记录。

        signature = json.dumps(
            row,
            ensure_ascii=False,
            sort_keys=True,
            default=str
        )

        if (
            remove_exact_duplicates
            and signature in seen
        ):

            removed_duplicate_count += 1

            cleaning_log.append({
                "action": "remove_exact_duplicate",
                "source_row": row_number,
                "kept_source_row": seen[signature]
            })

            continue

        if signature not in seen:
            seen[signature] = row_number

        cleaned_rows.append(new_row)

        source_row_numbers.append(
            row_number
        )

    cleaned["rows"] = cleaned_rows
    cleaned["row_count"] = len(cleaned_rows)
    cleaned["column_count"] = len(columns)

    after_audit = audit_data(
        cleaned,
        required_fields=required_fields,
        id_field=id_field,
        preserve_text_fields=preserve_text_fields
    )
    if (
        after_audit["audit_status"] == "failed"
        or conversion_errors
    ):

        cleaning_status = "needs_review"

    elif after_audit["audit_status"] == "warning":

        cleaning_status = "warning"

    else:

        cleaning_status = "completed"

    return {
        "cleaning_status": cleaning_status,
        "original_row_count": len(rows),
        "cleaned_row_count": len(cleaned_rows),
        "removed_duplicate_count": (
            removed_duplicate_count
        ),
        "modified_cell_count": sum(
            item["action"] == "normalize_value"
            for item in cleaning_log
        ),
        "conversion_error_count": len(
            conversion_errors
        ),
        "conversion_errors": conversion_errors,
        "source_row_numbers": source_row_numbers,
        "cleaning_log": cleaning_log,
        "before_audit": before_audit,
        "after_audit": after_audit,
        "cleaned_data": cleaned
    }


def clean_data(
    data,
    numeric_fields=None,
    date_fields=None,
    required_fields=None,
    id_field=None,
    remove_exact_duplicates=False,
    preserve_text_fields=None
):
    """统一的数据清洗入口。"""

    data_type = data.get("data_type")

    if data_type == "tabular":

        return clean_tabular(
            data,
            numeric_fields=numeric_fields,
            date_fields=date_fields,
            required_fields=required_fields,
            id_field=id_field,
            remove_exact_duplicates=(
                remove_exact_duplicates
            ),
            preserve_text_fields=preserve_text_fields
        )
    if data_type == "text":

        # 保留访谈原文，不擅自修改语义。

        cleaned = deepcopy(data)

        audit = audit_data(cleaned)

        return {
            "cleaning_status": (
                "needs_review"
                if audit["audit_status"] == "failed"
                else "preserved"
            ),
            "cleaning_log": [],
            "before_audit": audit,
            "after_audit": deepcopy(audit),
            "cleaned_data": cleaned
        }

    if data_type == "structured":

        # JSON结构化资料需要专用清洗规则。

        return {
            "cleaning_status": "schema_required",
            "cleaning_log": [],
            "cleaned_data": deepcopy(data)
        }

    raise ValueError("无法识别研究数据类型。")
