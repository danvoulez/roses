from __future__ import annotations

import fnmatch
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import Config


SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3, "critical": 4}


@dataclass
class Drift:
    kind: str
    severity: str
    file: str
    reason: str
    rule_id: str
    topic: str
    line: int | None = None
    excerpt: str | None = None

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "kind": self.kind,
            "severity": self.severity,
            "file": self.file,
            "reason": self.reason,
            "rule_id": self.rule_id,
            "suggested_ad": self.topic,
        }
        if self.line is not None:
            payload["line"] = self.line
        if self.excerpt:
            payload["excerpt"] = self.excerpt
        return payload


def scan_paths(root: Path | str, paths: list[Path], config: Config) -> list[Drift]:
    root = Path(root)
    drifts: list[Drift] = []
    for path in paths:
        path = Path(path)
        if not path.exists() or path.is_dir():
            continue
        relative = _relative(root, path)
        content = _read_text(path)
        if content is None:
            continue
        drifts.extend(_scan_one(relative, content, config))
    return drifts


def scan_diff(root: Path | str, config: Config, cached: bool = False) -> list[Drift]:
    root = Path(root)
    command = ["git", "diff", "--unified=0", "--no-color", "--diff-filter=ACMRTUXB"]
    if cached:
        command.insert(2, "--cached")
    result = subprocess.run(command, cwd=root, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        return []
    return _scan_diff_text(result.stdout, config)


def highest_severity(drifts: list[Drift]) -> str | None:
    if not drifts:
        return None
    return max((drift.severity for drift in drifts), key=lambda value: SEVERITY_ORDER.get(value, 0))


def has_high_or_worse(drifts: list[Drift]) -> bool:
    return any(SEVERITY_ORDER.get(drift.severity, 0) >= SEVERITY_ORDER["high"] for drift in drifts)


def _scan_one(relative: str, content: str, config: Config) -> list[Drift]:
    lower_path = relative.lower()
    lower_content = content.lower()
    drifts: list[Drift] = []
    for rule in config.drift_rules:
        path_terms = [str(term).lower() for term in rule.get("path_contains", [])]
        content_terms = [str(term).lower() for term in rule.get("content_contains", [])]
        if path_terms and not any(term in lower_path for term in path_terms):
            continue
        if content_terms and not all(term in lower_content for term in content_terms):
            continue
        severity = _with_critical_path_bump(str(rule.get("severity", "medium")), relative, config)
        line, excerpt = _first_matching_line(content, content_terms)
        drifts.append(
            Drift(
                kind=str(rule.get("kind", "canon_drift")),
                severity=severity,
                file=relative,
                reason=str(rule.get("reason", "content appears to drift from canon authority")),
                rule_id=str(rule.get("id", "custom_rule")),
                topic=str(rule.get("topic", rule.get("kind", "canon"))),
                line=line,
                excerpt=excerpt,
            )
        )

    danger_words = [word.lower() for word in config.danger_words]
    matched_words = [word for word in danger_words if _contains_word_or_phrase(lower_content, word)]
    if matched_words:
        severity = _with_critical_path_bump("medium", relative, config)
        line, excerpt = _first_matching_line(content, matched_words)
        drifts.append(
            Drift(
                kind="authority_drift",
                severity=severity,
                file=relative,
                reason=f"authority language used without an obvious canon source: {', '.join(matched_words[:4])}",
                rule_id="danger_words",
                topic="llm-prose",
                line=line,
                excerpt=excerpt,
            )
        )
    return drifts


def _scan_diff_text(diff: str, config: Config) -> list[Drift]:
    drifts: list[Drift] = []
    current_file = ""
    current_line: int | None = None
    added: list[tuple[int, str]] = []

    def flush() -> None:
        nonlocal added
        if current_file and added:
            drifts.extend(_scan_added_lines(current_file, added, config))
        added = []

    for line in diff.splitlines():
        if line.startswith("diff --git "):
            flush()
            current_file = ""
            current_line = None
            continue
        if line.startswith("+++ "):
            path = line[4:].strip()
            current_file = "" if path == "/dev/null" else path.removeprefix("b/")
            continue
        if line.startswith("@@ "):
            match = re.search(r"\+(\d+)", line)
            current_line = int(match.group(1)) if match else None
            continue
        if current_line is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            added.append((current_line, line[1:]))
            current_line += 1
            continue
        if line.startswith("-") and not line.startswith("---"):
            continue
        if line.startswith(" "):
            current_line += 1
    flush()
    return drifts


def _scan_added_lines(relative: str, added: list[tuple[int, str]], config: Config) -> list[Drift]:
    lower_path = relative.lower()
    content = "\n".join(line for _, line in added)
    lower_content = content.lower()
    drifts: list[Drift] = []
    for rule in config.drift_rules:
        path_terms = [str(term).lower() for term in rule.get("path_contains", [])]
        content_terms = [str(term).lower() for term in rule.get("content_contains", [])]
        if path_terms and not any(term in lower_path for term in path_terms):
            continue
        if content_terms and not all(term in lower_content for term in content_terms):
            continue
        severity = _with_critical_path_bump(str(rule.get("severity", "medium")), relative, config)
        line, excerpt = _first_matching_added_line(added, content_terms)
        drifts.append(
            Drift(
                kind=str(rule.get("kind", "canon_drift")),
                severity=severity,
                file=relative,
                reason=str(rule.get("reason", "content appears to drift from canon authority")),
                rule_id=str(rule.get("id", "custom_rule")),
                topic=str(rule.get("topic", rule.get("kind", "canon"))),
                line=line,
                excerpt=excerpt,
            )
        )

    danger_words = [word.lower() for word in config.danger_words]
    matched_words = [word for word in danger_words if _contains_word_or_phrase(lower_content, word)]
    if matched_words:
        severity = _with_critical_path_bump("medium", relative, config)
        line, excerpt = _first_matching_added_line(added, matched_words)
        drifts.append(
            Drift(
                kind="authority_drift",
                severity=severity,
                file=relative,
                reason=f"authority language used without an obvious canon source: {', '.join(matched_words[:4])}",
                rule_id="danger_words",
                topic="llm-prose",
                line=line,
                excerpt=excerpt,
            )
        )
    return drifts


def _with_critical_path_bump(severity: str, relative: str, config: Config) -> str:
    if SEVERITY_ORDER.get(severity, 0) >= SEVERITY_ORDER["high"]:
        return severity
    if any(fnmatch.fnmatch(relative, pattern) for pattern in config.critical_paths):
        return "high"
    return severity


def _first_matching_line(content: str, terms: list[str]) -> tuple[int | None, str | None]:
    for index, line in enumerate(content.splitlines(), start=1):
        lower_line = line.lower()
        if any(_contains_word_or_phrase(lower_line, term) for term in terms):
            return index, line.strip()[:180]
    return None, None


def _first_matching_added_line(
    added: list[tuple[int, str]], terms: list[str]
) -> tuple[int | None, str | None]:
    for line_number, line in added:
        lower_line = line.lower()
        if any(_contains_word_or_phrase(lower_line, term) for term in terms):
            return line_number, line.strip()[:180]
    return None, None


def _contains_word_or_phrase(text: str, term: str) -> bool:
    return re.search(rf"(?<![a-z0-9_]){re.escape(term)}(?![a-z0-9_])", text) is not None


def _relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None
