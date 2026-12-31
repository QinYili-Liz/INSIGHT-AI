import json
import tomllib
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def config():
    path = ROOT / ".streamlit" / "secrets.toml"
    c = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    base = c["DIFY_API_BASE_URL"].rstrip("/")
    key = c["DIFY_API_KEY"].strip()
    if not base.startswith("https://"):
        raise ValueError("Dify API requires HTTPS.")
    if not key:
        raise ValueError("API Key is missing.")
    return base, key

def get_schema():
    path = ROOT / "data" / "dify_api_schema.json"
    return json.loads(path.read_text(encoding="utf-8"))

def get_fields():
    fields = []
    for item in get_schema().get("user_input_form", []):
        for kind, spec in item.items():
            if isinstance(spec, dict) and spec.get("variable"):
                fields.append(dict(spec, field_type=kind))
    if not fields:
        raise ValueError("No workflow input fields found.")
    return fields

def validate_inputs(inputs):
    errors = []
    fields = get_fields()
    allowed = {f["variable"] for f in fields}
    for key in inputs:
        if key not in allowed:
            errors.append("Unknown field: " + key)
    for f in fields:
        key = f["variable"]
        value = inputs.get(key)
        label = f.get("label", key)
        if f.get("required") and (
            value is None or
            isinstance(value, str) and not value.strip()
        ):
            errors.append("Required: " + label)
        limit = f.get("max_length")
        if isinstance(value, str) and limit and len(value) > limit:
            errors.append(f"{label}: {len(value)}/{limit} characters")
    if errors:
        raise ValueError("\n".join(errors))

def run_workflow(inputs, on_event=None):
    validate_inputs(inputs)
    base, key = config()
    payload = {
        "inputs": inputs,
        "response_mode": "streaming",
        "user": "insight-ai-local-owner"
    }
    request = urllib.request.Request(
        base + "/workflows/run",
        data=json.dumps(
            payload, ensure_ascii=False
        ).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "text/event-stream"
        },
        method="POST"
    )
    run_id = None

    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            for raw in response:
                line = raw.decode("utf-8").strip()
                if not line.startswith("data:"):
                    continue
                body = line[5:].strip()
                if not body or body == "[DONE]":
                    continue

                event = json.loads(body)
                if not isinstance(event, dict):
                    continue

                kind = event.get("event")
                data = event.get("data") or {}
                run_id = event.get("workflow_run_id") or run_id

                if on_event:
                    on_event({
                        "event": kind,
                        "run_id": run_id,
                        "title": data.get("title", ""),
                        "status": data.get("status", ""),
                        "node_type": data.get("node_type", "")
                    })

                if kind == "error":
                    raise RuntimeError(
                        "Dify workflow stream returned an error."
                    )

                if kind == "workflow_finished":
                    return {
                        "workflow_run_id": run_id or data.get("id"),
                        "status": data.get("status", "unknown"),
                        "outputs": data.get("outputs") or {},
                        "elapsed_time": data.get("elapsed_time"),
                        "total_tokens": data.get("total_tokens"),
                        "error": data.get("error")
                    }

    except urllib.error.HTTPError as e:
        raise RuntimeError(
            f"Dify HTTP error: {e.code}. "
            "Check API credentials, inputs and service status."
        ) from None

    except (TimeoutError, urllib.error.URLError):
        raise RuntimeError(
            "Network interrupted or timed out. "
            "Remote execution may still be running. "
            "Check Dify logs before retrying."
        ) from None

    raise RuntimeError(
        "Stream ended without workflow_finished. "
        "Check Dify logs before retrying."
    )
