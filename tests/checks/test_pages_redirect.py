"""Legacy Pages redirects are complete, reversible, and do not duplicate tracking."""

import runpy
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OLD = "https://cizambra.github.io/kyno/"
NEW = "https://kyno.epicureandigital.com/"


class Redirect(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.canonical = []
        self.refresh = []
        self.links = []
        self.external_scripts = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical.append(attrs["href"])
        if tag == "meta" and attrs.get("http-equiv") == "refresh":
            self.refresh.append(attrs["content"])
        if tag == "a":
            self.links.append(attrs["href"])
        if tag == "script" and ("src" in attrs or "data-website-id" in attrs):
            self.external_scripts.append(attrs)


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def builder():
    return runpy.run_path(str(ROOT / "site-src" / "build-pages.py"))["build"]


def test_every_legacy_route_redirects_to_its_equivalent_without_tracking(tmp_path):
    source = ROOT / "site"
    output = tmp_path / "pages"
    before = snapshot(source)
    builder()(source, output)
    after = snapshot(output)
    assert snapshot(source) == before
    assert set(before) == set(after)
    sitemap = ET.fromstring(before[Path("sitemap.xml")])
    urls = {loc.text for loc in sitemap.findall(".//{*}loc")}
    assert urls
    for path, contents in after.items():
        if path.suffix != ".html":
            assert contents == before[path], path
            continue
        route = path.as_posix().removesuffix("index.html")
        assert OLD + route in urls
        page = Redirect(contents.decode())
        assert page.canonical == [NEW + route]
        assert page.refresh == ["0; url=" + NEW + route]
        assert page.links == [NEW + route]
        assert not page.external_scripts
        assert b"umami" not in contents
    assert urls == {
        OLD + path.as_posix().removesuffix("index.html")
        for path in before
        if path.suffix == ".html"
    }


def test_fallback_export_restores_original_site_byte_for_byte(tmp_path):
    source = ROOT / "site"
    output = tmp_path / "pages"
    build = builder()
    build(source, output)
    assert snapshot(output) != snapshot(source)
    (output / "stale.txt").write_text("stale")
    build(source, output, mode="fallback")
    assert snapshot(output) == snapshot(source)
    build(source, output, mode="redirect")
    assert snapshot(output) != snapshot(source)


def test_missing_sitemap_route_fails_before_deleting_existing_output(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "sitemap.xml").write_text(
        f"<urlset><url><loc>{OLD}</loc></url><url><loc>{OLD}missing/</loc></url></urlset>"
    )
    (source / "index.html").write_text("original")
    output = tmp_path / "output"
    output.mkdir()
    (output / "keep.txt").write_text("existing")
    with pytest.raises(ValueError, match="sitemap"):
        builder()(source, output)
    assert (output / "keep.txt").read_text() == "existing"


def test_export_rejects_source_as_output():
    with pytest.raises(ValueError, match="overlap"):
        builder()(ROOT / "site", ROOT / "site")


def test_published_artifact_checker_accepts_exact_pages_and_assets_and_rejects_stale_html(tmp_path):
    output = tmp_path / "pages"
    builder()(ROOT / "site", output)
    verify = runpy.run_path(str(ROOT / "site-src" / "verify-website.py"))[
        "verify_redirect_artifact"
    ]
    visited = set()

    def fetch(url):
        assert url.startswith(OLD)
        path = output / url.removeprefix(OLD)
        if path.is_dir():
            path /= "index.html"
        visited.add(path.relative_to(output))
        return path.read_bytes(), url, {}

    verify.__globals__["fetch"] = fetch
    verify(OLD, output)
    assert visited == set(snapshot(output))

    def stale_fetch(url):
        if url == OLD + "docs/":
            return b"<html>stale fallback content</html>", url, {}
        return fetch(url)

    verify.__globals__["fetch"] = stale_fetch
    with pytest.raises(ValueError, match="Published redirect artifact differs"):
        verify(OLD, output)


def test_destination_preflight_refuses_a_sitemap_without_all_legacy_routes():
    verify = runpy.run_path(str(ROOT / "site-src" / "verify-website.py"))["verify"]
    sitemap = (ROOT / "site" / "sitemap.xml").read_text().replace(OLD, NEW)

    def fetch(url):
        assert url == NEW + "sitemap.xml"
        return sitemap.encode(), url, {}

    verify.__globals__["fetch"] = fetch
    expected_urls = {loc.text for loc in ET.fromstring(sitemap).findall(".//{*}loc")}
    expected_urls.add(NEW + "future-guide/")
    with pytest.raises(ValueError, match="Production sitemap does not match"):
        verify(NEW, expected_urls)
