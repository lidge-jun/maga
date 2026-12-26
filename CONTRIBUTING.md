# Contributing to OpenGame

1. **Zero runtime Python dependencies:** Keep `scripts/` strictly Python 3.8+ standard library only so `opengame` runs anywhere without a virtualenv. CI runs the test suite on Python 3.8, 3.9, and 3.12.
2. **Deterministic gates over prose:** Every new production guardrail should pair a concise reference doc with a high-precision, zero-false-positive check in `scripts/opengame_lint.py` and both passing + failing fixtures in `scripts/self_test.py`.
3. **Anti-anchoring in design docs:** Write questions, measurable targets, and failure signals rather than canned palettes or effect menus.
4. **No hardcoded model versions:** Always reference AI model families and instruct searching for the latest model and commercial terms at runtime.
5. **Never delete what OpenGame did not create:** Setup, update and uninstall may only replace or remove folders that contain `.opengame-managed.json`. Try installer changes with a temporary home folder, for example `HOME="$(mktemp -d)" ./install.sh --client codex`.
6. **Asset provenance:** List any image, model, audio or font you add in `NOTICE.md`, including how it was made and its license. Say so when it is AI-generated.
7. **Verification before PR:** Run `./bin/opengame test`, `cd examples/cheese-dash/starter && npm ci && npm run build`, and `./bin/opengame verify --project examples/cheese-dash --ship` (and same for `examples/push-it-cat`).

## Releasing

The version appears in `scripts/opengame.py`, `pyproject.toml` and the three plugin manifests (`.claude-plugin`, `.codex-plugin`, `.cursor-plugin`). CI fails when they differ. Add an entry to `CHANGELOG.md` for every release.

The Codex manifest uses `"./."` for its skills folder because Codex ignores `"./"`. Both mean the repository root.
