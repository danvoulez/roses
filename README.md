# terminal_ad_engine

`roses` is a small CLI and hook engine for rotating terminal ads, drift scanning, and local drift ledgers.

```sh
python3 -m roses init --canon ./CANON.md --tone feral --strictness medium
python3 -m roses ad --topic conformance
python3 -m roses scan --path docs/claim.md
python3 -m roses check --ci --diff --json
python3 -m roses drift add --kind config_drift --file crates/providers/src/lib.rs --note "Provider registry became durable config"
python3 -m roses lock --area conformance
python3 -m roses install-hooks
printf "Summary handoff: provider registry drift from memory." | python3 -m roses context write --from-stdin
python3 -m roses context check --task "continue provider adapter D"
```

For local development:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
python3 -m pytest
PYTHONPATH=src python3 -m roses --help
```

Install editable:

```sh
python3 -m pip install -e .
roses --help
```

The MVP stores project state in `.roses/` and config in `.roses.yml`.

## v0.1.1 cleanup

- `roses lock` fails fast in non-interactive shells unless `--answer` or `--ci` is supplied.
- `roses scan` can report multiple drift classes from the same file.
- Danger-word scanning uses word boundaries, so `incomplete` no longer trips `complete`.
- Default ad packs have at least three variants per topic.
- `install-hooks` refuses to overwrite existing hooks unless `--force` is passed, backs up replaced hooks, and supports `--remove`.
- Tests support editable installs, `PYTHONPATH=src`, and bare `pytest` from the project root.

## v0.2.0 compressed context emergency

`compressed_context_emergency` adds an airbag for long agent sessions and summary handoffs.

```sh
roses context write --from-stdin
roses context show
roses context emergency --task "continue provider adapter D"
roses context check --task "continue provider adapter D" --ci --json
roses lock --area compressed-context
```

Stored context lives at `.roses/recent-compressed-context.md` and is always marked:

```yaml
status:
  authority: false
  use_as: navigation
  requires_regrounding: true
```

Slogan: compressed context is not canon.
