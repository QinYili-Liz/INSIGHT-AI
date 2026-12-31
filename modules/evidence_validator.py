import math
import re

EXCLUDED = {
    "未发现明确痛点",
    "无明确痛点",
    "无法判断",
    "无痛点",
    "未提及痛点"
}

def obj(value):
    return value if isinstance(value, dict) else {}

def arr(value):
    return value if isinstance(value, list) else []

def extract_ids(value):
    found = set()

    keys = {
        "comment_id", "comment_ids",
        "source_comment_ids", "source_id",
        "evidence_refs", "evidence_ids",
        "record_ids"
    }

    if isinstance(value, dict):
        for key, item in value.items():
            if key in keys:
                values = item if isinstance(item, list) else [item]
                for x in values:
                    if isinstance(x, str):
                        found.add(x)
                    elif isinstance(x, dict):
                        found.update(extract_ids(x))
            else:
                found.update(extract_ids(item))

    elif isinstance(value, list):
        for item in value:
            found.update(extract_ids(item))

    return found


def audit_evidence(validation, snapshot, inputs):
    if not snapshot:
        return {
            "status": "not_checked",
            "issues": [],
            "scope": "没有绑定独立上传的原始评论快照。"
        }

    if inputs.get("consumer_reviews") != snapshot.get(
        "consumer_reviews"
    ):
        return {
            "status": "not_checked",
            "issues": [],
            "scope": "表单评论已修改，与原始证据快照不一致。"
        }

    issues = []

    original = {
        x["comment_id"]: x["text"]
        for x in snapshot["records"]
    }

    stages = obj(validation.get("stages"))
    consumer = obj(stages.get("consumer"))

    quality = obj(consumer.get("data_quality"))

    returned_rows = arr(
        consumer.get("consumer_reviews")
    )

    returned = {}

    for row in returned_rows:
        if not isinstance(row, dict):
            issues.append("模型返回了非法评论记录。")
            continue

        cid = row.get("comment_id")
        text = row.get("text")

        if not isinstance(cid, str):
            issues.append("模型评论ID格式错误。")
            continue

        if cid in returned:
            issues.append("模型返回重复评论ID：" + cid)

        returned[cid] = text

    missing = set(original) - set(returned)
    extra = set(returned) - set(original)

    if missing:
        issues.append(
            "模型遗漏原始评论：" + "、".join(sorted(missing))
        )

    if extra:
        issues.append(
            "模型新增未知评论：" + "、".join(sorted(extra))
        )

    for cid in set(original) & set(returned):
        if returned[cid] != original[cid]:
            issues.append("模型修改了原始评论：" + cid)

    for key in ("raw_comment_count", "valid_comment_count"):
        value = quality.get(key)
        if type(value) is not int or value != len(original):
            issues.append(
                f"{key} 与实际提交评论数不一致。"
            )

    quote_count = 0
    matched_quotes = 0

    # Check every returned quote with an explicit comment_id.
    def walk(value):
        nonlocal quote_count, matched_quotes

        if isinstance(value, dict):
            cid = value.get("comment_id")

            if "quote" in value:
                quote = value.get("quote")
                quote_count += 1

                if (
                    isinstance(cid, str)
                    and cid in original
                    and isinstance(quote, str)
                    and quote.strip()
                    and quote in original[cid]
                ):
                    matched_quotes += 1
                else:
                    issues.append(
                        "原文引用无法匹配：" + str(cid)
                    )

            for item in value.values():
                walk(item)

        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(stages)

    for ref in extract_ids(stages):
        if (
            re.fullmatch(r"R\d+", ref)
            and ref not in original
        ):
            issues.append("发现未知评论证据编号：" + ref)

    pain_ids = set()
    pain_known = False
    category_count = 0

    for section in (
        "purchase_motivation_analysis",
        "pain_point_analysis"
    ):
        block = obj(consumer.get(section))
        categories = block.get("categories")

        if not isinstance(categories, list) or not categories:
            issues.append(section + " 缺少有效分类。")
            continue

        if section == "pain_point_analysis":
            pain_known = True

        for item in categories:
            if not isinstance(item, dict):
                issues.append(section + " 分类格式错误。")
                continue

            name = item.get("category")

            if not isinstance(name, str) or not name.strip():
                issues.append(section + " 缺少分类名称。")
                continue

            evidence = arr(item.get("evidence"))
            ids = extract_ids(evidence)
            ids.update(extract_ids({
                "comment_ids": item.get("comment_ids", [])
            }))

            unknown = ids - set(original)

            if unknown:
                issues.append(
                    name + " 包含未知分类证据。"
                )

            count = item.get("count")
            ratio = item.get("sample_ratio")

            if type(count) is not int or count != len(ids):
                issues.append(name + " 提及数量错误。")

            expected_ratio = len(ids) / len(original)

            if (
                type(ratio) not in (int, float)
                or not math.isfinite(ratio)
                or not math.isclose(
                    ratio, expected_ratio,
                    rel_tol=0,
                    abs_tol=0.0001
                )
            ):
                issues.append(name + " 样本比例错误。")

            category_count += 1

            if (
                section == "pain_point_analysis"
                and name not in EXCLUDED
            ):
                pain_ids.update(ids & set(original))

    if quote_count == 0:
        issues.append("未发现可直接核对的评论原文引用。")

    issues = list(dict.fromkeys(issues))

    return {
        "status": (
            "source_checks_pass"
            if not issues else "source_checks_failed"
        ),
        "issues": issues,
        "source_record_count": len(original),
        "returned_record_count": len(returned),
        "quote_count": quote_count,
        "matched_quotes": matched_quotes,
        "checked_categories": category_count,
        "pain_comment_count": (
            len(pain_ids) if pain_known and not issues else None
        ),
        "pain_sample_ratio": (
            len(pain_ids) / len(original)
            if pain_known and not issues else None
        ),
        "scope": (
            "核对已提交的原始评论快照、"
            "模型回传文本、直接引文、评论编号及"
            "购买动机和痛点分类统计。"
            "不验证语义分类是否正确、"
            "竞品资料真实性或商业推断有效性。"
        )
    }


def apply_source_audit(validation, snapshot, inputs):
    audit = audit_evidence(
        validation, snapshot, inputs
    )

    validation["source_audit"] = audit

    if snapshot and audit["status"] != "not_checked":
        validation["source_snapshot"] = snapshot

    if audit["status"] == "source_checks_failed":
        validation["status"] = "review_required"

        validation.setdefault("issues", []).extend(
            audit["issues"]
        )

    return validation
