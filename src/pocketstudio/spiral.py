"""A narrow MCP client. Only one path is allowed to submit a paid job."""

import asyncio
import json
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from .core import Stop, encode, need, put, sha
from .media import probe
from .net import fetch

ENDPOINT = "https://api.spiral.ai/mcp"
MODEL = {"provider": "fal", "model": "fal-ai/ltx-2.3/text-to-video/fast"}
TOOLS = {"inspect", "estimate_cost", "run", "get_run"}
LIMIT = 128 * 1024 * 1024


def decode(result):
    need(
        not result.isError,
        "Spiral refused the request. Check key scopes, model availability and balance.",
    )
    value = result.structuredContent
    if value is None:
        pieces = [x.text for x in result.content if x.type == "text"]
        need(len(pieces) == 1, "Unexpected MCP answer. Check run history.")
        value = json.loads(pieces[0])
    if isinstance(value, dict) and list(value) == ["result"]:
        value = value["result"]
        if isinstance(value, str):
            value = json.loads(value)
    need(isinstance(value, dict), "Unexpected MCP result. Check run history.")
    return value


@asynccontextmanager
async def connection(key):
    need(key, "Set SPIRAL_API_KEY.")
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async with httpx.AsyncClient(
        headers={"Authorization": "Bearer " + key}, timeout=75, follow_redirects=False
    ) as client:
        async with streamable_http_client(ENDPOINT, http_client=client) as (r, w, _):
            async with ClientSession(r, w) as session:
                await session.initialize()
                names = set()
                cursor = None
                for _ in range(6):
                    page = await session.list_tools(cursor=cursor)
                    names.update(item.name for item in page.tools)
                    cursor = page.nextCursor
                    if not cursor:
                        break

                async def call(tool, args):
                    need(
                        tool in TOOLS and tool in names,
                        "Missing Spiral tool. Verify scopes and server version.",
                    )
                    return decode(await session.call_tool(tool, args))

                yield call, sorted(names & TOOLS)


def request(job):
    prompt = job["visual"]
    need(
        isinstance(prompt, str) and 10 <= len(prompt) <= 1000 and prompt.isprintable(),
        "Invalid visual prompt.",
    )
    return dict(
        **MODEL,
        input={
            "prompt": prompt,
            "generate_audio": False,
            "aspect_ratio": "9:16",
            "resolution": "1080p",
        },
    )


async def price(call, payload):
    info = await call("inspect", dict(MODEL))
    need(
        info.get("allowed") is not False and info.get("status") != "deprecated",
        "Model unavailable or deprecated.",
    )
    res = await call("estimate_cost", payload)
    est = res.get("estimate") or {}
    amount = est.get("amount_micros")
    need(
        est.get("currency") == "USD"
        and type(amount) is int
        and amount >= 0
        and res.get("kind") in ("exact", "maximum"),
        "A non-approximate USD estimate is required. No run submitted.",
    )
    return {"micros": amount, "kind": res["kind"], "request_hash": sha(encode(payload))}


async def quote(db, name, call):
    job = db.job(name)
    need(
        "video" not in job and job.get("draft") != "pending",
        "This job already has a submission or unresolved draft.",
    )
    payload = request(job)
    q = await price(call, payload)
    q.update(code=uuid4().hex[:10], at=int(time.time()))
    job["quote"] = q
    db.checkpoint("quoted", name)
    return q


def identifier(value):
    try:
        return str(UUID(str(value)))
    except ValueError:
        raise Stop("Missing or invalid run ID. Check Spiral before retrying.") from None


async def generate(db, name, call, code, limit_micros):
    job = db.job(name)
    need("video" not in job, "Already submitted or uncertain. Use resume, never a fresh run.")
    q = job.get("quote")
    need(
        q and code and q["code"] == code and 0 <= time.time() - q["at"] < 900,
        "Get a fresh quote and approve its exact code.",
    )
    need(
        type(limit_micros) is int
        and 0 < limit_micros <= 10_000_000
        and q["micros"] <= limit_micros,
        "Check your USD quote limit. Local maximum is $10.",
    )
    payload = request(job)
    fresh = await price(call, payload)
    need(all(q[k] == v for k, v in fresh.items()), "Quote or request changed. Get a new quote.")
    # A persisted intent blocks retries even if the remote reply never arrives.
    job["video"] = v = {"state": "uncertain", "task": uuid4().hex}
    db.checkpoint("submitting", name)
    result = await call("run", {**payload, "wait": 0, "metadata": {"task_id": v["task"]}})
    v.update(id=identifier(result.get("id")), state="submitted")
    db.checkpoint("accepted", name)
    return await finish(db, name, call, result)


def download(item):
    url = item["url"]
    parsed = urlsplit(url)
    need(
        parsed.scheme == "https"
        and parsed.netloc == "files.spiral.ai"
        and parsed.path.startswith("/")
        and not parsed.fragment,
        "Unexpected file host. Retrieve from the Spiral console.",
    )
    size = item.get("size_bytes")
    need(
        size is None or (type(size) is int and 0 < size <= LIMIT),
        "Oversized file. Retrieve manually.",
    )
    raw = fetch(url, limit=LIMIT, timeout=90)
    need(size is None or size == len(raw), "Truncated response. Resume the same run.")
    need(raw[4:8] == b"ftyp", "Expected an MP4 file.")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "clip.mp4"
        p.write_bytes(raw)
        probe(p)
    return raw


async def resume(db, name, call, attach=None):
    job = db.job(name)
    v = job.get("video")
    need(v, "No previous submission.")
    if db.verified(name, "final"):
        return db.media(name, "final")
    if not v.get("id"):
        need(
            attach,
            "Uncertain submission. Find the run ID in Spiral and use resume --attach UUID.",
        )
        entry = await call("get_run", {"id": identifier(attach)})
        need(
            (entry.get("metadata") or {}).get("task_id") == v["task"]
            and identifier(entry["id"]) == identifier(attach),
            "Run metadata does not match this submission.",
        )
        v.update(id=identifier(attach), state="submitted")
        db.checkpoint("recovered", name)
    else:
        entry = await call("get_run", {"id": identifier(v["id"])})
    return await finish(db, name, call, entry)


async def finish(db, name, call, entry):
    job = db.job(name)
    v = job["video"]
    for count in range(11):
        need(
            identifier(entry["id"]) == v["id"]
            and all(entry.get(k, val) == val for k, val in MODEL.items()),
            "Run mismatch.",
        )
        state = entry["status"]
        if state in ("failed", "canceled"):
            v["state"] = state
            db.checkpoint(state, name)
            raise Stop("Run failed or canceled. Check Spiral. No automatic resubmission.")
        if state == "completed":
            cost = (entry.get("cost") or {}).get("charged") or {}
            if type(cost.get("amount_micros")) is int:
                v["charged_micros"] = cost["amount_micros"]
            v["state"] = "ready"
            db.checkpoint("ready", name)
            item = next(
                (
                    x
                    for x in entry["output"]["items"]
                    if x.get("type") == "video" and x.get("url")
                ),
                None,
            )
            need(item, "No video URL. Check output expiry in Spiral.")
            raw = download(item)
            dest = db.media(name, "final")
            put(dest, raw)
            job["final_hash"] = sha(raw)
            v["state"] = "downloaded"
            db.checkpoint("downloaded", name)
            return dest
        need(state in ("queued", "running"), "Unknown status. Resume later.")
        if count == 10:
            break
        await asyncio.sleep(min(2 * 1.5**count, 30))
        entry = await call("get_run", {"id": v["id"], "wait_seconds": 15})
    raise Stop("Run is still active. Resume later.")
