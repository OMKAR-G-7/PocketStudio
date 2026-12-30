"""Isolated, opt-in one-turn Claude planner with no tool grants."""

import json
import tempfile
from pathlib import Path

from .core import Stop, encode, need


async def ask(prompt, key):
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    with tempfile.TemporaryDirectory() as d:
        opt = ClaudeAgentOptions(
            model="claude-haiku-4-5-20251001",
            tools=[],
            setting_sources=[],
            strict_mcp_config=True,
            cwd=d,
            max_turns=1,
            max_budget_usd=0.05,
            env={"ANTHROPIC_API_KEY": key, "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"},
            system_prompt=Path(__file__).with_name("CLAUDE.md").read_text(),
        )
        async for result in query(prompt=prompt, options=opt):
            if isinstance(result, ResultMessage) and not result.is_error and result.result:
                return json.loads(result.result)
    raise Stop("Claude returned no usable plan. Check usage before retrying.")


def captions(lines):
    need(
        isinstance(lines, list)
        and len(lines) == 4
        and all(
            isinstance(v, str) and v.isascii() and v.isprintable() and 0 < len(v) <= 28
            for v in lines
        ),
        "Expected four short ASCII captions.",
    )
    return lines


async def draft(db, name, key, approved):
    job = db.job(name)
    need(key and approved, "A draft requires explicit paid approval and an Anthropic key.")
    need(
        not any(k in job for k in ("draft", "quote", "video")),
        "Draft locked. Check existing work before choosing another job.",
    )
    prompt = encode(
        {"topic": job["topic"], "context": db.data["context"], "research": job.get("report", {})}
    )
    need(len(prompt) <= 16000, "Shorten context before requesting a draft.")
    job["draft"] = "pending"
    db.checkpoint("draft_pending", name)
    result = await ask(prompt.decode(), key)
    visual = result["visual"]
    need(
        isinstance(visual, str) and 30 <= len(visual) <= 850 and visual.isprintable(),
        "Invalid visual prompt.",
    )
    job.update(lines=captions(result["lines"]), visual=visual, draft="done")
    job.pop("preview_hash", None)
    db.checkpoint("drafted", name)
