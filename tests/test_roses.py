import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from roses.ads import DEFAULT_ADS, render_ad, write_default_ads
from roses.config import Config, load_config
from roses.context import context_path, evaluate_context, write_context
from roses.ledger import add_drift, list_drifts
from roses.scanner import scan_diff, scan_paths


class ConfigTests(unittest.TestCase):
    def test_init_config_can_be_loaded(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / ".roses.yml"
            config_path.write_text(
                "\n".join(
                    [
                        "version: 0",
                        "project:",
                        "  name: lab",
                        "canon:",
                        "  sources:",
                        "    - CANON.md",
                        "tone:",
                        "  preset: feral",
                        "  emoji: true",
                        "  profanity: false",
                    ]
                ),
                encoding="utf-8",
            )

            config = load_config(root)

            self.assertEqual(config.project_name, "lab")
            self.assertEqual(config.canon_sources, ["CANON.md"])
            self.assertEqual(config.tone_preset, "feral")


class ScannerTests(unittest.TestCase):
    def test_scan_detects_config_drift_from_path_and_content(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "crates/providers/src/config.rs"
            target.parent.mkdir(parents=True)
            target.write_text("pub fn save_default_registry() {}\n", encoding="utf-8")

            drifts = scan_paths(
                root,
                [target],
                Config(project_name="lab", critical_paths=["crates/providers/**"]),
            )

            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].kind, "config_drift")
            self.assertEqual(drifts[0].severity, "high")
            self.assertEqual(drifts[0].file, "crates/providers/src/config.rs")

    def test_scan_detects_danger_word_authority_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "docs/claim.md"
            target.parent.mkdir(parents=True)
            target.write_text("This is the official verified truth.\n", encoding="utf-8")

            drifts = scan_paths(root, [target], Config(project_name="lab"))

            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].kind, "authority_drift")
            self.assertEqual(drifts[0].severity, "medium")

    def test_scan_uses_project_local_drift_rules(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".roses.yml").write_text(
                "\n".join(
                    [
                        "version: 0",
                        "drift_rules:",
                        "  - id: memory_guess",
                        "    kind: memory_drift",
                        "    topic: canon",
                        "    severity: high",
                        "    path_contains:",
                        "      - notes",
                        "    content_contains:",
                        "      - remembered canon",
                    ]
                ),
                encoding="utf-8",
            )
            target = root / "notes.md"
            target.write_text("I used remembered canon instead of loading it.\n", encoding="utf-8")

            drifts = scan_paths(root, [target], load_config(root))

            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule_id, "memory_guess")
            self.assertEqual(drifts[0].kind, "memory_drift")

    def test_scan_reports_multiple_drifts_for_one_file(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "providers" / "config.py"
            target.parent.mkdir(parents=True)
            target.write_text(
                "save default registry\nThis is the official verified truth.\n",
                encoding="utf-8",
            )

            drifts = scan_paths(root, [target], Config(project_name="lab"))
            kinds = [drift.kind for drift in drifts]

            self.assertEqual(kinds, ["config_drift", "authority_drift"])

    def test_danger_words_use_word_boundaries(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "docs" / "claim.md"
            target.parent.mkdir(parents=True)
            target.write_text("The implementation is incomplete but harmless.\n", encoding="utf-8")

            drifts = scan_paths(root, [target], Config(project_name="lab"))

            self.assertEqual(drifts, [])

    def test_diff_scan_ignores_unchanged_danger_words_in_modified_file(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
            target = root / "docs.md"
            target.write_text("This old line says truth.\n", encoding="utf-8")
            subprocess.run(["git", "add", "docs.md"], cwd=root, check=True, capture_output=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.email=roses@example.test",
                    "-c",
                    "user.name=Roses Test",
                    "commit",
                    "-m",
                    "seed",
                ],
                cwd=root,
                check=True,
                capture_output=True,
            )
            target.write_text(
                "This old line says truth.\nA safe new line.\n",
                encoding="utf-8",
            )

            drifts = scan_diff(root, Config(project_name="lab"))

            self.assertEqual(drifts, [])


class LedgerTests(unittest.TestCase):
    def test_add_and_list_drift_uses_json_document_not_jsonl_ledger(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            drift = add_drift(
                root,
                kind="config_drift",
                file="src/config.rs",
                note="Registry was treated as durable truth",
                severity="high",
                project="lab",
            )
            drifts = list_drifts(root)

            self.assertEqual(drift["kind"], "config_drift")
            self.assertEqual(drifts[0]["summary"], "Registry was treated as durable truth")
            self.assertTrue((root / ".roses" / "drift-ledger.json").exists())
            self.assertFalse((root / ".roses" / "drift-ledger.jsonl").exists())


class AdsTests(unittest.TestCase):
    def test_default_topics_have_meaningful_rotation_depth(self):
        for topic, ads in DEFAULT_ADS.items():
            with self.subTest(topic=topic):
                self.assertGreaterEqual(len(ads), 3)

    def test_render_ad_rotates_visual_signals_as_well_as_copy(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            first = render_ad("canon", Config(project_name="lab"), root)
            second = render_ad("canon", Config(project_name="lab"), root)

            self.assertNotEqual(first.splitlines()[0], second.splitlines()[0])

    def test_render_ad_avoids_recent_titles_until_pack_is_exhausted(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            with patch("roses.ads.random.choice", side_effect=lambda candidates: candidates[0]):
                headers = [render_ad("canon", Config(project_name="lab"), root).splitlines()[0] for _ in range(3)]
            titles = [
                next(ad["title"] for ad in DEFAULT_ADS["canon"] if ad["title"] in header)
                for header in headers
            ]

            self.assertEqual(len(set(titles)), 3)

    def test_default_template_source_writes_full_json_packs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            write_default_ads(root)

            canon_pack = json.loads((root / ".roses" / "ads" / "canon.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(canon_pack), 3)
            self.assertIn("body", canon_pack[0])


class ContextTests(unittest.TestCase):
    def test_write_context_stores_non_authority_caveat(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            path = write_context(
                root,
                "Last known task: continue provider adapter D\nRecent drifts: providers.json became authority\n",
            )
            text = path.read_text(encoding="utf-8")

            self.assertEqual(path, context_path(root))
            self.assertIn("This is not authority.", text)
            self.assertIn("use_as: navigation", text)
            self.assertIn("requires_regrounding: true", text)
            self.assertIn("continue provider adapter D", text)

    def test_evaluate_context_detects_compressed_sensitive_provider_task(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_context(
                root,
                "\n".join(
                    [
                        "Recent summary mentions provider registry drift.",
                        "Resolution: registry file is projection/cache.",
                        "As established, model provenance differs from confirmed_by.",
                    ]
                ),
            )

            emergency = evaluate_context(root, task="continue provider adapter D")

            self.assertTrue(emergency.triggered)
            self.assertEqual(emergency.kind, "memory_drift")
            self.assertIn("compressed context language detected", emergency.reasons)
            self.assertIn("task touches provider/session authority", emergency.reasons)
            self.assertEqual(emergency.suggested_ad, "config")


class CliTests(unittest.TestCase):
    def test_enter_json_reports_repo_law_and_signal_without_actgraph_dependency(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# Repo law\n", encoding="utf-8")
            (root / "CLAUDE.md").write_text("# Claude adapter\n", encoding="utf-8")
            (root / ".roses.yml").write_text(
                "\n".join(
                    [
                        "version: 1",
                        "project:",
                        "  name: portable-repo",
                        "drift_rules:",
                        "  - id: source_of_truth",
                        "    kind: storage_drift",
                        "    topic: storage",
                        "    severity: high",
                        "    content_contains:",
                        "      - source of truth",
                    ]
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "-m", "roses", "enter", "--json"],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
                text=True,
                capture_output=True,
                check=False,
            )

            payload = json.loads(result.stdout)
            roses = payload["roses"]
            self.assertEqual(result.returncode, 0)
            self.assertEqual(roses["repo"], "portable-repo")
            self.assertEqual(roses["agents_md"], "loaded")
            self.assertEqual(roses["claude_md"], "loaded")
            self.assertEqual(roses["config"], ".roses.yml")
            self.assertEqual(roses["risks_armed"], 2)
            self.assertEqual(roses["mode"], "warn+block")
            self.assertTrue(roses["signal"])

    def test_enter_json_reports_missing_law_files_without_crashing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            result = subprocess.run(
                [sys.executable, "-m", "roses", "enter", "--json"],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
                text=True,
                capture_output=True,
                check=False,
            )

            payload = json.loads(result.stdout)
            roses = payload["roses"]
            self.assertEqual(result.returncode, 0)
            self.assertEqual(roses["agents_md"], "missing")
            self.assertEqual(roses["claude_md"], "missing")
            self.assertEqual(roses["config"], "default")
            self.assertGreaterEqual(roses["risks_armed"], 1)
            self.assertTrue(roses["signal"])

    def test_enter_prints_actgraph_session_banner(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# Lab law\n```roses\nversion: 1\n```\n", encoding="utf-8")
            ring_dir = root / ".actgraph" / "ide"
            ring_dir.mkdir(parents=True)
            ring_dir.joinpath("session.json").write_text(
                json.dumps(
                    {
                        "passport": "act:" + "a" * 64,
                        "supervisor": "act:" + "b" * 64,
                        "visa": "act:" + "c" * 64,
                        "run_id": "run:2026-06-14:ide-codex:120000",
                        "run_act": "act:" + "d" * 64,
                        "expires_at": "2026-06-15T12:00:00Z",
                    }
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "-m", "roses", "enter"],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0)
            self.assertIn("Roses Protocol active", result.stdout)
            self.assertIn("speaks_as: act:aaaaaaaaaaaa", result.stdout)
            self.assertIn("law: AGENTS.md loaded", result.stdout)

    def test_install_alias_installs_git_hook(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git" / "hooks").mkdir(parents=True)

            result = subprocess.run(
                [sys.executable, "-m", "roses", "install", "git"],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0)
            self.assertTrue((root / ".git" / "hooks" / "pre-commit").exists())

    def test_check_ci_fails_on_high_severity_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "providers" / "config.py"
            target.parent.mkdir(parents=True)
            target.write_text("save default registry\n", encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "roses",
                    "check",
                    "--ci",
                    "--path",
                    str(target),
                    "--json",
                ],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
                text=True,
                capture_output=True,
                check=False,
            )

            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["drifts"][0]["kind"], "config_drift")

    def test_lock_fails_fast_without_tty_or_answer(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "roses",
                    "lock",
                    "--area",
                    "conformance",
                ],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
                text=True,
                input="",
                capture_output=True,
                timeout=2,
                check=False,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("non-interactive lock requires --answer or --ci", result.stderr)

    def test_install_hooks_refuses_existing_hook_without_force(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            hook = root / ".git" / "hooks" / "pre-commit"
            hook.parent.mkdir(parents=True)
            hook.write_text("#!/bin/sh\necho existing\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "-m", "roses", "install-hooks"],
                cwd=root,
                env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")},
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("already exists", result.stderr)
            self.assertEqual(hook.read_text(encoding="utf-8"), "#!/bin/sh\necho existing\n")

    def test_install_hooks_force_backs_up_and_remove_restores(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            hook = root / ".git" / "hooks" / "pre-commit"
            hook.parent.mkdir(parents=True)
            hook.write_text("#!/bin/sh\necho existing\n", encoding="utf-8")
            env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")}

            install = subprocess.run(
                [sys.executable, "-m", "roses", "install-hooks", "--force"],
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            remove = subprocess.run(
                [sys.executable, "-m", "roses", "install-hooks", "--remove"],
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(install.returncode, 0)
            self.assertIn("roses check --ci --diff --cached", install.stdout)
            self.assertEqual(remove.returncode, 0)
            self.assertEqual(hook.read_text(encoding="utf-8"), "#!/bin/sh\necho existing\n")

    def test_context_write_show_and_check_records_memory_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")}

            write = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "roses",
                    "context",
                    "write",
                    "--from-stdin",
                ],
                cwd=root,
                env=env,
                text=True,
                input="Summary handoff: provider registry drift from memory.\n",
                capture_output=True,
                check=False,
            )
            show = subprocess.run(
                [sys.executable, "-m", "roses", "context", "show"],
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            check = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "roses",
                    "context",
                    "check",
                    "--task",
                    "continue provider adapter D",
                    "--ci",
                    "--json",
                ],
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            payload = json.loads(check.stdout)
            drifts = list_drifts(root)

            self.assertEqual(write.returncode, 0)
            self.assertIn("This is not authority.", show.stdout)
            self.assertEqual(check.returncode, 1)
            self.assertEqual(payload["status"], "failed")
            self.assertEqual(payload["kind"], "memory_drift")
            self.assertEqual(drifts[0]["kind"], "memory_drift")

    def test_context_emergency_prints_airbag_message(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[1] / "src")}
            write_context(root, "context compressed; as established provider registry drift\n")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "roses",
                    "context",
                    "emergency",
                    "--task",
                    "continue provider adapter D",
                    "--no-record",
                ],
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0)
            self.assertIn("COMPRESSED CONTEXT EMERGENCY", result.stdout)
            self.assertIn("Compressed memory is useful for continuity.", result.stdout)
            self.assertIn("Blocked:", result.stdout)


if __name__ == "__main__":
    unittest.main()
