import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pocketstudio import github as gh
from pocketstudio.core import Stop, Store
from pocketstudio.net import HttpError
from pocketstudio.research import create

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publish


class Repo:
    def __init__(self):
        self.head = None
        self.row = None
        self.writes = []

    def __call__(self, path="", method="GET", body=None):
        if method != "GET":
            self.writes.append((method, path, body))
        if not path:
            return dict(private=False, full_name="demo/studio", default_branch="main")
        if path == "/git/ref/heads/main":
            return {"object": {"sha": "source"}}
        if path == "/git/ref/heads/studio-state":
            if not self.head:
                raise HttpError(404)
            return {"object": {"sha": self.head}}
        if path == "/git/refs":
            self.head = "initial"
            return {}
        if path.startswith("/contents/") and method == "GET":
            if not self.row:
                raise HttpError(404)
            return self.row
        if path.startswith("/contents/") and method == "PUT":
            if self.row and self.row["sha"] != body.get("sha"):
                raise HttpError(409)
            self.row = {"sha": str(len(self.writes)), "content": body["content"]}
            return {"content": self.row}
        raise AssertionError(path)


@unittest.skipUnless(importlib.util.find_spec("cryptography"), "install live extra")
class Backups(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = Repo()

    def connect(self, folder="a", password="test-passphrase-for-fixtures-only"):
        remote = gh.Backup("demo/studio", password, "fake")
        remote.request = self.repo
        return Store(self.root / folder, remote)

    def test_roundtrip(self):
        a = self.connect()
        a.data["context"]["lessons"] = ["example observation"]
        create(a, "s1")
        self.assertNotIn(b"example observation", gh.b64decode(self.repo.row["content"]))
        b = self.connect("b")
        self.assertEqual(a.data, b.data)
        self.assertFalse(b.verified("s1", "preview"))
        with self.assertRaises(Stop):
            self.connect("c", "incorrect-passphrase-for-tests")
        self.assertEqual(len(self.repo.writes), 2)

    def test_conflict(self):
        a = self.connect()
        create(a, "s1")
        b = self.connect("b")
        create(a, "s2")
        with self.assertRaises(Stop):
            create(b, "s3")
        with self.assertRaises(Stop):
            self.connect("b")
        self.assertIn("s3", Store(b.root).data["jobs"])

    def test_propagation(self):
        create(self.connect(), "s1")
        second = self.connect("b")
        create(second, "s2")
        self.assertIn("s2", self.connect().data["jobs"])

    def test_block_unknown_history(self):
        create(self.connect(), "s1")
        create(Store(self.root / "z"), "other")
        with self.assertRaises(Stop):
            self.connect("z")

    def test_no_clear_backup(self):
        with self.assertRaises(Stop):
            gh.seal(self.connect().data, "short")


class Publish(unittest.TestCase):
    def test_refuse_unrelated_repo(self):
        with (
            patch.object(publish, "api", return_value={"login": "demo"}),
            patch.object(
                gh.GitHub,
                "request",
                side_effect=[
                    dict(full_name="demo/studio", private=False, default_branch="main"),
                    {"object": {"sha": "aa"}},
                    {"tree": {"sha": "bb"}, "parents": []},
                    {"tree": [{"path": "work.py"}]},
                ],
            ) as mock,
        ):
            with self.assertRaises(Stop):
                publish.publish("demo/studio", "test", {"README.md": "hello"})
            self.assertEqual(mock.call_count, 4)

    def test_public_creation(self):
        meta = dict(full_name="demo/studio", private=False, default_branch="main")
        with (
            patch.object(publish, "api", side_effect=[{"login": "demo"}, meta]) as api,
            patch.object(
                gh.GitHub,
                "request",
                side_effect=[
                    HttpError(404),
                    meta,
                    {"object": {"sha": "aa"}},
                    {"tree": {"sha": "bb"}, "parents": []},
                    {"tree": [{"path": "README.md"}]},
                    {"size": 5},
                    {"sha": "tree"},
                    {"sha": "commit"},
                    meta,
                    {},
                    {"object": {"sha": "commit"}},
                    {"tree": [{"path": "README.md", "type": "blob"}]},
                    meta,
                ],
            ) as mock,
        ):
            self.assertEqual(
                publish.publish("demo/studio", "test", {"README.md": "ok"}, True), "commit"
            )
            self.assertFalse(api.call_args.kwargs["body"]["private"])
            self.assertFalse(mock.call_args_list[9].args[2]["force"])

    def test_no_private_or_mismatched_destination(self):
        for value in [
            dict(full_name="demo/studio", private=True),
            dict(full_name="someone/project", private=False),
        ]:
            with patch.object(gh.GitHub, "request", return_value=value):
                with self.assertRaises(Stop):
                    gh.GitHub("demo/studio").verify()
