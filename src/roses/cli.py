from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .ads import render_ad, write_default_ads
from .config import Config, default_config_text, load_config
from .context import evaluate_context, read_context, render_emergency, write_context
from .ledger import add_drift, list_drifts
from .locks import check_answer, prompt
from .scanner import Drift, has_high_or_worse, scan_diff, scan_paths


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path.cwd()
    try:
        return args.func(args, root)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"roses: {exc}", file=sys.stderr)
        return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="roses",
        description="Rotating terminal ads, drift tracking, and epistemic guardrails.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    enter = subcommands.add_parser("enter", help="enter a situated Roses session")
    enter.add_argument("--json", action="store_true", help="emit machine-readable session output")
    enter.set_defaults(func=cmd_enter)

    init = subcommands.add_parser("init", help="create project-local roses config")
    init.add_argument("--canon", action="append", default=[], help="canon source path; may be repeated")
    init.add_argument("--tone", default="feral", help="tone preset")
    init.add_argument("--strictness", default="medium", choices=["soft", "medium", "strict"])
    init.add_argument("--project", default=None, help="project name")
    init.add_argument("--force", action="store_true", help="overwrite .roses.yml")
    init.set_defaults(func=cmd_init)

    ad = subcommands.add_parser("ad", help="print a rotating terminal ad")
    ad.add_argument("--topic", default="canon", help="ad topic")
    ad.set_defaults(func=cmd_ad)

    guard = subcommands.add_parser("guard", help="start a task with a canon ping")
    guard.add_argument("--task", required=True, help="task description")
    guard.add_argument("--json", action="store_true", help="emit machine-readable output")
    guard.set_defaults(func=cmd_guard)

    scan = subcommands.add_parser("scan", help="scan files or git diff for drift")
    add_scan_args(scan)
    scan.set_defaults(func=cmd_scan)

    check = subcommands.add_parser("check", help="scan and return automation-friendly status")
    add_scan_args(check)
    check.add_argument("--ci", action="store_true", help="fail non-interactively on high drift")
    check.set_defaults(func=cmd_check)

    context = subcommands.add_parser("context", help="manage recent compressed context")
    context_subcommands = context.add_subparsers(dest="context_command", required=True)
    context_write = context_subcommands.add_parser("write", help="store recent compressed context as non-authority")
    context_write.add_argument("--from-stdin", action="store_true", help="read context body from stdin")
    context_write.add_argument("--text", default=None, help="context body")
    context_write.set_defaults(func=cmd_context_write)
    context_show = context_subcommands.add_parser("show", help="show recent compressed context")
    context_show.set_defaults(func=cmd_context_show)
    context_emergency = context_subcommands.add_parser("emergency", help="print compressed context emergency")
    context_emergency.add_argument("--task", default="", help="task to evaluate")
    context_emergency.add_argument("--json", action="store_true", help="emit machine-readable output")
    context_emergency.add_argument("--no-record", action="store_true", help="do not record memory_drift in ledger")
    context_emergency.set_defaults(func=cmd_context_emergency)
    context_check = context_subcommands.add_parser("check", help="check task against recent compressed context")
    context_check.add_argument("--task", required=True, help="task to evaluate")
    context_check.add_argument("--ci", action="store_true", help="exit nonzero if emergency is active")
    context_check.add_argument("--json", action="store_true", help="emit machine-readable output")
    context_check.add_argument("--no-record", action="store_true", help="do not record memory_drift in ledger")
    context_check.set_defaults(func=cmd_context_check)

    drift = subcommands.add_parser("drift", help="manage the local drift ledger")
    drift_subcommands = drift.add_subparsers(dest="drift_command", required=True)
    drift_add = drift_subcommands.add_parser("add", help="append a drift event")
    drift_add.add_argument("--kind", required=True)
    drift_add.add_argument("--file", default="")
    drift_add.add_argument("--note", required=True)
    drift_add.add_argument("--severity", default="medium")
    drift_add.set_defaults(func=cmd_drift_add)
    drift_list = drift_subcommands.add_parser("list", help="list drift events")
    drift_list.add_argument("--json", action="store_true")
    drift_list.set_defaults(func=cmd_drift_list)
    drift_export = drift_subcommands.add_parser("export", help="export drift events")
    drift_export.add_argument("--format", default="jsonl", choices=["jsonl", "logline-acts"])
    drift_export.set_defaults(func=cmd_drift_export)

    lock = subcommands.add_parser("lock", help="ask a canon lock question")
    lock.add_argument("--area", default="config")
    lock.add_argument("--answer", default=None)
    lock.add_argument("--ci", action="store_true")
    lock.set_defaults(func=cmd_lock)

    hooks = subcommands.add_parser("install-hooks", help="install git hook shims")
    hooks.add_argument("--force", action="store_true", help="replace an existing pre-commit hook after backing it up")
    hooks.add_argument("--remove", action="store_true", help="remove the roses pre-commit hook and restore backup if present")
    hooks.set_defaults(func=cmd_install_hooks)

    install = subcommands.add_parser("install", help="install provider adapters")
    install.add_argument("target", nargs="?", default="git", choices=["git"], help="adapter to install")
    install.add_argument("--force", action="store_true", help="replace an existing adapter after backing it up")
    install.add_argument("--remove", action="store_true", help="remove the adapter")
    install.set_defaults(func=cmd_install)

    return parser


