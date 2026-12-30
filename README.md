# Pocket Studio

[Open in Google Colab](https://colab.research.google.com/github/OMKAR-G-7/PocketStudio/blob/main/PocketStudio.ipynb) · [Phone setup](docs/operations.md) · [Architecture](docs/architecture.md) · [Verification](docs/testing.md) · [Changes](CHANGELOG.md)

Research a topic, preview a storyboard and optionally produce a silent vertical video with Spiral MCP. Pick up the same job after a Colab disconnect. The CLI and notebook use the same Python package.

**0.3.0 • Experimental • Linux / Google Colab • Python 3.11+ (tested on 3.12)**

## First run on Android

1. Open the Colab link above, save a private copy in Drive and choose a CPU runtime.
2. Run **1** to load the release. Run **2** with Drive enabled if you want to keep files.
3. Run **3** to play the offline demo or **4** to research a public topic and preview a draft.

No keys are required for these steps. The preview is a 12-second MP4 with timed text. An AI-generated video is a separate, billable operation. Do not grant secrets to an unreviewed notebook.

## Install on Linux

With [uv](https://docs.astral.sh/uv/) and Python 3.12 available, install the CLI and optional provider SDKs in an isolated environment.

```bash
uv tool install --python 3.12 'pocketstudio[live] @ https://github.com/OMKAR-G-7/PocketStudio/archive/refs/heads/main.zip'
```

Install FFmpeg including ffprobe, drawtext, libx264 and a basic system font for local rendering. If the command is missing from your PATH, run `uv tool update-shell` and reopen your shell. The main branch can change. To pin a reviewed revision, substitute `archive/COMMIT_SHA.zip` for `archive/refs/heads/main.zip`. This project is distributed from GitHub. Do not install an unrelated package of the same name from a package index.

```bash
pocketstudio doctor
pocketstudio demo
pocketstudio research moon-01 'lunar eclipse'
pocketstudio show moon-01
pocketstudio preview moon-01
pocketstudio status
```

Default local folder is `~/.pocketstudio`. Set `POCKET_HOME` or add `--home /path/to/workspace` **before** the subcommand. Reusing an ID reopens its saved plan. Choose a new ID for a fresh experiment.

## What each step does

| Command | Output | External effect |
|---|---|---|
| demo / preview | Silent vertical storyboard | Local FFmpeg |
| research | Ranked leads, recurring words, source links, suggested experiment and shot | Public Wikipedia query and NASA RSS fetch |
| youtube | Short-duration search results | Optional YouTube Data API quota |
| context / lesson | Preferences or observation in project memory | Local by default |
| draft | Four captions and a visual prompt | One approved, billable Claude SDK turn |
| discover / quote | Supported tools or USD estimate | Spiral metadata calls only |
| generate | One new portrait video request | Billable after a matching quote and approval |
| resume | Check an existing run, retrieve and verify MP4 | No new run |
| sync | Encrypted project state, excluding MP4 files | Explicitly enabled public GitHub branch |

### What survives a disconnect

- **Public GitHub source** holds the installable release. The notebook restores matching code or uses its embedded copy when the remote is different or unavailable.
- **Drive** holds the private working state and MP4s when mounted. Reconnect the same folder in the next session.
- **Optional encrypted sync** restores project context, research, plans, progress, run IDs and recent activity. It uses the separate `studio-state` branch. Encrypted files and commit metadata on a public branch are visible to everyone. See [security guidance](SECURITY.md) before enabling it.

### Boundaries

No automated publishing, channel analytics, audience profiling, self-modifying code, always-on runtime or batch spending. Source discovery is deliberately bounded. It cannot establish that a topic is trending. The sample story uses an original robot character. Check sources, usage rights, audience designation and disclosure requirements before uploading.

## Develop

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install -e . --no-deps
sh scripts/check.sh
```

See [Contributing](CONTRIBUTING.md) for packaging and review. No open-source license has been selected. Public visibility alone does not grant redistribution rights.
