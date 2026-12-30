# Development

Use Python 3.12 on Linux, Git, FFmpeg and a clean virtual environment. Follow the README installation steps, then install developer tools with `python -m pip install build ruff nbformat`.

1. Make one focused change on a branch. Add a regression test using synthetic records and a fake service.
2. Run `ruff check src scripts tests`, `ruff format --check src scripts tests` and `make test`. No live credentials should be required.
3. Keep the root CLAUDE.md and packaged copy aligned. Update docs, CHANGELOG and the explicit file allowlist in scripts/release.py for new modules.
4. Run `make release` and `sh scripts/check.sh`. This regenerates PocketStudio.ipynb from audited text files only, plus source and Python distributions in dist. Start from clean source. Do not manually edit the embedded payload.
5. Test the wheel and the notebook in a fresh workspace with no tokens. Check that notebook cell outputs are empty. Review the diff for secrets and personal data before pushing.

The optional scripts/publish.py helper is for maintainers preparing a **new**, explicitly named public repository. It is never run by the notebook. It verifies the authenticated owner, requires an initial README-only history and only advances a branch with a non-forced update. Normal upgrades should use reviewed Git commits. Never use it for private material.
