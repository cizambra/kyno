"""Read-only public website verification; never deploys or changes DNS."""

import argparse
import time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen


class Page(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.canonical = []
        self.feed(body)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical.append(attrs.get("href"))


def fetch(url):
    with urlopen(url, timeout=20) as response:
        if response.status != 200 or urlsplit(response.url).scheme != "https":
            raise ValueError(f"Unexpected response: {response.status} {response.url}")
        return response.read(), response.url, response.headers


def verify(base):
    base = base.rstrip("/") + "/"
    if urlsplit(base).scheme != "https":
        raise ValueError("An HTTPS origin is required")
    sitemap, final, _ = fetch(urljoin(base, "sitemap.xml"))
    if final != urljoin(base, "sitemap.xml"):
        raise ValueError(f"Unexpected sitemap destination: {final}")
    urls = [node.text for node in ET.fromstring(sitemap).findall(".//{*}loc")]
    required = {urljoin(base, path) for path in ("", "faq/", "docs/", "demo/", "constitution/")}
    if not required.issubset(urls) or len(urls) != len(set(urls)):
        raise ValueError("Sitemap is missing required routes or contains duplicate URLs")
    for url in urls:
        if not url.startswith(base):
            raise ValueError(f"Unexpected sitemap origin: {url}")
        body, final, headers = fetch(url)
        if final != url or Page(body.decode()).canonical != [url]:
            raise ValueError(f"Wrong page or canonical: {url}")
        if "noindex" in headers.get("X-Robots-Tag", "").lower():
            raise ValueError(f"Production page is noindex: {url}")
        print(f"OK {url}")
    for path, marker in {
        "": b"Kyno",
        "docs/": b"Kyno documentation",
        "style.css": b"--bg:",
        "main.js": b"prefers-reduced-motion",
        "mark.svg": b"<svg",
        "assets/social-preview.png": b"\x89PNG\r\n\x1a\n",
    }.items():
        body, final, _ = fetch(urljoin(base, path))
        if final != urljoin(base, path) or marker not in body:
            raise ValueError(f"Unexpected content: {path}")
    if urlsplit(base).path == "/":
        for path in ("", "docs/", "style.css"):
            body, final, _ = fetch(urljoin(base, "kyno/" + path))
            if final != urljoin(base, path) or not body:
                raise ValueError(f"Legacy prefix failed: {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("--attempts", type=int, default=1, choices=range(1, 6))
    args = parser.parse_args()
    for attempt in range(args.attempts):
        try:
            verify(args.base)
            return
        except (OSError, ValueError, ET.ParseError) as exc:
            if attempt + 1 == args.attempts:
                raise SystemExit(str(exc)) from exc
            print(f"Attempt {attempt + 1} failed: {exc}; retrying", flush=True)
            time.sleep(10)


if __name__ == "__main__":
    main()
