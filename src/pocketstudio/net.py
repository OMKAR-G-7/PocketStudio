"""Narrow HTTP client for fixed API routes. Ignore redirects and bound reads."""

import json
from urllib import error, request

from .core import Stop, encode, need

UA = "PocketStudio/0.3 (+https://github.com/OMKAR-G-7/PocketStudio)"


class RefuseRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class HttpError(Stop):
    def __init__(self, code):
        self.code = code
        super().__init__(f"HTTP {code}. Check access, request limits and service availability.")


def fetch(url, *, headers=None, method="GET", body=None, limit=2000000, timeout=25):
    fields = {"User-Agent": UA, **(headers or {})}
    if body is not None:
        fields["Content-Type"] = "application/json"
    req = request.Request(
        url, headers=fields, method=method, data=None if body is None else encode(body)
    )
    try:
        with request.build_opener(RefuseRedirect()).open(req, timeout=timeout) as res:
            data = res.read(limit + 1)
            need(len(data) <= limit, "Response exceeded limit.")
            return data
    except error.HTTPError as e:
        raise HttpError(e.code) from None
    except (OSError, error.URLError):
        raise Stop("Cannot reach provider. Check connection, quota and service status.") from None


def api(url, **kw):
    return json.loads(fetch(url, **kw))
