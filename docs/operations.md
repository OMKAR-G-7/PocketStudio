# Operator guide

## From a phone

Open [the notebook](https://colab.research.google.com/github/OMKAR-G-7/PocketStudio/blob/main/PocketStudio.ipynb) in Chrome. If controls are cramped, use Desktop site in landscape. Alternatively, upload PocketStudio.ipynb from the release. Save a private copy. Use CPU. Do not use “Run all” as an operating procedure.

| Cell | Action |
|---|---|
| 1 | Verify the GitHub copy, fall back to the embedded source, check dependencies. Uncheck use_github for a fully local bootstrap. |
| 2 | Enable connect_drive and approve the mount to persist jobs. Doing this switches workspaces. It does not move an earlier demo. |
| 3 | Run an offline test with no accounts. |
| 4 | Set a new lowercase job ID and a short English topic. Run to research and preview. Reuse the same ID for the cached result. |
| 5 | Select install_sdks only when using remote backup, Claude or Spiral. Reinstall after a new runtime. |
| 6 | Optional encrypted sync. Only use a repo you control. Read the section below. |
| 7 | Select one action. Enter a job ID for an existing plan. The text field is for public topics, non-sensitive preferences or lessons, or an existing run UUID. Leave text blank for normal resume. |

In Drive open **My Drive → PocketStudio → v3 → media → job ID**. The storyboard is preview.mp4. A completed Spiral output is final.mp4. Files over 8 MB are viewed directly in Drive. Confirm uploads there before ending a session. Notebook output may include source excerpts, prompts and cost information. Clear all outputs before sharing a copy.

## Session recovery

Run 1 and 2 each time. If using encrypted backups run 5 and 6 before creating jobs. Run 7 with status, then show or resume. Reuse the same job ID. Avoid multiple runtimes editing one workspace. A Drive mount is a live filesystem with delayed synchronization. After an abrupt stop, verify state before spending. If a job is already complete and the MP4 is intact, resume returns the local file.

**From V0.2** use 7 → import-v2 on an empty v3 folder. It reads the old context and hash-verified live-*/demo-* plans from MyDrive/PocketStudio. It leaves old files untouched. Run preview for the imported job. Prior unresolved submissions, media, and summary-only logs are not imported. Review prior billing separately.

## Credentials and billing

Open Colab's key icon and enable notebook access only for required secrets. In Linux supply equivalent environment variables from a secret manager. Never include keys in CLI arguments, logs, topics or GitHub files. Revoke unused credentials.

| Secret | Needed for |
|---|---|
| SPIRAL_API_KEY | Spiral. Use catalog:read for estimates, runs:read for retrieval and runs:write only for approved submissions. |
| ANTHROPIC_API_KEY | Optional paid Claude planning. Independent of any chat subscription. |
| YOUTUBE_API_KEY | Optional public search. Restrict to the YouTube Data API v3. Short-duration results may include ordinary videos. No channel OAuth required. |
| GH_TOKEN | Optional encrypted sync writes. Use a short-lived fine-grained token scoped only to the destination with Contents read/write. No token needed to open the public code. |
| POCKET_BACKUP_KEY | A unique random passphrase of 24–256 printable ASCII characters, preferably 32 or more random characters from a password manager. Save outside the notebook first. |

No credential is needed for basic research, status, preview or demo. Colab free resources can time out. Third-party balances, quotas and prices can change. The app does not purchase credits.

## Create a clip

1. Run research and review the links. Choose a suitable original concept. To set creative preferences use context in cell 7, then lesson for reviewed observations. They affect subsequent Claude drafts.
2. Optionally use draft before requesting a quote. Type DRAFT to authorize a billable turn. The model is Claude Haiku 4.5. The SDK budget of USD 0.05 is a soft guard. A turn may exceed it. Set provider limits. Without Claude the app uses a simple original robot shot template.
3. Use show to review the exact visual prompt. Run discover to check Spiral capabilities. Quote sends the prompt to Spiral for validation and pricing without starting a video. The preset uses fal LTX 2.3 Fast, portrait 1080p, model default duration (documented as six seconds), no generated audio. At USD 0.072 per second, six seconds would cost USD 0.432 before price changes. Review the live quote. Rights can depend on the provider and input.
4. **Only if willing to pay**, select generate, enter the displayed approval code and the maximum acceptable **estimated** USD cost. The code expires locally after 15 minutes. The program rechecks the price, kind and request. Approximate, unknown or over-limit quotes are refused. There is a USD 10 application ceiling on the user-entered estimate threshold. The provider can charge differently. Use a provider-side spend cap and disable unwanted automatic top-ups.
5. If the run takes longer than the bounded polling period, use resume. A silent shot is saved separately from the preview. Check it manually. No social upload is performed.

Equivalent Linux commands, in order, with the paid steps commented out:

```bash
pocketstudio context preferences 'One visual joke, clear ending'
pocketstudio lesson 'Keep the last shot still for one second'
pocketstudio research pip-02 'moon shadows'
# pocketstudio draft pip-02 --approve-claude
pocketstudio show pip-02
pocketstudio discover
pocketstudio quote pip-02
# pocketstudio generate pip-02 --approve QUOTE_CODE --max-usd 0.45
# pocketstudio resume pip-02
```

### Recovery decisions

| Symptom | Response |
|---|---|
| Pending draft | Check Anthropic usage. No automatic retry. Use a new job only after review. |
| Spiral uncertain, no ID | Check the console for matching metadata.task_id from show. Use resume with that UUID in text or `resume JOB --attach UUID`. A mismatch is refused. Never generate again to check. |
| Queued or running | Resume the same ID. The remote operation may outlive the Colab runtime. |
| Failed or canceled | Review the provider error and billing. The app does not restart the job. |
| Missing / damaged video | Resume while the run is available. Only HTTPS files.spiral.ai links and portrait MP4s up to 128 MiB are accepted. Otherwise retrieve through the provider console. |
| 404 on old run | Spiral documents seven days of run lookup and longer file retention. Retrieve outputs promptly. |
| Snapshot damaged or conflicting | Preserve both copies. Restore into an empty directory to compare. Never overwrite a newer snapshot blindly. |

## Encrypted GitHub restore

Drive-only is the default. This feature is for the repo owner or a separate repo you control. Never give a third party write access. Public ciphertext may be retained forever, even after deletion. Do not enable this for sensitive material.

1. Add GH_TOKEN and POCKET_BACKUP_KEY in Colab Secrets. Use a different backup passphrase from any account password.
2. Run 5 and then 6. Enter owner/name, for example OMKAR-G-7/PocketStudio for its owner. Type SYNC. The first sync creates studio-state from the default branch and saves encrypted metadata. An existing backup restores automatically in a fresh workspace. Keep using the same repository and key. One snapshot lineage per repository.
3. Later job checkpoints in this session sync automatically. If you restart, reconnect with steps 1, 2, 5, 6 first. To stop syncing clear the repo field and run 6 again. A new runtime starts with sync disabled.
4. On Linux use `pocketstudio --repo OWNER/NAME sync` and pass the same global flag **on each job command**. A read-only restore can use `pocketstudio --home /new/empty/folder --repo OWNER/NAME status` with the backup key and no token. Never run on an untrusted branch.
5. A restored backup does not contain MP4s. Reconnect Drive, render a preview again or resume an existing provider run. No future code update is silently executed.

## Provider references

- [Spiral MCP tools](https://spiral.ai/docs/mcp-server/tools) · [runs](https://spiral.ai/docs/concepts/runs) · [billing](https://spiral.ai/docs/concepts/pricing) · [model](https://spiral.ai/tools/fal/fal-ai/ltx-2.3/text-to-video/fast)
- [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) · [model pricing](https://platform.claude.com/docs/en/models/haiku-4-5/overview)
- [Colab FAQ](https://research.google.com/colaboratory/faq.html) · [GitHub contents](https://docs.github.com/en/rest/repos/contents) · [YouTube search](https://developers.google.com/youtube/v3/docs/search/list)
- [Wikipedia search](https://www.mediawiki.org/wiki/API:Search) · [NASA RSS](https://www.nasa.gov/feed/)
