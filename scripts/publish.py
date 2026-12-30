"""One reviewed source tree to a new public repository, no credentials in Git."""

import argparse
import os
import re

from pocketstudio.core import Stop, need
from pocketstudio.github import GitHub
from pocketstudio.net import HttpError, api

DESCRIPTION = "Portable Python and Colab workspace for research, storyboards and resumable Spiral MCP video generation."


def publish(repo, token, files, create=False):
    gh = GitHub(repo, token)
    need(token, "Missing GH_TOKEN.")
    owner, name = repo.split("/")
    user = api("https://api.github.com/user", headers=gh.headers)
    need(
        user["login"].lower() == owner.lower(),
        "Authenticated account does not own this destination.",
    )
    try:
        meta = gh.verify()
    except HttpError as ex:
        if ex.code != 404 or not create:
            raise
        api(
            "https://api.github.com/user/repos",
            method="POST",
            headers=gh.headers,
            body=dict(name=name, private=False, auto_init=True, description=DESCRIPTION),
        )
        meta = gh.verify()
    branch = meta["default_branch"]
    need(re.fullmatch("[a-zA-Z0-9_-]+", branch), "Unsupported branch name.")
    ref = gh.request("/git/ref/heads/" + branch)["object"]["sha"]
    commit = gh.request("/git/commits/" + ref)
    base = commit["tree"]["sha"]
    prev = gh.request("/git/trees/" + base)
    need(
        not prev.get("truncated")
        and [x["path"] for x in prev["tree"]] == ["README.md"]
        and not commit["parents"],
        "Only a new public repo with a single initial README is supported.",
    )
    need(
        gh.request("/contents/README.md")["size"] < 1024, "Preserve existing substantial README."
    )
    tree = [dict(path=p, mode="100644", type="blob", content=t) for p, t in sorted(files.items())]
    tid = gh.request("/git/trees", "POST", dict(base_tree=base, tree=tree))["sha"]
    cid = gh.request(
        "/git/commits",
        "POST",
        dict(message="Release Pocket Studio 0.3.0", tree=tid, parents=[ref]),
    )["sha"]
    gh.verify()
    gh.request("/git/refs/heads/" + branch, "PATCH", dict(sha=cid, force=False))
    need(
        gh.request("/git/ref/heads/" + branch)["object"]["sha"] == cid,
        "Check remote branch manually.",
    )
    check = gh.request("/git/trees/" + tid + "?recursive=1")
    need(
        not check.get("truncated")
        and {x["path"] for x in check["tree"] if x["type"] == "blob"} == set(files),
        "Verify remote tree.",
    )
    gh.verify()
    return cid


def main():
    p = argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("--create", action="store_true")
    p.add_argument("--confirm-public", required=True)
    a = p.parse_args()
    need(a.confirm_public == a.repo, "Confirm the exact owner/name.")
    from release import listing, notebook

    files = listing()
    files["PocketStudio.ipynb"] = notebook(files)
    print("Verified public commit:", publish(a.repo, os.environ.get("GH_TOKEN"), files, a.create))


if __name__ == "__main__":
    try:
        main()
    except Stop as e:
        raise SystemExit(str(e)) from None
    except Exception as e:
        raise SystemExit(
            "Stopped: " + type(e).__name__ + ". Inspect GitHub before retrying."
        ) from None
