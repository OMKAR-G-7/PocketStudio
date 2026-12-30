# Verification

Run `sh scripts/check.sh` after installing the lock file. Full tests require the optional live dependencies but never use real provider keys. The suite skips provider-specific checks if optional dependencies are missing.

- Local rendering generates an actual H.264 MP4, checks it via ffprobe, corrupts a copy and confirms successful rerender.
- Recovery covers partial writes, old plans, duplicate submissions, expired codes, price changes, queued jobs, lost replies and existing run retrieval.
- MCP integration uses an in-process FastMCP server, the real client protocol and a simulated provider. No paid request is sent.
- Backup tests exercise authenticated encryption, incorrect keys, fresh restoration, parallel edits and GitHub API behavior with simulated responses.
- Offline checks exercise the CLI and Claude SDK adapter. Text, keys and IDs in tests are synthetic.

For a manual free smoke test, use `pocketstudio demo`, then `pocketstudio research moon-01 "lunar eclipse"`. The latter contacts public sources. Repeat the same ID to verify reuse. Open the notebook from a fresh CPU session, connect a test folder, run a preview and reopen it.

Provider credentials, billing, hosted Colab permission prompts, real signed file downloads and user-side backup branch creation require separate live validation. A green offline suite does not guarantee those services are available. No API or token should be added to test fixtures.
