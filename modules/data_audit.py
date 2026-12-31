"""
INSIGHT AI
通用数据质量审计模块 V0.3

负责检查数据质量，不修改原始数据。
支持消费者评论、定量问卷及文本研究资料。
"""

import json
import math

from collections import Counter
from datetime import date, datetime


def is_missing(value):
    """判断数据是否缺失。"""

    if value is None:
        return True

    if isinstance(value, float) and math.isnan(value):
        return True

    if isinstance(value, str) and not value.strip():
        return True

    return False


def detect_value_type(value, force_text=False):
    """识别单个非空数据的类型，支持原文字段保护。"""

    if force_text and isinstance(value, str):
        return "text"

    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "numeric"

    if isinstance(value, (date, datetime)):
        return "date"

    if isinstance(value, str):

        try:
            number = float(value.strip())

            if math.isfinite(number):
                return "numeric"

        except ValueError:
            pass

        return "text"

    if isinstance(value, (dict, list)):
        return "structured"

    return "other"


def calculate_ratio(count, total):
    """安全计算比例，避免除以零。"""

    if total == 0:
        return None

    return round(count / total, 4)


def audit_tabular(
    data,
    required_fields=None,
    id_field=None,
    preserve_text_fields=None
):
    """审计表格类型的研究数据。"""

    preserve_text_fields = set(preserve_text_fields or [])
    rows = data.get("rows", [])
    columns = data.get("columns", [])

    row_count = len(rows)
    column_count = len(columns)

    required_fields = required_fields or []

    issues = []
    column_audit = []

    total_missing = 0
    total_cells = row_count * column_count

    # 一、必要字段检查

    missing_required_fields = [
        field
        for field in required_fields
        if field not in columns
    ]

    if missing_required_fields:

        issues.append({
            "severity": "error",
            "type": "missing_required_fields",
            "fields": missing_required_fields
        })

    # 二、字段级完整性及类型检查

    for column in columns:

        values = [
            row.get(column)
            for row in rows
        ]

        missing_count = sum(
            is_missing(value)
            for value in values
        )

        total_missing += missing_count

        valid_values = [
            value
            for value in values
            if not is_missing(value)
        ]

        type_counts = Counter(
            detect_value_type(
                value,
                force_text=(
                    column in preserve_text_fields
                )
            )
            for value in valid_values
        )
        if not type_counts:
            detected_type = "empty"

        elif len(type_counts) == 1:
            detected_type = next(iter(type_counts))

        else:
            detected_type = "mixed"

        unique_count = len({
            json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                default=str
            )
            for value in valid_values
        })

        missing_ratio = calculate_ratio(
            missing_count,
            row_count
        )

        column_audit.append({
            "column": column,
            "detected_type": detected_type,
            "type_distribution": dict(type_counts),
            "missing_count": missing_count,
            "missing_ratio": missing_ratio,
            "valid_count": len(valid_values),
            "unique_count": unique_count
        })

        if missing_count > 0:

            issues.append({
                "severity": (
                    "warning"
                    if missing_ratio >= 0.2
                    else "info"
                ),
                "type": "missing_values",
                "column": column,
                "count": missing_count,
                "ratio": missing_ratio
            })

        if detected_type == "mixed":

            issues.append({
                "severity": "warning",
                "type": "mixed_data_types",
                "column": column,
                "details": dict(type_counts)
            })

    # 三、完全重复记录检查

    row_signatures = [
        json.dumps(
            row,
            ensure_ascii=False,
            sort_keys=True,
            default=str
        )
        for row in rows
    ]

    duplicate_row_count = (
        row_count - len(set(row_signatures))
    )

    if duplicate_row_count > 0:

        issues.append({
            "severity": "warning",
            "type": "duplicate_rows",
            "count": duplicate_row_count
        })

    # 四、唯一标识字段检查

    id_audit = {
        "status": "not_configured"
    }

    if id_field:

        if id_field not in columns:

            id_audit = {
                "status": "field_not_found",
                "field": id_field
            }

            issues.append({
                "severity": "error",
                "type": "id_field_not_found",
                "field": id_field
            })

        else:

            ids = [
                str(row.get(id_field)).strip()
                for row in rows
                if not is_missing(row.get(id_field))
            ]

            id_counts = Counter(ids)

            duplicate_ids = {
                key: count
                for key, count in id_counts.items()
                if count > 1
            }

            missing_id_count = row_count - len(ids)

            id_audit = {
                "status": "checked",
                "field": id_field,
                "missing_id_count": missing_id_count,
                "duplicate_ids": duplicate_ids,
                "duplicate_id_count": sum(
                    count - 1
                    for count in duplicate_ids.values()
                )
            }

            if missing_id_count > 0:

                issues.append({
                    "severity": "error",
                    "type": "missing_ids",
                    "count": missing_id_count
                })

            if duplicate_ids:

                issues.append({
                    "severity": "error",
                    "type": "duplicate_ids",
                    "details": duplicate_ids
                })

    # 五、数据规模检查

    if row_count == 0:

        issues.append({
            "severity": "error",
            "type": "empty_dataset"
        })

    # 六、生成审计状态

    error_count = sum(
        item["severity"] == "error"
        for item in issues
    )

    warning_count = sum(
        item["severity"] == "warning"
        for item in issues
    )

    if error_count > 0:
        audit_status = "failed"

    elif warning_count > 0:
        audit_status = "warning"

    else:
        audit_status = "passed"

    return {
        "data_type": "tabular",
        "audit_status": audit_status,
        "row_count": row_count,
        "column_count": column_count,
        "total_cells": total_cells,
        "missing_cell_count": total_missing,
        "missing_cell_ratio": calculate_ratio(
            total_missing,
            total_cells
        ),
        "duplicate_row_count": duplicate_row_count,
        "missing_required_fields": missing_required_fields,
        "id_audit": id_audit,
        "column_audit": column_audit,
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues
    }


def audit_text(data):
    """审计纯文本研究资料。"""

    content = data.get("content", "")

    character_count = len(content)

    lines = [
        line
        for line in content.splitlines()
        if line.strip()
    ]

    issues = []

    if not content.strip():

        issues.append({
            "severity": "error",
            "type": "empty_text"
        })

    return {
        "data_type": "text",
        "audit_status": (
            "failed" if issues else "passed"
        ),
        "character_count": character_count,
        "non_empty_line_count": len(lines),
        "issues": issues
    }


def audit_data(
    data,
    required_fields=None,
    id_field=None,
    preserve_text_fields=None
):
    """统一的数据质量审计入口。"""

    data_type = data.get("data_type")

    if data_type == "tabular":

        result = audit_tabular(
            data,
            required_fields=required_fields,
            id_field=id_field,
            preserve_text_fields=preserve_text_fields
        )

    elif data_type == "text":

        result = audit_text(data)

    elif data_type == "structured":

        result = {
            "data_type": "structured",
            "audit_status": "not_fully_validated",
            "issues": [{
                "severity": "info",
                "type": "schema_validation_required",
                "message": "结构化数据需要专用Schema审核。"
            }]
        }

    else:

        raise ValueError("无法识别研究数据类型。")

    result["file_name"] = data.get("file_name", "")

    return result