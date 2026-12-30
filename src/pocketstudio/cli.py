"""Command-line entry point for Colab subprocesses and Linux."""

import argparse
import asyncio
import json
import logging
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

from . import __version__, spiral
from .agent import captions, draft
from .core import Stop, Store, encode, need, sha, valid_job, writer
from .github import Backup
from .media import preview
from .research import brief_text, create, youtube


def cli():
    p = argparse.ArgumentParser(
        prog="pocketstudio",
        description="Draft and resume short video jobs. No paid operations by default.",
    )
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument(
        "--home",
        type=Path,
        default=Path(os.getenv("POCKET_HOME", "~/.pocketstudio")).expanduser(),
    )
    p.add_argument(
        "--repo", help="Opt in to encrypted GitHub sync for this command (owner/name)."
    )
    sub = p.add_subparsers(dest="action", required=True)
    for action, helptext in {
        "doctor": "Check FFmpeg and optional packages",
        "status": "Read local state or auto-restore a synced workspace",
        "sync": "Back up to a public repo as ciphertext or restore missing local state",
        "discover": "Check Spiral MCP tool availability (read only)",
        "demo": "Render an offline test storyboard",
        "research": "Find and rank sources for a new story",
        "youtube": "Show public short-video search results (requires a YouTube key)",
        "preview": "Render a saved storyboard locally",
        "show": "Show the creative plan, cost and run state",
        "draft": "Paid Claude story draft (explicit opt-in)",
        "quote": "Request a Spiral estimate only",
        "generate": "Paid Spiral submission with confirmation and USD threshold",
        "resume": "Fetch an existing run, never submit",
        "lesson": "Add a note for later Claude drafts",
        "context": "Update project preferences or brief",
        "import-v2": "Read prior local V0.2 context and verified caption plans",
    }.items():
        a = sub.add_parser(action, help=helptext)
        if action in ("research", "preview", "show", "draft", "quote", "generate", "resume"):
            a.add_argument("name")
        if action == "demo":
            a.add_argument("name", nargs="?", default="demo-1")
        if action in ("research", "youtube"):
            a.add_argument("topic")
        if action == "draft":
            a.add_argument("--approve-claude", action="store_true", required=True)
        if action == "generate":
            a.add_argument(
                "--approve", required=True, help="Short-lived approval code from quote"
            )
            a.add_argument(
                "--max-usd", type=Decimal, required=True, help="Threshold for the estimate only"
            )
        if action == "resume":
            a.add_argument("--attach", help="Existing run UUID from your Spiral console")
        if action == "lesson":
            a.add_argument("text")
        if action == "context":
            a.add_argument("field", choices=["brief", "preferences"])
            a.add_argument("text")
        if action == "import-v2":
            a.add_argument("source", type=Path)
    return p


@contextmanager
def isolated():
    # Do not forward unrelated provider credentials, cloud proxy settings or CLI state.
    env = dict(os.environ)
    try:
        for key in list(os.environ):
            if key not in {
                "PATH",
                "HOME",
                "LANG",
                "LC_ALL",
                "TMPDIR",
                "SSL_CERT_FILE",
                "SYSTEMROOT",
                "VIRTUAL_ENV",
            }:
                del os.environ[key]
        yield
    finally:
        os.environ.clear()
        os.environ.update(env)


def import_old(db, source):
    need(not db.data["jobs"] and not db.data["events"], "Import into an empty V0.3 workspace.")
    data = json.loads((source / "context.json").read_text())
    for field in ("brief", "preferences", "lessons", "analytics"):
        if field in data:
            db.data["context"][field] = data[field]
    need(len(encode(db.data["context"])) < 10000, "V0.2 context too large.")
    for path in sorted(source.glob("*-*/plan.json")):
        if not path.parent.name.startswith(("live-", "demo-")):
            continue
        name = "v2-" + path.parent.name
        valid_job(name)
        raw = path.read_bytes()
        need(
            sha(raw) == path.with_suffix(".json.sha256").read_text().strip(),
            "Damaged legacy plan.",
        )
        lines = captions(json.loads(raw)["lines"])
        db.data["jobs"][name] = dict(
            topic="Imported script",
            lines=lines,
            visual="Original silent vertical robot comedy, no text. Story beats: "
            + " ".join(lines),
        )
    db.checkpoint("imported")


def secret(name):
    value = os.environ.get(name)
    need(
        value and value.isascii() and value.isprintable(),
        "Missing or invalid " + name + ". Use Secrets or an environment variable.",
    )
    return value


