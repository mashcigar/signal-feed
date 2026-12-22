"""One polite HTTP GET. Returns (status, text). Status is None when the network failed,
so a caller can tell "the source is down" from "the source says there is nothing here"."""

import time
import urllib.error
import urllib.parse
import urllib.request

_last = {}


def get(url, user_agent, min_interval=0.4, timeout=20, retries=2):
    host = urllib.parse.urlsplit(url).netloc
    for attempt in range(retries + 1):
        wait = _last.get(host, 0) + min_interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": user_agent})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * 2**attempt)
                continue
            return e.code, ""
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt < retries:
                time.sleep(2**attempt)
                continue
            return None, ""
