import json
import re

STAGE_FIELDS = {
    "consumer": {
        "data_quality": dict,
        "consumer_reviews": list,
        "pain_point_analysis": dict
    },
    "persona": {
        "segmentation_quality_control": dict,
        "user_segments": list
    },
    "competitor": {
        "competitor_list": list,
        "brand_positioning_comparison": dict
    },
    "strategy": {
        "strategic_recommendations": list,
        "recommended_priority": dict,
        "KPI_framework": dict,
        "implementation_roadmap": dict
    }
}

def parse_json(value):
    def pairs(items):
        result = {}
        for key, val in items:
            if key in result:
                raise ValueError("Duplicate JSON key: " + key)
            result[key] = val
        return result

    def invalid(value):
        raise ValueError("Invalid JSON number: " + value)

    if isinstance(value, str):
        value = value.strip()
        match = re.fullmatch(
            r"```(?:json)?\s*(.*?)\s*```",
            value, re.S | re.I
        )
        if match:
            value = match.group(1)

        value = json.loads(
            value,
            object_pairs_hook=pairs,
            parse_constant=invalid
        )

    if not isinstance(value, dict):
        raise ValueError("Expected JSON object.")

    return value

def validate_result(result):
    issues = []
    stages = {}
    candidates = {}
    outputs = result.get("outputs")

    if not isinstance(outputs, dict):
        outputs = {}
        issues.append("API outputs must be an object.")

    if result.get("status") != "succeeded":
        issues.append("Workflow did not complete successfully.")

    report = ""

    for name, value in outputs.items():
        if name in ("final_report", "report_markdown"):
            if isinstance(value, str):
                report = value

        try:
            parsed = parse_json(value)
        except (ValueError, TypeError):
            continue

        for stage, fields in STAGE_FIELDS.items():
            if all(
                isinstance(parsed.get(k), t)
                for k, t in fields.items()
            ):
                candidates.setdefault(stage, []).append(
                    (name, parsed)
                )

    for stage, items in candidates.items():
        if len(items) == 1:
            stages[stage] = items[0][1]
        else:
            issues.append(
                "Ambiguous output mapping: " + stage
            )

    missing = [
        name for name in STAGE_FIELDS
        if name not in stages
    ]

    for stage in missing:
        issues.append(
            "Missing or invalid stage output: " + stage
        )

    if not report.strip():
        issues.append("Markdown report missing.")

    if "未通过" in report:
        issues.append(
            "Upstream report contains a failed quality flag."
        )

    consumer = stages.get("consumer", {})
    quality = consumer.get("data_quality", {})
    rows = consumer.get("consumer_reviews", [])

    review_ids = [
        row["comment_id"]
        for row in rows
        if isinstance(row, dict)
        and isinstance(row.get("comment_id"), str)
        and row["comment_id"].strip()
        and isinstance(row.get("text"), str)
        and row["text"].strip()
    ]

    unique_ids = set(review_ids)
    declared = quality.get("valid_comment_count")

    if consumer and (
        type(declared) is not int
        or declared < 0
        or declared != len(unique_ids)
        or len(review_ids) != len(unique_ids)
        or len(review_ids) != len(rows)
    ):
        issues.append("Review count or ID consistency error.")

    return {
        "status": (
            "structural_pass" if not issues
            else "review_required"
        ),
        "issues": issues,
        "stages": stages,
        "report": report,
        "output_keys": list(outputs.keys()),
        "metrics": {
            "valid_reviews": (
                len(unique_ids) if consumer else None
            ),
            "validated_segments": (
                stages.get("persona", {})
                .get("segmentation_quality_control", {})
                .get("validated_segment_count")
            ),
            "competitors": (
                len(stages["competitor"]["competitor_list"])
                if "competitor" in stages else None
            ),
            "strategies": (
                len(stages["strategy"]["strategic_recommendations"])
                if "strategy" in stages else None
            )
        }
    }
