"""Optional, authenticated encrypted backup. Never uploads a media file or raw log."""

import hashlib
import json
import os
import re
from base64 import b64decode, b64encode, urlsafe_b64encode

from .core import Stop, encode, need, validate
from .net import HttpError, api

BRANCH = "studio-state"
FILE = "pocketstudio.v3.enc"


def safe_repo(repo):
    need(
        re.fullmatch(r"[a-zA-Z0-9][\w-]{0,38}/[a-zA-Z0-9][\w.-]{0,99}", repo, re.ASCII),
        "Invalid repo. Use owner/name.",
    )
    return repo


def cipher(password, salt):
    from cryptography.fernet import Fernet

    need(
        isinstance(password, str) and 24 <= len(password) <= 256,
        "Use a unique 24+ character random backup passphrase.",
    )
    key = hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=67108864, dklen=32
    )
    return Fernet(urlsafe_b64encode(key))


def seal(data, password):
    salt = os.urandom(16)
    return b"PS03" + salt + cipher(password, salt).encrypt(encode(validate(data)))


def unseal(raw, password):
    need(raw[:4] == b"PS03", "Wrong backup format.")
    from cryptography.fernet import InvalidToken

    try:
        return validate(json.loads(cipher(password, raw[4:20]).decrypt(raw[20:])))
    except (InvalidToken, ValueError):
        raise Stop("Backup key mismatch or damaged data. Do not overwrite the remote.") from None


class GitHub:
    def __init__(self, repo, token=""):
        self.repo = safe_repo(repo)
        self.headers = {"Accept": "application/vnd.github+json"}
        if token:
            self.headers["Authorization"] = "Bearer " + token

    def request(self, path="", method="GET", body=None):
        return api(
            "https://api.github.com/repos/" + self.repo + path,
            method=method,
            headers=self.headers,
            body=body,
        )

    def verify(self):
        meta = self.request()
        need(
            meta.get("full_name", "").lower() == self.repo.lower()
            and meta.get("private") is False,
            "Expected the exact public repo.",
        )
        return meta


class Backup(GitHub):
    def __init__(self, repo, password, token=""):
        super().__init__(repo, token)
        self.password = password
        self.version = None
        self.branch = False
        self.default = None

    def load(self):
        self.default = self.verify()["default_branch"]
        try:
            self.request("/git/ref/heads/" + BRANCH)
        except HttpError as e:
            if e.code == 404:
                return None, None
            raise
        self.branch = True
        try:
            row = self.request("/contents/" + FILE + "?ref=" + BRANCH)
        except HttpError as e:
            if e.code == 404:
                return None, None
            raise
        self.version = row["sha"]
        return self.version, unseal(b64decode(row["content"]), self.password)

    def save(self, data):
        need("Authorization" in self.headers and self.default, "No authenticated backup session.")
        encrypted = seal(data, self.password)
        if not self.branch:
            start = self.request("/git/ref/heads/" + self.default)["object"]["sha"]
            self.request("/git/refs", "POST", {"ref": "refs/heads/" + BRANCH, "sha": start})
            self.branch = True
        body = dict(
            branch=BRANCH,
            message="Checkpoint encrypted workspace",
            content=b64encode(encrypted).decode(),
        )
        if self.version:
            body["sha"] = self.version
        try:
            self.version = self.request("/contents/" + FILE, "PUT", body)["content"]["sha"]
        except HttpError as e:
            if e.code in (409, 422):
                raise Stop(
                    "Concurrent write. Local state saved. Inspect backup in a new folder."
                ) from None
            raise
