import asyncio
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pocketstudio import agent, cli, media, research
from pocketstudio.core import Stop, Store, encode, sha, writer
from pocketstudio.net import HttpError


class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.db = Store(self.home)
        self.job = research.create(self.db, "pip")

    def test_real_render(self):
        path = media.preview(self.db, "pip")
        self.assertEqual(media.probe(path), dict(width=540, height=960))
        new = Store(self.home)
        with patch("pocketstudio.media.subprocess.run", side_effect=AssertionError):
            self.assertEqual(media.preview(new, "pip"), path)
        path.write_bytes(b"broken")
        self.assertFalse(new.verified("pip", "preview"))
        media.preview(new, "pip")
        self.assertTrue(new.verified("pip", "preview"))

    def test_bad_state(self):
        self.db.path.write_bytes(b"{}")
        with self.assertRaises(Stop):
            Store(self.home)

    def test_bad_job(self):
        for name in ("../", "bad/name", "UPPER", "", None):
            with self.assertRaises(Stop):
                research.create(self.db, name)

    def test_lock(self):
        with writer(self.home), self.assertRaises(Stop), writer(self.home):
            pass

    def test_import(self):
        old = self.home / "live-1"
        old.mkdir()
        (self.home / "context.json").write_text('{"lessons":["ok"]}')
        plan = encode({"lines": self.job["lines"]})
        (old / "plan.json").write_bytes(plan)
        (old / "plan.json.sha256").write_text(sha(plan))
        db = Store(self.home / "next")
        cli.import_old(db, self.home)
        self.assertEqual(db.job("v2-live-1")["lines"], self.job["lines"])
        self.assertEqual(db.data["context"]["lessons"], ["ok"])
        with self.assertRaises(Stop):
            cli.import_old(db, self.home)

    def test_status_no_network(self):
        with (
            patch("pocketstudio.net.fetch", side_effect=AssertionError),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(cli.main(["--home", str(self.home), "status"]), 0)

    def test_research(self):
        wiki = {
            "query": {
                "search": [dict(title="Moon", snippet="<span>Moon</span> shadow &amp; light")] * 2
            }
        }
        rss = b"<rss><channel><item><title>Moon rover</title><link>https://www.nasa.gov/example</link><description>shadow</description></item></channel></rss>"
        with (
            patch("pocketstudio.research.api", return_value=wiki) as a,
            patch("pocketstudio.research.fetch", return_value=rss),
        ):
            job = research.create(self.db, "moon", "Moon")
            self.assertEqual(len(job["report"]["sources"]), 2)
            self.assertIn("shadow", job["report"]["recurring"])
            self.assertNotIn("<span>", research.brief_text(job))
            research.create(self.db, "moon", "Moon")
            a.assert_called_once()
            with self.assertRaises(Stop):
                research.create(self.db, "moon", "Sun")

    def test_no_fake_sources(self):
        with (
            patch("pocketstudio.research.api", side_effect=HttpError(429)),
            patch("pocketstudio.research.fetch", return_value=b"bad"),
        ):
            with self.assertRaises(Stop):
                research.create(self.db, "sun", "Sun")
            self.assertNotIn("sun", self.db.data["jobs"])

    def test_public_search(self):
        with patch(
            "pocketstudio.research.api",
            return_value={"items": [{"snippet": {"title": "Hi"}, "id": {"videoId": "a" * 11}}]},
        ) as mock:
            self.assertEqual(len(research.youtube("Moon", "fake-key")), 1)
            self.assertNotIn("fake-key", mock.call_args.args[0])

    def test_draft_lock(self):
        with patch("pocketstudio.agent.ask", side_effect=TimeoutError("secret")) as ask:
            with self.assertRaises(Stop):
                asyncio.run(agent.draft(self.db, "pip", "secret", False))
            with self.assertRaises(TimeoutError):
                asyncio.run(agent.draft(self.db, "pip", "secret", True))
            with self.assertRaises(Stop):
                asyncio.run(agent.draft(Store(self.home), "pip", "secret", True))
            self.assertEqual(ask.call_count, 1)
            self.assertNotIn("secret", self.db.path.read_text())

    def test_draft_sdk(self):
        try:
            import claude_agent_sdk as sdk
        except ImportError:
            self.skipTest("live extra")

        async def answer(prompt, options):
            self.assertEqual(options.tools, [])
            self.assertIn("fox", prompt)
            yield sdk.ResultMessage(
                subtype="success",
                duration_ms=1,
                duration_api_ms=1,
                is_error=False,
                num_turns=1,
                session_id="test",
                result=json.dumps(
                    {
                        "lines": ["A", "B", "C", "D"],
                        "visual": "A tiny fox walks across a swaying rope bridge.",
                    }
                ),
            )

        self.db.data["context"]["lessons"] = ["fox"]
        with patch.object(sdk, "query", answer):
            asyncio.run(agent.draft(self.db, "pip", "fake-key", True))
        self.assertEqual(self.job["draft"], "done")
        self.assertNotIn("fake-key", self.db.path.read_text())

    def test_event_filter(self):
        with self.assertRaises(Stop):
            self.db.checkpoint("unknown-secret")