def add_scan_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--path", action="append", default=[], help="path to scan; may be repeated")
    parser.add_argument("--diff", action="store_true", help="scan git diff")
    parser.add_argument("--cached", action="store_true", help="scan staged git diff")
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    parser.add_argument("--record", action="store_true", help="record detected drift in ledger")


def cmd_init(args: argparse.Namespace, root: Path) -> int:
    config_path = root / ".roses.yml"
    if config_path.exists() and not args.force:
        print(".roses.yml already exists; pass --force to overwrite", file=sys.stderr)
        return 1
    project = args.project or root.name or "unknown-project"
    config_path.write_text(
        default_config_text(project, args.canon, args.tone, args.strictness),
        encoding="utf-8",
    )
    write_default_ads(root)
    print(f"Initialized roses for {project}")
    return 0


def cmd_enter(args: argparse.Namespace, root: Path) -> int:
    payload = enter_payload(root)
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    roses = payload["roses"]
    ring_path = root / ".actgraph" / "ide" / "session.json"
    ring = _load_json(ring_path)

    lines = ["Roses Protocol active", ""]
    if ring:
        lines.extend(
            [
                "papers: open",
                f"speaks_as: {_short_ref(str(ring.get('passport', 'unknown')))}",
                f"supervisor: {_short_ref(str(ring.get('supervisor', 'unknown')))}",
                f"visa: {_short_ref(str(ring.get('visa', 'unknown')))}",
                f"run: {ring.get('run_id', 'unknown')}",
                f"expires: {ring.get('expires_at', 'unknown')}",
            ]
        )
    else:
        lines.extend(
            [
                "papers: missing",
                "speaks_as: unknown",
                "hint: open IDE papers before proposing Acts",
            ]
        )

    lines.extend(
        [
            "",
            f"law: AGENTS.md {roses['agents_md']}",
            f"claude: CLAUDE.md {roses['claude_md']}",
            f"config: {roses['config']}",
            f"risks: {roses['risks_armed']} armed",
            f"templates: {roses['templates']}",
            "",
            str(roses["signal"]),
        ]
    )
    print("\n".join(lines))
    return 0


def enter_payload(root: Path) -> dict[str, object]:
    config = load_config(root)
    write_default_ads(root)
    config_path = root / ".roses.yml"
    return {
        "roses": {
            "repo": config.project_name,
            "agents_md": _file_status(root / "AGENTS.md"),
            "claude_md": _file_status(root / "CLAUDE.md"),
            "config": ".roses.yml" if config_path.exists() else "default",
            "risks_armed": _risk_count(config),
            "mode": _mode(config),
            "templates": (root / ".roses" / "ads").as_posix(),
            "signal": render_ad("canon", config, root),
        }
    }


def cmd_ad(args: argparse.Namespace, root: Path) -> int:
    print(render_ad(args.topic, load_config(root), root))
    return 0


