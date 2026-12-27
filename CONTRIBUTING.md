# Contributing to MAGA

MAGA (Make Any Game Advanced) was called OpenGame before version 1.4.0. The repository is [lidge-jun/maga](https://github.com/lidge-jun/maga). Script file names keep the old name, and the legacy `opengame` command runs the same CLI as `maga`.

1. **Zero runtime Python dependencies.** Keep `scripts/` on the Python 3.8+ standard library so `maga` runs anywhere without a virtualenv. CI runs the test suite on Python 3.8, 3.9 and 3.12.
2. **Deterministic gates.** Pair every new production guardrail with a concise reference guide, a precise check in `scripts/opengame_lint.py` that avoids false positives, and both passing and failing fixtures in `scripts/self_test.py`.
3. **Anti-anchoring in design docs.** Write questions, measurable targets and failure signals. Avoid canned palettes and effect menus.
4. **No hardcoded model versions.** Refer to AI model families, and tell the reader to search for the latest model and its commercial terms at run time.
5. **Never delete what MAGA did not create.** Setup, update and uninstall may only replace or remove folders that contain `.maga-managed.json`. Leave legacy installs marked with `.opengame-managed.json` in place. Try installer changes with a temporary home folder, for example `HOME="$(mktemp -d)" ./install.sh --client codex`.
6. **Asset provenance.** List any image, model, audio or font you add in `NOTICE.md`, including how it was made and its license. Say so when it is AI-generated.
7. **Verification before a pull request.** Run the test suite, then build and verify all three examples.

   ```bash
   ./bin/maga test
   for example in cheese-dash push-it-cat dont-nod-off; do
     (cd "examples/$example/starter" && npm ci && npm run build) || break
     ./bin/maga verify --project "examples/$example" --ship || break
   done
   ```

## Releasing

The version appears in `scripts/opengame.py`, `pyproject.toml` and the three plugin manifests (`.claude-plugin`, `.codex-plugin`, `.cursor-plugin`). CI fails when they differ. Add an entry to `CHANGELOG.md` for every release.

The Codex manifest uses `"./."` for its skills folder because Codex ignores `"./"`. Both mean the repository root.