async def execute(a):
    action = a.action
    if action == "doctor":
        from importlib.util import find_spec

        for name in ("mcp", "cryptography", "claude_agent_sdk"):
            print(name, "available" if find_spec(name) else "optional, missing")
        need(shutil.which("ffprobe") and shutil.which("ffmpeg"), "Install FFmpeg and ffprobe.")
        for flag, feature in [("-filters", "drawtext"), ("-encoders", "libx264")]:
            out = subprocess.check_output(
                ["ffmpeg", "-hide_banner", flag], stderr=subprocess.DEVNULL
            )
            need(feature.encode() in out, "FFmpeg lacks " + feature)
        print("FFmpeg ready")
        return
    if action == "youtube":
        print(json.dumps(youtube(a.topic, secret("YOUTUBE_API_KEY")), indent=2))
        return
    if action == "discover":
        async with spiral.connection(secret("SPIRAL_API_KEY")) as (_, names):
            print("Available:", ", ".join(names))
        return
    with writer(a.home):
        if action == "sync":
            need(a.repo, "Use --repo owner/name before sync.")
        remote = None
        if a.repo:
            remote = Backup(a.repo, secret("POCKET_BACKUP_KEY"), os.getenv("GH_TOKEN", ""))
            if action != "status":
                secret("GH_TOKEN")
        db = Store(a.home, remote)
        name = getattr(a, "name", None)
        if action in ("status", "sync"):
            if action == "sync":
                db.sync()
            print("Jobs:", len(db.data["jobs"]), "Events:", len(db.data["events"]))
            for n, j in db.data["jobs"].items():
                print(
                    n,
                    j.get("draft", "local"),
                    j.get("video", {}).get("state", "no submission"),
                    "final verified" if db.verified(n, "final") else "no local final",
                )
        elif action == "import-v2":
            import_old(db, a.source)
            print("Imported context and verified plans.")
        elif action in ("lesson", "context"):
            need(
                0 < len(a.text) <= 500 and a.text.isprintable(), "Use 1–500 printable characters."
            )
            if action == "lesson":
                notes = db.data["context"]["lessons"]
                if a.text not in notes:
                    notes.append(a.text)
            else:
                db.data["context"][a.field] = a.text
            db.checkpoint("lesson" if action == "lesson" else "brief")
            print("Context saved.")
        elif action == "demo":
            create(db, name)
            print(preview(db, name))
        elif action == "research":
            job = create(db, name, a.topic)
            print(brief_text(job))
        elif action == "preview":
            print(preview(db, name))
        elif action == "show":
            job = db.job(name)
            if "report" in job:
                print(brief_text(job))
            print(
                json.dumps(
                    {
                        k: job[k]
                        for k in ("lines", "visual", "draft", "video", "quote")
                        if k in job
                    },
                    indent=2,
                )
            )
        elif action == "draft":
            key = secret("ANTHROPIC_API_KEY")
            with isolated():
                await draft(db, name, key, a.approve_claude)
            print(json.dumps(db.job(name)["lines"]))
        elif action == "resume" and db.verified(name, "final"):
            print(db.media(name, "final"))
        else:
            async with spiral.connection(secret("SPIRAL_API_KEY")) as (call, names):
                if action == "quote":
                    q = await spiral.quote(db, name, call)
                    print(json.dumps(spiral.request(db.job(name)), indent=2))
                    print(
                        f"USD {q['micros'] / 1e6:.6f} ({q['kind']}). Quote only. Valid locally for 15 min. Code: {q['code']}"
                    )
                elif action == "generate":
                    need(
                        a.max_usd.is_finite() and 0 < a.max_usd <= 10,
                        "Enter a positive USD limit up to 10.",
                    )
                    print(
                        await spiral.generate(db, name, call, a.approve, int(a.max_usd * 1000000))
                    )
                elif action == "resume":
                    print(await spiral.resume(db, name, call, a.attach))


def errors(exc):
    if isinstance(exc, BaseExceptionGroup):
        for item in exc.exceptions:
            yield from errors(item)
    elif isinstance(exc, Stop):
        yield str(exc)
    elif isinstance(exc, ModuleNotFoundError):
        yield "Install the live extra first."
    elif isinstance(exc, subprocess.SubprocessError):
        yield "Check FFmpeg, codec support and video validity."


def main(argv=None):
    logging.disable(logging.CRITICAL)
    args = cli().parse_args(argv)
    try:
        asyncio.run(execute(args))
        return 0
    except Exception as e:
        print(
            next(
                errors(e),
                "Stopped safely ("
                + type(e).__name__
                + "). Verify configuration and provider status.",
            ),
            file=sys.stderr,
        )
        if args.action in ("generate", "resume", "draft"):
            print(
                "Inspect status before retrying. Do not submit another charge.", file=sys.stderr
            )
        return 1
