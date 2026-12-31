from pathlib import Path
from datetime import datetime, timezone
import json
import uuid

DIRECTORY = (
    Path(__file__).resolve().parents[1]
    / "data" / "quantitative_reports"
)

def save_report(report):
    DIRECTORY.mkdir(parents=True, exist_ok=True)

    report_id = uuid.uuid4().hex

    payload = dict(report)
    payload["report_id"] = report_id
    payload["saved_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    target = DIRECTORY / (report_id + ".json")
    temporary = DIRECTORY / (report_id + ".tmp")

    temporary.write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
            default=str
        ),
        encoding="utf-8"
    )

    temporary.replace(target)
    return payload

def list_reports():
    if not DIRECTORY.exists():
        return []

    results = []

    for path in DIRECTORY.glob("*.json"):
        try:
            item = json.loads(
                path.read_text(encoding="utf-8")
            )
            results.append(item)
        except (ValueError, OSError):
            continue

    return sorted(
        results,
        key=lambda x: x.get("saved_at", ""),
        reverse=True
    )
