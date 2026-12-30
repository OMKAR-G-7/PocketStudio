import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pocketstudio import media, spiral
from pocketstudio.core import Stop, Store
from pocketstudio.research import create

ID = "0192f3e7-7c41-7b2a-9e55-3c1d2a7e8f10"


class Server:
    def __init__(self):
        self.calls = []
        self.amount = 432000
        self.kind = "exact"
        self.state = "completed"
        self.metadata = {}

    async def __call__(self, tool, args):
        self.calls.append(tool)
        if tool == "inspect":
            return {"allowed": True}
        if tool == "estimate_cost":
            return {
                "kind": self.kind,
                "estimate": {"currency": "USD", "amount_micros": self.amount},
            }
        if tool == "run":
            self.metadata = args["metadata"]
            assert (
                args["wait"] == 0
                and args["input"]["aspect_ratio"] == "9:16"
                and not args["input"]["generate_audio"]
            )
            return {"id": ID, "status": "queued"}
        assert tool == "get_run" and args["id"] == ID
        return {
            "id": ID,
            "status": self.state,
            "metadata": self.metadata,
            "output": {
                "items": [
                    {"type": "video", "url": "https://files.spiral.ai/r/test.mp4?sig=private"}
                ]
            },
            "cost": {"charged": {"amount_micros": self.amount}},
        }


class Spiral(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.db = Store(d.name)
        self.job = create(self.db, "pip")
        self.server = Server()
        self.q = await spiral.quote(self.db, "pip", self.server)
        timer = patch("pocketstudio.spiral.asyncio.sleep")
        timer.start()
        self.addCleanup(timer.stop)

    async def submit(self, limit=432000):
        return await spiral.generate(self.db, "pip", self.server, self.q["code"], limit)

    async def test_real_bytes(self):
        data = media.preview(self.db, "pip").read_bytes()
        with patch("pocketstudio.spiral.fetch", return_value=data):
            path = await self.submit()
        self.assertTrue(self.db.verified("pip", "final"))
        self.assertEqual(path.read_bytes(), data)
        self.assertNotIn("sig=", self.db.path.read_text())
        self.assertEqual(await spiral.resume(self.db, "pip", self.server), path)
        with self.assertRaises(Stop):
            await self.submit()
        self.assertEqual(self.server.calls.count("run"), 1)

    async def test_estimates(self):
        with self.assertRaises(Stop):
            await self.submit(10000)
        self.server.amount = 10000
        with self.assertRaises(Stop):
            await self.submit()
        self.server.kind = "approximate"
        with self.assertRaises(Stop):
            await spiral.quote(self.db, "pip", self.server)
        self.assertNotIn("run", self.server.calls)

    async def test_expiry(self):
        with self.assertRaises(Stop):
            await spiral.generate(self.db, "pip", self.server, "bad", 432000)
        self.q["at"] -= 901
        with self.assertRaises(Stop):
            await self.submit()
        self.assertNotIn("run", self.server.calls)

    async def test_changed_prompt(self):
        self.job["visual"] = "A different film"
        with self.assertRaises(Stop):
            await self.submit()
        self.assertNotIn("run", self.server.calls)

    async def test_lost_response(self):
        async def lost(tool, args):
            value = await self.server(tool, args)
            if tool == "run":
                raise TimeoutError()
            return value

        with self.assertRaises(TimeoutError):
            await spiral.generate(self.db, "pip", lost, self.q["code"], 432000)
        self.db = Store(self.db.root)
        with self.assertRaises(Stop):
            await self.submit()
        with self.assertRaises(Stop):
            await spiral.resume(self.db, "pip", self.server)
        with patch("pocketstudio.spiral.download", return_value=b"test"):
            await spiral.resume(self.db, "pip", self.server, ID)
        self.assertEqual(self.server.calls.count("run"), 1)

    async def test_poll_timeout(self):
        self.server.state = "running"
        with self.assertRaises(Stop):
            await self.submit()
        self.server.state = "completed"
        with patch("pocketstudio.spiral.download", return_value=b"test"):
            await spiral.resume(Store(self.db.root), "pip", self.server)
        self.assertEqual(self.server.calls.count("run"), 1)

    async def test_refusal(self):
        self.server.state = "failed"
        with self.assertRaises(Stop):
            await self.submit()
        self.assertEqual(self.job["video"]["state"], "failed")

    async def test_download_checks(self):
        with patch("pocketstudio.spiral.fetch", return_value=b"bad") as get:
            with self.assertRaises(Stop):
                spiral.download({"url": "https://files.spiral.ai.evil.example/r"})
            get.assert_not_called()
            with self.assertRaises(Stop):
                spiral.download({"url": "https://files.spiral.ai/r"})

    async def test_parser(self):
        text = SimpleNamespace(type="text", text='{"status":"running"}')
        res = SimpleNamespace(isError=False, structuredContent=None, content=[text])
        self.assertEqual(spiral.decode(res)["status"], "running")
        res.isError = True
        with self.assertRaises(Stop):
            spiral.decode(res)

    async def test_mcp_transport(self):
        try:
            import httpx
            from mcp.server.fastmcp import FastMCP
        except ImportError:
            self.skipTest("live extra")
        server = FastMCP("simulation", stateless_http=True, json_response=True)

        @server.tool()
        def inspect(provider: str, model: str) -> dict:
            return {"allowed": True}

        @server.tool()
        def estimate_cost(provider: str, model: str, input: dict) -> dict:
            return {"kind": "exact", "estimate": {"currency": "USD", "amount_micros": 432000}}

        @server.tool()
        def run(provider: str, model: str, input: dict, wait: int, metadata: dict) -> dict:
            return {"id": ID, "status": "queued"}

        @server.tool()
        def get_run(id: str, wait_seconds: int = 0) -> dict:
            return {
                "id": id,
                "status": "completed",
                "output": {
                    "items": [{"type": "video", "url": "https://files.spiral.ai/r/example"}]
                },
            }

        app = server.streamable_http_app()
        client = httpx.AsyncClient

        def mock_client(**kwargs):
            return client(transport=httpx.ASGITransport(app=app), **kwargs)

        async with server.session_manager.run():
            with (
                patch.object(spiral, "ENDPOINT", "http://127.0.0.1:8000/mcp"),
                patch("httpx.AsyncClient", mock_client),
                patch("pocketstudio.spiral.download", return_value=b"test"),
            ):
                async with spiral.connection("fake") as (call, names):
                    self.assertEqual(set(names), spiral.TOOLS)
                    q = await spiral.quote(self.db, "pip", call)
                    await spiral.generate(self.db, "pip", call, q["code"], 432000)
        self.assertTrue(self.db.verified("pip", "final"))
