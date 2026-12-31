import math
import statistics
from collections import Counter

def missing(value):
    return (
        value is None
        or isinstance(value, str) and not value.strip()
        or isinstance(value, float) and math.isnan(value)
    )

def number(value):
    if missing(value) or isinstance(value, bool):
        return None

    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (ValueError, TypeError, OverflowError):
        return None

def category(value):
    if missing(value):
        return None
    return str(value).strip()

def ratio(a, b):
    return a / b if b else None

def frequency(rows, field):
    values = [
        category(r.get(field)) for r in rows
    ]

    counts = Counter(
        x for x in values if x is not None
    )

    valid = sum(counts.values())

    return {
        "field": field,
        "total_n": len(rows),
        "valid_n": valid,
        "missing_n": len(rows) - valid,
        "distribution": [
            {
                "option": name,
                "count": count,
                "ratio": ratio(count, valid)
            }
            for name, count in counts.most_common()
        ]
    }

def describe(rows, field, minimum=None, maximum=None):
    if minimum is not None and maximum is not None:
        if minimum > maximum:
            raise ValueError("Invalid scale range.")

    values = []
    missing_n = 0
    invalid_n = 0
    out_of_range_n = 0

    for row in rows:
        raw = row.get(field)

        if missing(raw):
            missing_n += 1
            continue

        x = number(raw)

        if x is None:
            invalid_n += 1
            continue

        if (
            minimum is not None and x < minimum
            or maximum is not None and x > maximum
        ):
            out_of_range_n += 1
            continue

        values.append(x)

    n = len(values)

    return {
        "field": field,
        "total_n": len(rows),
        "valid_n": n,
        "missing_n": missing_n,
        "invalid_n": invalid_n,
        "out_of_range_n": out_of_range_n,
        "mean": statistics.mean(values) if n else None,
        "median": statistics.median(values) if n else None,
        "sample_sd": statistics.stdev(values) if n > 1 else None,
        "min": min(values) if n else None,
        "max": max(values) if n else None
    }

def crosstab(rows, row_field, column_field):
    if row_field == column_field:
        raise ValueError("Select two different variables.")

    counts = Counter()

    for row in rows:
        a = category(row.get(row_field))
        b = category(row.get(column_field))

        if a is not None and b is not None:
            counts[(a, b)] += 1

    row_totals = Counter()
    col_totals = Counter()

    for (a, b), n in counts.items():
        row_totals[a] += n
        col_totals[b] += n

    valid = sum(counts.values())

    cells = []

    for a in sorted(row_totals):
        for b in sorted(col_totals):
            n = counts[(a, b)]

            cells.append({
                "row": a,
                "column": b,
                "count": n,
                "row_ratio": ratio(n, row_totals[a]),
                "column_ratio": ratio(n, col_totals[b]),
                "total_ratio": ratio(n, valid)
            })

    return {
        "row_field": row_field,
        "column_field": column_field,
        "total_n": len(rows),
        "valid_pair_n": valid,
        "excluded_n": len(rows) - valid,
        "row_totals": dict(row_totals),
        "column_totals": dict(col_totals),
        "cells": cells
    }

def positive_rate(rows, field, positive_options):
    f = frequency(rows, field)
    selected = set(positive_options)

    positive_n = sum(
        x["count"]
        for x in f["distribution"]
        if x["option"] in selected
    )

    return {
        "field": field,
        "positive_options": sorted(selected),
        "positive_n": positive_n,
        "valid_n": f["valid_n"],
        "missing_n": f["missing_n"],
        "rate": ratio(positive_n, f["valid_n"])
    }

def satisfaction(rows, field, lower, upper, threshold):
    if not lower <= threshold <= upper or lower >= upper:
        raise ValueError("Invalid satisfaction scale.")

    result = describe(rows, field, lower, upper)
    values = []

    for row in rows:
        x = number(row.get(field))
        if x is not None and lower <= x <= upper:
            values.append(x)

    high_n = sum(x >= threshold for x in values)

    result.update({
        "scale_min": lower,
        "scale_max": upper,
        "high_threshold": threshold,
        "high_n": high_n,
        "high_ratio": ratio(high_n, len(values))
    })

    return result

def importance_performance(rows, pairs, lower, upper):
    if lower >= upper:
        raise ValueError("Invalid scale.")

    results = []

    for pair in pairs:
        importance = []
        performance = []

        for row in rows:
            a = number(row.get(pair["importance"]))
            b = number(row.get(pair["performance"]))

            if (
                a is not None and b is not None
                and lower <= a <= upper
                and lower <= b <= upper
            ):
                importance.append(a)
                performance.append(b)

        n = len(importance)

        a_mean = statistics.mean(importance) if n else None
        b_mean = statistics.mean(performance) if n else None

        results.append({
            "attribute": pair["attribute"],
            "importance_field": pair["importance"],
            "performance_field": pair["performance"],
            "total_n": len(rows),
            "valid_pair_n": n,
            "excluded_n": len(rows) - n,
            "importance_mean": a_mean,
            "performance_mean": b_mean,
            "gap": a_mean - b_mean if n else None
        })

    return {
        "scale_min": lower,
        "scale_max": upper,
        "cutoff": (lower + upper) / 2,
        "cutoff_method": "scale_midpoint",
        "attributes": results
    }
