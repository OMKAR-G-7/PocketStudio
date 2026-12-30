# Execution and recovery

Pocket Studio is a single-writer CLI. Each invocation starts from persisted data. Code, provider credentials, project metadata and large media have separate lifecycles.

```mermaid
flowchart TD
  A[Android or Linux] --> B[Verified notebook or Python CLI]
  B --> C[Workspace]
  C --> D[Wikipedia and NASA]
  D --> E[Source brief and shot plan]
  E --> F[FFmpeg preview]
  E --> G[Optional approved Claude draft]
  G --> H[Spiral estimate]
  E --> H
  H --> I{User approval and matching estimate}
  I -->|Yes| J[Store submission intent]
  J --> K[Spiral run]
  K --> L[Save ID and poll]
  L --> M[Check and save MP4]
  C --> N[Optional encrypted backup]
```

## Module contracts

| Module | Responsibility |
|---|---|
| core | Bounded v3 workspace, local lock, JSON checksum, atomic replacement, event allowlist |
| github | Backup load/save, public destination check, authenticated encryption and GitHub blob-version conflicts |
| net | Fixed service routes, TLS, size bounds, no implicit redirects for application APIs |
| research | Two public topic sources, deduplication, lexical ranking, experiment suggestion, optional YouTube Data search |
| agent | One Claude SDK call without tools, restricted output shape |
| spiral | MCP session, inspect, estimate_cost, run, get_run, validation and recovery |
| media | Local captions via FFmpeg text files, portrait/duration verification via ffprobe |
| cli | Command parsing, credential selection and failure reporting |

## Data model and failure boundaries

The v3 snapshot contains context (preferences, observations and optional imported analytics), keyed jobs and up to 500 event records. Research is cached per job. Source titles score three points per matching distinct word and snippets one. Up to five unique links are kept. Recurring words appear in multiple selected sources. This is a discovery heuristic. No automated fact-check, channel trend claim or performance attribution is implied.

The store serializes one local writer, saves before remote writes, and records the last synced data digest. An unchanged local workspace can adopt remote updates. A modified local workspace with an unrelated remote digest fails closed. Each remote write uses the last known GitHub blob SHA. Simultaneous runtimes, spoofed histories or remote rollback remain unsupported. Recover into a new folder and compare before paying.

For Spiral, the state progression is quoted → uncertain → submitted → ready → downloaded, with failed/canceled exits. The intent is saved before run. After an ambiguous failure, a matching task UUID can attach an existing run. A pending record is never automatically resubmitted. The application cannot guarantee exactly-once operation after storage loss, stale restores or provider-side transport retries. Signed URLs are used in memory only. The MP4 hash allows offline reuse.

## Extending the application

Use Store with a separate workspace, unique job IDs and typed application-specific data. Implement a provider with plan, approval, submission and resume boundaries. Add tests for timeout before and after external acceptance. Keep raw provider answers and model output out of event logs. Never use generated text as shell commands. Keep changes to permissions and paid operations reviewable.
