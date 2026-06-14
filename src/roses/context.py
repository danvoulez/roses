from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


CONTEXT_FILENAME = "recent-compressed-context.md"

CONTEXT_HEADER = """# Recent Compressed Context

# RECENT COMPRESSED CONTEXT
This is not authority.
This is a navigation aid.
Reload canon before protocol decisions.

status:
  authority: false
  use_as: navigation
  requires_regrounding: true

"""

COMPRESSED_TRIGGERS = [
    "context compressed",
    "compressed context",
    "summary",
    "summary handoff",
    "recalled memory",
    "from memory",
    "as established",
]

SENSITIVE_TERMS = [
    "protocol",
    "storage",
    "conformance",
    "provider",
    "receipt",
    "envelope",
    "admission",
    "session",
    "authority",
    "canon",
    "act",
    "registry",
    "model provenance",
    "confirmed_by",
    "confirmation",
]

REQUIRED_BEFORE_EDIT = [
    "identify whether registry is Act-derived projection",
    "confirm no provider config file is source of truth",
    "confirm model provenance != confirmed_by",
    "reload governing canon sources",
    "ghost any unknowns before editing protocol boundaries",
]


@dataclass
class ContextEmergency:
    triggered: bool
    kind: str
    severity: str
    reasons: list[str]
    task: str
    suggested_ad: str
    required_before_edit: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "triggered": self.triggered,
            "kind": self.kind,
            "severity": self.severity,
            "reasons": self.reasons,
            "task": self.task,
            "suggested_ad": self.suggested_ad,
            "required_before_edit": self.required_before_edit,
        }


def context_path(root: Path | str) -> Path:
    return Path(root) / ".roses" / CONTEXT_FILENAME


def write_context(root: Path | str, body: str) -> Path:
    path = context_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(CONTEXT_HEADER + body.strip() + "\n", encoding="utf-8")
    return path


def read_context(root: Path | str) -> str:
    path = context_path(root)
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def evaluate_context(root: Path | str, task: str = "") -> ContextEmergency:
    context = read_context(root)
    haystack = f"{task}\n{context}".lower()
    reasons: list[str] = []

    if any(trigger in haystack for trigger in COMPRESSED_TRIGGERS):
        reasons.append("compressed context language detected")
    if "as established" in haystack and not _has_source_marker(haystack):
        reasons.append("prior canon referenced without source")
    if task and _has_sensitive_terms(task):
        reasons.append(_sensitive_task_reason(task))
    if context and _has_sensitive_terms(context):
        reasons.append("recent context mentions sensitive authority area")

    triggered = bool(reasons)
    suggested_ad = "config" if "provider" in haystack or "registry" in haystack else "compressed-context"
    return ContextEmergency(
        triggered=triggered,
        kind="memory_drift",
        severity="high" if triggered else "low",
        reasons=_dedupe(reasons),
        task=task,
        suggested_ad=suggested_ad,
        required_before_edit=REQUIRED_BEFORE_EDIT if triggered else [],
    )


def render_emergency(emergency: ContextEmergency) -> str:
    detail_lines = []
    if emergency.reasons:
        detail_lines.extend(["", "Detected:", *[f"- {reason}" for reason in emergency.reasons]])
    if emergency.required_before_edit:
        detail_lines.extend(["", "Required before edit:", *[f"- {item}" for item in emergency.required_before_edit[:3]]])
    detail_lines.append("")
    detail_lines.append(f"Suggested ad: {emergency.suggested_ad.upper().replace('-', ' ')}")

    lines = [
        "━━━━━━━━━━━━ 🚨 COMPRESSED CONTEXT EMERGENCY ━━━━━━━━━━━━",
        "You are operating from compressed memory.",
        "",
        "Compressed memory is useful for continuity.",
        "It is not authority.",
        "",
        "Before changing protocol-critical code:",
        "1. reload canon,",
        "2. identify governing sources,",
        "3. run vectors/tests,",
        "4. ghost unknowns.",
        "",
        "Allowed next actions:",
        "- read canon",
        "- run conformance",
        "- create CANON_CHECK",
        "- ask human",
        "",
        "Blocked:",
        "- invent rule",
        "- claim official",
        "- edit protocol boundary",
        *detail_lines,
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    ]
    return "\n".join(lines)


def _has_source_marker(text: str) -> bool:
    markers = ["canon:", "source:", "receipt:", "hash:", "vector:", "docs/"]
    return any(marker in text for marker in markers)


def _has_sensitive_terms(text: str) -> bool:
    lower = text.lower()
    return any(term in lower for term in SENSITIVE_TERMS)


def _sensitive_task_reason(task: str) -> str:
    lower = task.lower()
    if "provider" in lower or "session" in lower:
        return "task touches provider/session authority"
    return "task touches sensitive authority area"


def _dedupe(values: list[str]) -> list[str]:
    seen = set()
    deduped = []
    for value in values:
        if value not in seen:
            seen.add(value)
            deduped.append(value)
    return deduped
