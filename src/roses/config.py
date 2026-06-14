from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_DANGER_WORDS = [
    "canonical",
    "official",
    "verified",
    "publication-grade",
    "conformant",
    "truth",
    "receipt",
    "evidence",
    "final",
    "complete",
    "authority",
]


DEFAULT_DRIFT_RULES = [
    {
        "id": "config_cosplay",
        "kind": "config_drift",
        "topic": "config",
        "severity": "high",
        "path_contains": ["config", "settings", "providers"],
        "content_contains": ["save", "registry", "default"],
        "reason": "durable config appears to change project behavior",
    },
    {
        "id": "conformance_greenwash",
        "kind": "conformance_drift",
        "topic": "conformance",
        "severity": "high",
        "path_contains": ["conformance", "tests"],
        "content_contains": ["conformant", "verified", "green"],
        "reason": "local green state is being treated as protocol conformance",
    },
    {
        "id": "provider_runtime_takeover",
        "kind": "provider_drift",
        "topic": "provider",
        "severity": "medium",
        "path_contains": ["provider", "sdk"],
        "content_contains": ["session", "memory", "runtime", "authority"],
        "reason": "provider vocabulary appears to define runtime authority",
    },
    {
        "id": "storage_truth_leak",
        "kind": "storage_drift",
        "topic": "storage",
        "severity": "medium",
        "path_contains": ["cache", "outbox", "registry", "store", "storage"],
        "content_contains": ["truth", "source", "canonical", "authority"],
        "reason": "storage/projection appears to act as source of truth",
    },
]


@dataclass
class Config:
    project_name: str = "unknown-project"
    canon_sources: list[str] = field(default_factory=list)
    tone_preset: str = "calm"
    emoji: bool = True
    profanity: bool = False
    strictness_default: str = "medium"
    critical_paths: list[str] = field(default_factory=list)
    danger_words: list[str] = field(default_factory=lambda: list(DEFAULT_DANGER_WORDS))
    drift_rules: list[dict[str, Any]] = field(default_factory=lambda: list(DEFAULT_DRIFT_RULES))


def default_config_text(project_name: str, canon_sources: list[str], tone: str, strictness: str) -> str:
    canon_block = "\n".join(f"    - {source}" for source in canon_sources) or "    - CANON.md"
    words = "\n".join(f"  - {word}" for word in DEFAULT_DANGER_WORDS)
    return f"""version: 0

project:
  name: {project_name}

canon:
  sources:
{canon_block}

tone:
  preset: {tone}
  emoji: true
  profanity: false

strictness:
  default: {strictness}
  critical_paths:
    - schemas/**
    - conformance/**
    - docs/**

danger_words:
{words}

hooks:
  pre_task: true
  pre_commit: true
  ci: true
"""


def load_config(root: Path | str = ".") -> Config:
    root = Path(root)
    config_path = root / ".roses.yml"
    if not config_path.exists():
        return Config(project_name=root.name or "unknown-project")

    parsed = _parse_simple_yaml(config_path.read_text(encoding="utf-8"))
    config = Config()
    config.project_name = _dig(parsed, ["project", "name"], config.project_name)
    config.canon_sources = list(_dig(parsed, ["canon", "sources"], config.canon_sources))
    config.tone_preset = _dig(parsed, ["tone", "preset"], config.tone_preset)
    config.emoji = bool(_dig(parsed, ["tone", "emoji"], config.emoji))
    config.profanity = bool(_dig(parsed, ["tone", "profanity"], config.profanity))
    config.strictness_default = _dig(parsed, ["strictness", "default"], config.strictness_default)
    config.critical_paths = list(_dig(parsed, ["strictness", "critical_paths"], config.critical_paths))
    config.danger_words = list(parsed.get("danger_words") or config.danger_words)
    config.drift_rules = _merge_rules(parsed.get("drift_rules"), config.drift_rules)
    return config


def _merge_rules(value: Any, defaults: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return defaults
    normalized = []
    for item in value:
        if isinstance(item, dict):
            normalized.append(item)
    return normalized or defaults


def _dig(data: dict[str, Any], path: list[str], default: Any) -> Any:
    current: Any = data
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    lines = []
    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        lines.append((indent, raw_line.strip()))
    if not lines:
        return {}
    parsed, _ = _parse_block(lines, 0, lines[0][0])
    return parsed if isinstance(parsed, dict) else {}


def _parse_block(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[Any, int]:
    is_list = index < len(lines) and lines[index][0] == indent and lines[index][1].startswith("- ")
    container: Any = [] if is_list else {}

    while index < len(lines):
        line_indent, content = lines[index]
        if line_indent < indent:
            break
        if line_indent > indent:
            index += 1
            continue

        if is_list:
            if not content.startswith("- "):
                break
            item_text = content[2:].strip()
            item, index = _parse_list_item(lines, index, line_indent, item_text)
            container.append(item)
            continue

        if content.startswith("- ") or ":" not in content:
            break
        key, value = _split_key_value(content)
        if value:
            container[key] = _parse_scalar(value)
            index += 1
            continue
        if index + 1 < len(lines) and lines[index + 1][0] > line_indent:
            child, index = _parse_block(lines, index + 1, lines[index + 1][0])
            container[key] = child
        else:
            container[key] = {}
            index += 1

    return container, index


def _parse_list_item(
    lines: list[tuple[int, str]], index: int, indent: int, item_text: str
) -> tuple[Any, int]:
    if ":" in item_text:
        key, value = _split_key_value(item_text)
        item: dict[str, Any] = {key: _parse_scalar(value)} if value else {key: {}}
        index += 1
        while index < len(lines) and lines[index][0] > indent:
            child_indent, content = lines[index]
            if content.startswith("- "):
                break
            if ":" not in content:
                index += 1
                continue
            child_key, child_value = _split_key_value(content)
            if child_value:
                item[child_key] = _parse_scalar(child_value)
                index += 1
                continue
            if index + 1 < len(lines) and lines[index + 1][0] > child_indent:
                child, index = _parse_block(lines, index + 1, lines[index + 1][0])
                item[child_key] = child
            else:
                item[child_key] = {}
                index += 1
        return item, index

    item = _parse_scalar(item_text)
    index += 1
    return item, index


def _split_key_value(content: str) -> tuple[str, str]:
    key, value = content.split(":", 1)
    return key.strip(), value.strip()


def _parse_scalar(value: str) -> Any:
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value.isdigit():
        return int(value)
    return value.strip('"').strip("'")
