"""The collector stops at the first refusal. No test touches the internet."""

import sys

import httpx
import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from collect import AGENT, Blocked, read  # noqa: E402

URL = "https://site.example/page"
HTML = {"content-type": "text/html; charset=utf-8"}


def site(pages, seen=None):
    def answer(request):
        if seen is not None:
            seen.append(str(request.url))
        assert request.headers["user-agent"] == AGENT
        return pages.get(request.url.path, httpx.Response(404))

    return httpx.MockTransport(answer)


def test_reads_visible_text_only():
    html = "<script>var x=1</script><p>Fee is <b>AED 500</b></p><p>a&amp;b</p>"
    url, text, sha = read(URL, site({"/page": httpx.Response(200, headers=HTML, text=html)}))
    assert (url, text, len(sha)) == (URL, "Fee is AED 500 a&b", 64)


@pytest.mark.parametrize(
    ("pages", "why"),
    [
        ({}, "404"),
        ({"/page": httpx.Response(403)}, "403"),
        ({"/page": httpx.Response(200, headers=HTML, text="Please verify you are human")}, "human check"),
        ({"/page": httpx.Response(200, headers=HTML, text="<script>x</script>")}, "no text"),
        ({"/page": httpx.Response(302, headers={"location": "http://site.example/page"})}, "secure"),
        ({"/page": httpx.Response(302, headers={"location": "/page"})}, "redirects"),
    ],
)
def test_rs02_refusals_stop_collection(pages, why):
    with pytest.raises(Blocked, match=why):
        read(URL, site(pages))


@pytest.mark.parametrize("robots", [httpx.Response(200, text="User-agent: *\nDisallow: /"), httpx.Response(403)])
def test_robots_file_is_obeyed(robots):
    seen = []
    with pytest.raises(Blocked, match="robots"):
        read(URL, site({"/robots.txt": robots, "/page": httpx.Response(200, text="secret")}, seen))
    assert seen == ["https://site.example/robots.txt"]
