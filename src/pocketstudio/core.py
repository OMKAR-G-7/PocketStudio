"""Application-independent, single-writer storage. Remote sync is injected."""

import hashlib
import json
import os
import re
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path


class Stop(Exception):
    """Human-readable error. Never include remote content, paths or secrets."""


def need(test, reason):
    if not test:
        raise Stop(reason)


def encode(v):
    return json.dumps(
        v, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
        need(sha(path.read_bytes()) == sha(data), "Write verification failed. Check storage.")
    finally:
        temp.unlink(missing_ok=True)


def valid_job(name):
    need(
        isinstance(name, str) and re.fullmatch("[a-z0-9][a-z0-9-]{0,47}", name),
        "Use a lowercase job ID with digits or hyphens.",
    )


def validate(data):
    need(
        isinstance(data, dict)
        and data.get("version") == 3
        and all(isinstance(data.get(k), dict) for k in ("jobs", "context"))
        and isinstance(data.get("events"), list),
        "Invalid or incompatible snapshot.",
    )
    for name, job in data["jobs"].items():
        valid_job(name)
        need(isinstance(job, dict), "Invalid job record.")
    need(
        len(encode(data)) < 550000,
        "State is at capacity. Archive it and start a separate workspace.",
    )
    return data


@contextmanager
def writer(root):
    """Serialize processes on one Linux runtime. Do not share across VMs."""
    import fcntl

    root.mkdir(parents=True, exist_ok=True)
    with (root / ".writer").open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop("Workspace in use.") from None
        except OSError:
            # Some Drive FUSE mounts do not offer flock. Use a VM-local lock.
            with (
                Path(tempfile.gettempdir()) / ("pocket-" + sha(str(root.resolve()).encode()))
            ).open("a") as fallback:
                fcntl.flock(fallback, fcntl.LOCK_EX | fcntl.LOCK_NB)
                yield
            return
        yield


EVENTS = {
    "created",
    "researched",
    "preview",
    "draft_pending",
    "drafted",
    "quoted",
    "submitting",
    "accepted",
    "ready",
    "failed",
    "canceled",
    "downloaded",
    "lesson",
    "brief",
    "recovered",
    "imported",
}


class Store:
    def __init__(self, root, remote=None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "studio-v3.json"
        self.remote = remote
        self.base = None
        self.data = {
            "version": 3,
            "context": {
                "brief": "An original tiny robot explores everyday science",
                "preferences": "Visual comedy, clear endings",
                "lessons": [],
                "analytics": {},
            },
            "events": [],
            "jobs": {},
        }
        if self.path.exists():
            try:
                record = json.loads(self.path.read_bytes())
                need(
                    record["checksum"] == sha(encode([record["base"], record["data"]])),
                    "Local checkpoint damaged. Preserve it and restore into a new folder.",
                )
                self.data = validate(record["data"])
                self.base = record["base"]
            except (ValueError, TypeError, KeyError):
                raise Stop("Invalid checkpoint. Restore into a fresh folder.") from None
        if remote:
            version, data = remote.load()
            if version:
                if (
                    not self.path.exists()
                    or self.data == data
                    or self.base == sha(encode(self.data))
                ):
                    self.data = validate(data)
                    self.base = sha(encode(data))
                    self.persist()
                elif self.base != sha(encode(data)):
                    raise Stop(
                        "Local and remote histories differ. Use a fresh folder to inspect the backup."
                    )
            elif self.base:
                raise Stop(
                    "Previously synced remote snapshot is missing. Check the repo and branch."
                )

    def persist(self):
        validate(self.data)
        put(
            self.path,
            encode(
                {
                    "checksum": sha(encode([self.base, self.data])),
                    "base": self.base,
                    "data": self.data,
                }
            ),
        )

    def sync(self):
        self.persist()
        fingerprint = sha(encode(self.data))
        if self.remote and self.base != fingerprint:
            self.remote.save(self.data)
            self.base = fingerprint
            self.persist()

    def checkpoint(self, event, name=None):
        need(event in EVENTS, "Invalid event.")
        if name is not None:
            valid_job(name)
        self.data["events"] = (self.data["events"] + [[int(time.time()), event, name]])[-500:]
        self.sync()

    def job(self, name):
        valid_job(name)
        need(name in self.data["jobs"], "Unknown job. Start with demo or research.")
        return self.data["jobs"][name]

    def media(self, name, kind):
        valid_job(name)
        need(kind in ("preview", "final"), "Unknown media kind.")
        return self.root / "media" / name / (kind + ".mp4")

    def verified(self, name, kind):
        path = self.media(name, kind)
        check = self.job(name).get(kind + "_hash")
        return bool(check and path.is_file() and sha(path.read_bytes()) == check)