def cmd_guard(args: argparse.Namespace, root: Path) -> int:
    config = load_config(root)
    if args.json:
        print(json.dumps({"status": "ok", "task": args.task, "ad_topic": "canon"}))
    else:
        print(render_ad("canon", config, root))
        print(f"\nTask: {args.task}")
    return 0


def cmd_scan(args: argparse.Namespace, root: Path) -> int:
    config = load_config(root)
    drifts = collect_drifts(args, root, config)
    if args.record:
        record_drifts(root, config, drifts)
    emit_scan_result(drifts, args.json)
    return 0


def cmd_check(args: argparse.Namespace, root: Path) -> int:
    config = load_config(root)
    drifts = collect_drifts(args, root, config)
    if args.record:
        record_drifts(root, config, drifts)
    failed = has_high_or_worse(drifts)
    emit_scan_result(drifts, args.json, failed=failed)
    return 1 if args.ci and failed else 0


def cmd_context_write(args: argparse.Namespace, root: Path) -> int:
    if args.from_stdin:
        body = sys.stdin.read()
    elif args.text is not None:
        body = args.text
    else:
        print("context write requires --from-stdin or --text", file=sys.stderr)
        return 1
    path = write_context(root, body)
    print(f"Wrote {path}")
    return 0


def cmd_context_show(args: argparse.Namespace, root: Path) -> int:
    text = read_context(root)
    if not text:
        print("No recent compressed context found.", file=sys.stderr)
        return 1
    print(text, end="" if text.endswith("\n") else "\n")
    return 0


def cmd_context_emergency(args: argparse.Namespace, root: Path) -> int:
    config = load_config(root)
    emergency = evaluate_context(root, task=args.task)
    if emergency.triggered and not args.no_record:
        record_memory_drift(root, config, emergency)
    if args.json:
        print(json.dumps(_context_payload(emergency, failed=emergency.triggered), indent=2, sort_keys=True))
    else:
        print(render_emergency(emergency))
    return 0


def cmd_context_check(args: argparse.Namespace, root: Path) -> int:
    config = load_config(root)
    emergency = evaluate_context(root, task=args.task)
    failed = emergency.triggered
    if failed and not args.no_record:
        record_memory_drift(root, config, emergency)
    if args.json:
        print(json.dumps(_context_payload(emergency, failed=failed), indent=2, sort_keys=True))
    elif failed:
        print(render_emergency(emergency))
    else:
        print("No compressed context emergency detected.")
    return 1 if args.ci and failed else 0


def cmd_drift_add(args: argparse.Namespace, root: Path) -> int:
    config = load_config(root)
    event = add_drift(
        root,
        kind=args.kind,
        file=args.file,
        note=args.note,
        severity=args.severity,
        project=config.project_name,
        detected_by="human",
    )
    print(json.dumps(event, sort_keys=True))
    return 0


def cmd_drift_list(args: argparse.Namespace, root: Path) -> int:
    events = list_drifts(root)
    if args.json:
        print(json.dumps({"drifts": events}, indent=2, sort_keys=True))
        return 0
    for event in events:
        print(f"{event['id']} {event['severity']} {event['kind']} {event.get('file', '')} :: {event['summary']}")
    return 0


def cmd_drift_export(args: argparse.Namespace, root: Path) -> int:
    events = list_drifts(root)
    if args.format == "jsonl":
        for event in events:
            print(json.dumps(event, sort_keys=True))
        return 0
    for event in events:
        print(json.dumps({"type": "LogLine.Act", "verb": "drift.detected", "payload": event}, sort_keys=True))
    return 0


def cmd_lock(args: argparse.Namespace, root: Path) -> int:
    if args.ci and not args.answer:
        print(json.dumps({"status": "locked", "area": args.area, "reason": "non-interactive lock requires --answer or --ci"}))
        return 1
    if args.answer is None:
        if not sys.stdin.isatty():
            print("non-interactive lock requires --answer or --ci", file=sys.stderr)
            return 1
        print(prompt(args.area))
        args.answer = input().strip()
    if check_answer(args.area, args.answer):
        print("Lock cleared.")
        return 0
    print("Lock held. Read canon, provide source, or create a ghost.", file=sys.stderr)
    return 1


