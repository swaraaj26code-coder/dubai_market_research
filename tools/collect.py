"""Read public pages politely, and re-check stored quotes. A development tool: the web app never uses it.

python tools/collect.py read URL [word ...]   print the page text, or only the parts around the words
python tools/collect.py recheck               confirm that every stored quote is still on its page
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

sys.path.insert(0, str(Path(__file__).parents[1]))
from dvi.check import quote_problem  # noqa: E402

AGENT = "evidence-checker/1.0"
MAX_BYTES = 10_000_000
_BLOCK = re.compile(r"captcha|verify (that )?you are (a )?human|access denied|enable javascript and cookies"
                    r"|unusual traffic|please log ?in|sign in to continue", re.IGNORECASE)  # fmt: skip


class Blocked(Exception):
    """The site does not want automated visits, or cannot be read. Never worked around."""


class _Text(HTMLParser):
    SKIP = ("script", "style", "template", "svg")
    BLOCK = ("p", "div", "br", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "section", "article", "table")

    def __init__(self):
        super().__init__()
        self.parts, self.skipping = [], 0

    def handle_starttag(self, tag, attrs):
        self.skipping += tag in self.SKIP
        if tag in self.BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skipping:
            self.skipping -= 1
        if tag in self.BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(data)


def html_text(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts)


def _get(client: httpx.Client, url: str) -> tuple[httpx.Response, bytes]:
    data = b""
    with client.stream("GET", url) as r:
        for chunk in r.iter_bytes():
            data += chunk
            if len(data) > MAX_BYTES:
                raise Blocked("larger than 10 MB")
    return r, data


def _robots_allow(client: httpx.Client, url: str) -> bool:
    robots = urljoin(url, "/robots.txt")
    for _ in range(3):
        r, data = _get(client, robots)
        if not r.is_redirect:
            break
        robots = urljoin(robots, r.headers["location"])
    if r.status_code in (401, 403, 429) or r.status_code >= 500:
        return False
    if r.status_code != 200:
        return True
    rules = RobotFileParser()
    rules.parse(data.decode("utf-8", "replace").splitlines())
    return rules.can_fetch(AGENT, url)


def read(url: str, transport: httpx.BaseTransport | None = None) -> tuple[str, str, str]:
    """Final address, plain text and content hash. Stops at the first refusal."""
    try:
        trusted = ssl.create_default_context()  # the computer's own certificate list
        with httpx.Client(headers={"User-Agent": AGENT}, timeout=25, transport=transport, verify=trusted) as client:
            for _ in range(5):
                if urlsplit(url).scheme != "https":
                    raise Blocked("not a secure address")
                if not _robots_allow(client, url):
                    raise Blocked("the site's robots file does not allow it")
                r, data = _get(client, url)
                if not r.is_redirect:
                    break
                url = urljoin(url, r.headers["location"])
            else:
                raise Blocked("too many redirects")
    except httpx.HTTPError as e:
        raise Blocked(f"could not be reached ({type(e).__name__})") from None
    if r.status_code != 200:
        raise Blocked(f"answered with code {r.status_code}")
    if data[:5] == b"%PDF-":
        from pypdf import PdfReader

        text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(data)).pages)
    else:
        text = html_text(data.decode(r.encoding or "utf-8", "replace"))
    text = " ".join(text.split())
    if len(text) < 3000 and _BLOCK.search(text):
        raise Blocked("showed a login or human check")
    if not text:
        raise Blocked("no text found")
    return url, text, hashlib.sha256(data).hexdigest()


def _recheck_site(items: list[tuple[str, dict]]) -> list[str]:
    out, pages = [], {}
    for claim_id, e in items:
        url = e["url"]
        if url not in pages:
            if pages:
                time.sleep(2)
            try:
                pages[url] = read(url)[1]
            except Blocked as why:
                pages[url] = why
        page = pages[url]
        why = str(page) if isinstance(page, Blocked) else quote_problem(e["excerpt"], page)
        out.append(f"{claim_id} {'OK ' if not why else 'CHECK'} {url}{f' ({why})' if why else ''}")
    return out


def recheck() -> int:
    claims = json.loads((Path(__file__).parents[1] / "dvi" / "data" / "claims.json").read_text("utf-8"))
    sites: dict[str, list] = {}
    for c in claims:
        for e in c["evidence"]:
            sites.setdefault(urlsplit(e["url"]).hostname, []).append((c["id"], e))
    with ThreadPoolExecutor(8) as pool:
        lines = sorted(line for result in pool.map(_recheck_site, sites.values()) for line in result)
    print("\n".join(lines))
    return int(any(" CHECK " in line for line in lines))


def main(args: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if args == ["recheck"]:
        return recheck()
    if len(args) < 2 or args[0] != "read":
        print(__doc__)
        return 2
    try:
        url, text, sha = read(args[1])
    except Blocked as e:
        print(f"BLOCKED {args[1]}: {e}")
        return 1
    print(f"== {url}\n== {len(text)} characters, sha256 {sha}")
    if len(args) == 2:
        print(text[:6000])
    last = -1
    for m in re.finditer("|".join(map(re.escape, args[2:])), text, re.IGNORECASE) if len(args) > 2 else ():
        if m.start() > last:
            last = m.end() + 220
            print("…", text[max(0, m.start() - 160) : last])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
