"""Read-only public website verification; never deploys or changes DNS."""

import argparse
import time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit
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


def read_sitemap(body):
    return [node.text for node in ET.fromstring(body).findall(".//{*}loc")]


def verify_redirect_artifact(base, artifact):
    """Check the exact built redirect pages and untouched legacy assets over HTTPS."""
    base = base.rstrip("/") + "/"
    if urlsplit(base).scheme != "https":
        raise ValueError("An HTTPS origin is required")
    if not (artifact / "index.html").is_file() or not (artifact / "sitemap.xml").is_file():
        raise ValueError("Missing Pages redirect artifact")
    for path in sorted(artifact.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(artifact).as_posix()
        if path.name == "index.html":
            relative = relative.removesuffix("index.html")
        url = urljoin(base, quote(relative, safe="/"))
        body, final, _ = fetch(url)
        if final != url or body != path.read_bytes():
            raise ValueError(f"Published redirect artifact differs: {url}")
        print(f"OK {url}")


def verify(base, expected_urls=None):
    base = base.rstrip("/") + "/"
    if urlsplit(base).scheme != "https":
        raise ValueError("An HTTPS origin is required")
    sitemap, final, _ = fetch(urljoin(base, "sitemap.xml"))
    if final != urljoin(base, "sitemap.xml"):
        raise ValueError(f"Unexpected sitemap destination: {final}")
    urls = read_sitemap(sitemap)
    required = {urljoin(base, path) for path in ("", "faq/", "docs/", "demo/", "constitution/")}
    if not required.issubset(urls) or len(urls) != len(set(urls)):
        raise ValueError("Sitemap is missing required routes or contains duplicate URLs")
    if expected_urls is not None and set(urls) != expected_urls:
        raise ValueError("Production sitemap does not match the legacy routes being migrated")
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
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--redirect-artifact", type=Path)
    modes.add_argument("--expected-legacy-sitemap", type=Path)
    args = parser.parse_args()
    expected_urls = None
    if args.expected_legacy_sitemap:
        old = "https://cizambra.github.io/kyno/"
        legacy_urls = read_sitemap(args.expected_legacy_sitemap.read_bytes())
        if any(not url or not url.startswith(old) for url in legacy_urls):
            parser.error("Unexpected legacy sitemap origin")
        expected_urls = {
            urljoin(args.base.rstrip("/") + "/", url.removeprefix(old)) for url in legacy_urls
        }
    for attempt in range(args.attempts):
        try:
            if args.redirect_artifact:
                verify_redirect_artifact(args.base, args.redirect_artifact)
            else:
                verify(args.base, expected_urls)
            return
        except (OSError, ValueError, ET.ParseError) as exc:
            if attempt + 1 == args.attempts:
                raise SystemExit(str(exc)) from exc
            print(f"Attempt {attempt + 1} failed: {exc}; retrying", flush=True)
            time.sleep(10)


if __name__ == "__main__":
    main()
