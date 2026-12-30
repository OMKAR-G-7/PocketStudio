"""Bounded topic research, source attribution and creative planning."""

import datetime as dt
import html
import re
from collections import Counter
from urllib.parse import quote, urlencode, urlsplit
from xml.etree import ElementTree

from .core import Stop, need, valid_job
from .net import api, fetch


def clean(value, size=220):
    text = html.unescape(re.sub("<[^>]*>", " ", str(value)))
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())[:size]


def words(text):
    return [
        v
        for v in re.findall("[a-z]{3,}", text.lower())
        if v
        not in [
            "and",
            "the",
            "from",
            "with",
            "its",
            "this",
            "how",
            "you",
            "for",
            "why",
            "has",
            "into",
            "that",
            "nasa",
            "about",
            "are",
            "was",
            "can",
            "which",
            "more",
        ]
    ]


def wikipedia(topic):
    url = "https://en.wikipedia.org/w/api.php?" + urlencode(
        dict(action="query", format="json", list="search", srsearch=topic)
    )
    result = api(url)["query"]["search"]
    return [
        dict(
            source="Wikipedia",
            title=clean(x["title"], 95),
            note=clean(x["snippet"]),
            url="https://en.wikipedia.org/wiki/" + quote(x["title"].replace(" ", "_"), safe=""),
        )
        for x in result[:5]
    ]


def nasa(topic):
    raw = fetch("https://www.nasa.gov/feed/")
    need(b"<!ENTITY" not in raw.upper() and b"<!DOCTYPE" not in raw.upper(), "Unsafe feed.")
    rows = []
    for x in ElementTree.fromstring(raw).findall("./channel/item")[:35]:
        title = clean(x.findtext("title", ""), 100)
        note = clean(x.findtext("description", ""))
        link = x.findtext("link", "")
        if urlsplit(link).hostname not in (
            "www.nasa.gov",
            "science.nasa.gov",
            "nasa.gov",
        ) or not link.startswith("https://"):
            continue
        if set(words(topic)) & set(words(title + " " + note)):
            rows.append(dict(source="NASA", title=title, note=note, url=link.split("?")[0]))
    return rows[:4]


def youtube(topic, key):
    # Keep titles and identifiers transient. No per-viewer information.
    params = dict(
        part="snippet",
        type="video",
        q=topic,
        videoDuration="short",
        order="relevance",
        maxResults=10,
    )
    url = "https://www.googleapis.com/youtube/v3/search?" + urlencode(params)
    rows = api(url, headers={"X-Goog-Api-Key": key})["items"]
    return [
        {
            "title": clean(i["snippet"]["title"], 100),
            "url": "https://www.youtube.com/watch?v=" + i["id"]["videoId"],
        }
        for i in rows
        if re.fullmatch("[A-Za-z0-9_-]{11}", i["id"].get("videoId", ""))
    ]


def report(topic):
    rows = []
    missing = []
    for label, fn in [("Wikipedia", wikipedia), ("NASA", nasa)]:
        try:
            rows.extend(fn(topic))
        except (Stop, LookupError, TypeError, ValueError, ElementTree.ParseError):
            missing.append(label)
    need(rows, "No matching evidence. Check the network or try another topic. No report saved.")
    keys = set(words(topic))
    unique = {x["url"]: x for x in rows}

    def score(x):
        return len(keys & set(words(x["title"]))) * 3 + len(keys & set(words(x["note"])))

    top = sorted(unique.values(), key=score, reverse=True)[:5]
    terms = Counter(t for x in top for t in set(words(x["title"] + " " + x["note"])) - keys)
    recurring = sorted(t for t, n in terms.items() if n >= 2)[:6]
    concept = top[0]["title"]
    return dict(
        observed=dt.datetime.now(dt.UTC).isoformat(),
        sources=top,
        failed_sources=missing,
        recurring=recurring,
        focus=concept,
        experiment=f"For {concept}, compare a visual puzzle with a direct explanation. Hold duration and narration constant.",
        limitation="Search leads only. Verify facts, freshness and rights. No evidence of audience demand.",
    )


def create(db, name, topic=None):
    valid_job(name)
    jobs = db.data["jobs"]
    if name in jobs:
        need(
            jobs[name].get("topic") == (topic or "Shadow puzzle"),
            "Use a unique job for each topic.",
        )
        return jobs[name]
    if topic:
        need(
            len(topic) <= 95 and topic.isprintable() and topic.strip(),
            "Enter a short public topic.",
        )
        info = report(topic)
        focus = info["focus"]
        lines = [
            "Can Pip explain it?",
            focus.encode("ascii", "replace").decode()[:28],
            "One tiny desk experiment.",
            "What would you try?",
        ]
        visual = f"Original miniature brass robot Pip in a workshop builds a playful moving paper model inspired by {focus}. A loose paper cutout springs into place and Pip bows. Silent, expressive, vertical tracking shot. No labels or logos."
        entry = dict(topic=topic, report=info, lines=lines, visual=visual)
    else:
        entry = dict(
            topic="Shadow puzzle",
            lines=[
                "Pip lost his shadow.",
                "He checked every drawer.",
                "Then he lit two lamps.",
                "Now he had two!",
            ],
            visual="A tiny brass robot in a dark blue workshop looks for a missing shadow. Two desk lamps turn on from opposite sides. Two shadows appear. The robot waves and both shadows wave back. Silent portrait shot, gentle comedy, no text.",
        )
    jobs[name] = entry
    db.checkpoint("researched" if topic else "created", name)
    return entry


def brief_text(job):
    info = job["report"]
    lines = [
        info["experiment"],
        info["limitation"],
        "Recurring words: " + ", ".join(info["recurring"]),
    ]
    if info["failed_sources"]:
        lines.append("Unavailable: " + ", ".join(info["failed_sources"]))
    for i, x in enumerate(info["sources"], 1):
        lines.append(f"{i}. {x['title']} · {x['source']}\n   {x['note']}\n   {x['url']}")
    return "\n".join(lines)
