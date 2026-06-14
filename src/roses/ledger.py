from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def ledger_path(root: Path | str) -> Path:
    return Path(root) / ".roses" / "drift-ledger.json"


def legacy_ledger_path(root: Path | str) -> Path:
    return Path(root) / ".roses" / "drift-ledger.jsonl"


def add_drift(
    root: Path | str,
    *,
    kind: str,
    file: str,
    note: str,
    severity: str = "medium",
    project: str = "unknown-project",
    detected_by: str = "roses",
    status: str = "open",
) -> dict[str, str]:
    path = ledger_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "id": f"drift_{datetime.now(timezone.utc).strftime('%Y_%m_%d')}_{uuid4().hex[:8]}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "severity": severity,
        "project": project,
        "file": file,
        "detected_by": detected_by,
        "summary": note,
        "status": status,
    }
    events = list_drifts(root)
    events.append(event)
    path.write_text(json.dumps(events, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return event


def list_drifts(root: Path | str) -> list[dict[str, object]]:
    path = ledger_path(root)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    legacy_path = legacy_ledger_path(root)
    if not legacy_path.exists():
        return []
    events = []
    for line in legacy_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        events.append(json.loads(line))
    return events