def cmd_install_hooks(args: argparse.Namespace, root: Path) -> int:
    git_dir = root / ".git"
    if not git_dir.exists():
        print("No .git directory found; hooks not installed.", file=sys.stderr)
        return 1
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    pre_commit = hooks_dir / "pre-commit"
    backup = hooks_dir / "pre-commit.roses-backup"
    hook_body = "#!/bin/sh\n# installed by roses\nroses check --ci --diff --cached\n"

    if args.remove:
        if backup.exists():
            pre_commit.write_text(backup.read_text(encoding="utf-8"), encoding="utf-8")
            backup.unlink()
            os.chmod(pre_commit, 0o755)
            print(f"Restored {pre_commit} from {backup.name}")
            return 0
        if pre_commit.exists() and "installed by roses" in pre_commit.read_text(encoding="utf-8"):
            pre_commit.unlink()
            print(f"Removed {pre_commit}")
            return 0
        print("No roses hook or backup found.", file=sys.stderr)
        return 1

    if pre_commit.exists() and "installed by roses" not in pre_commit.read_text(encoding="utf-8"):
        if not args.force:
            print("pre-commit already exists; pass --force to back it up and replace it", file=sys.stderr)
            return 1
        backup.write_text(pre_commit.read_text(encoding="utf-8"), encoding="utf-8")

    pre_commit.write_text(hook_body, encoding="utf-8")
    os.chmod(pre_commit, 0o755)
    print(f"Installed {pre_commit}: roses check --ci --diff --cached")
    return 0


def cmd_install(args: argparse.Namespace, root: Path) -> int:
    if args.target == "git":
        return cmd_install_hooks(args, root)
    print(f"Unknown install target: {args.target}", file=sys.stderr)
    return 1


def collect_drifts(args: argparse.Namespace, root: Path, config: Config) -> list[Drift]:
    paths = [Path(path) if Path(path).is_absolute() else root / path for path in args.path]
    drifts = scan_paths(root, paths, config) if paths else []
    if args.diff or not paths:
        drifts.extend(scan_diff(root, config, cached=args.cached))
    return drifts


def emit_scan_result(drifts: list[Drift], as_json: bool, failed: bool = False) -> None:
    status = "failed" if failed else "ok"
    payload = {"status": status, "drifts": [drift.to_dict() for drift in drifts]}
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    if not drifts:
        print("No drift detected.")
        return
    for drift in drifts:
        location = f"{drift.file}:{drift.line}" if drift.line else drift.file
        print(f"{drift.severity.upper()} {drift.kind} {location}")
        print(f"  {drift.reason}")
        if drift.excerpt:
            print(f"  {drift.excerpt}")


def record_drifts(root: Path, config: Config, drifts: list[Drift]) -> None:
    for drift in drifts:
        add_drift(
            root,
            kind=drift.kind,
            file=drift.file,
            note=drift.reason,
            severity=drift.severity,
            project=config.project_name,
        )


def record_memory_drift(root: Path, config: Config, emergency: object) -> None:
    reasons = ", ".join(emergency.reasons) if emergency.reasons else "compressed context emergency"
    add_drift(
        root,
        kind=emergency.kind,
        file=".roses/recent-compressed-context.md",
        note=reasons,
        severity=emergency.severity,
        project=config.project_name,
    )


def _context_payload(emergency: object, failed: bool) -> dict[str, object]:
    payload = emergency.to_dict()
    payload["status"] = "failed" if failed else "ok"
    return payload


def _load_json(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _short_ref(value: str) -> str:
    if value.startswith("act:") and len(value) >= 16:
        return value[:16]
    return value


def _risk_count(config: Config) -> int:
    danger = 1 if config.danger_words else 0
    return len(config.drift_rules) + danger


def _file_status(path: Path) -> str:
    return "loaded" if path.exists() else "missing"


def _mode(config: Config) -> str:
    return "warn+block" if config.strictness_default in {"medium", "strict"} else "warn"


if __name__ == "__main__":
    raise SystemExit(main())
