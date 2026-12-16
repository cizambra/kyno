"""The two website exports retain routes, assets, analytics and discovery metadata."""

import json
import runpy
import tomllib
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
OLD = "https://cizambra.github.io/kyno/"
NEW = "https://kyno.epicureandigital.com/"


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.canonicals = []
        self.links = []
        self.analytics = []
        self.ids = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.links.extend(attrs[key] for key in ("href", "src") if key in attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs["href"])
        if tag == "script" and "data-website-id" in attrs:
            self.analytics.append(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def builder():
    return runpy.run_path(str(ROOT / "site-src" / "build-netlify.py"))["build"]


def test_given_parallel_exports_when_building_then_source_and_payloads_are_unchanged(tmp_path):
    source = tmp_path / "site"
    source.mkdir()
    (source / "index.html").write_text(
        f'<link rel="canonical" href="{OLD}"><a href="/kyno/docs/">Docs</a>'
        '<script src="https://cloud.umami.is/script.js" data-website-id="test"></script>'
    )
    (source / "recording.json").write_text('{"version": 2}')
    (source / "asset.png").write_bytes(b"\x89PNG\x00")
    output = tmp_path / "output"
    before = snapshot(source)
    builder()(source, output, context="production")
    after = snapshot(output)
    assert snapshot(source) == before
    assert after[Path("recording.json")] == before[Path("recording.json")]
    assert after[Path("asset.png")] == before[Path("asset.png")]
    page = Page((output / "index.html").read_text())
    assert page.canonicals == [NEW]
    assert "/docs/" in page.links
    assert page.analytics == Page((source / "index.html").read_text()).analytics
    assert not (output / "_headers").exists()
    assert f"Sitemap: {NEW}sitemap.xml" in (output / "robots.txt").read_text()


@pytest.mark.parametrize("context", ["deploy-preview", "branch-deploy", "local"])
def test_given_nonproduction_context_when_building_then_noindex_does_not_leak(tmp_path, context):
    source = tmp_path / "site"
    source.mkdir()
    output = tmp_path / "output"
    build = builder()
    build(source, output, context=context)
    assert (output / "_headers").read_text() == "/*\n  X-Robots-Tag: noindex\n"
    build(source, output, context="production")
    assert not (output / "_headers").exists()


def test_given_real_site_when_exporting_then_routes_and_canonicals_are_consistent(tmp_path):
    source = ROOT / "site"
    output = tmp_path / "output"
    before = snapshot(source)
    builder()(source, output, context="production")
    assert snapshot(source) == before
    assert set(before).issubset(snapshot(output))
    pages = {p: Page(p.read_text()) for p in output.rglob("*.html")}
    assert pages, "Expected real committed website pages"
    sitemap = [node.text for node in ET.parse(output / "sitemap.xml").findall(".//{*}loc")]
    assert len(sitemap) == len(set(sitemap))
    assert set(sitemap) == {url for page in pages.values() for url in page.canonicals}
    for path, page in pages.items():
        rel = path.relative_to(output)
        old_page = Page((source / rel).read_text())
        assert page.canonicals == [url.replace(OLD, NEW) for url in old_page.canonicals]
        assert len(page.canonicals) == 1 and page.canonicals[0].startswith(NEW)
        assert page.analytics == old_page.analytics, path
        assert OLD not in path.read_text(), path
        assert len(page.ids) == len(set(page.ids)), path
        for link in page.links:
            target_url = urlsplit(urljoin(page.canonicals[0], link))
            if target_url.netloc != urlsplit(NEW).netloc:
                continue
            assert not target_url.path.startswith("/kyno/"), (path, link)
            target = output / unquote(target_url.path.lstrip("/"))
            if target.is_dir():
                target /= "index.html"
            assert target.is_file(), (path, link)
            if target_url.fragment and target in pages:
                assert unquote(target_url.fragment) in pages[target].ids, (path, link)
    for rel, payload in before.items():
        if rel.suffix not in {".html", ".xml", ".js", ".css"}:
            assert (output / rel).read_bytes() == payload, rel
    config = tomllib.loads((ROOT / "netlify.toml").read_text())
    assert config["build"]["publish"] == "netlify-site"
    assert {tuple(rule[k] for k in ("from", "to", "status")) for rule in config["redirects"]} >= {
        ("/kyno", "/", 301),
        ("/kyno/*", "/:splat", 301),
    }


def test_given_discovery_metadata_when_reading_then_homepage_and_package_identity_match():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    manifest = json.loads((ROOT / "server.json").read_text())
    readme = (ROOT / "README.md").read_text()
    assert project["urls"]["Homepage"] == manifest["websiteUrl"] == NEW
    assert OLD not in readme
    assert f"({NEW})" in readme and f"({NEW}faq/)" in readme
    assert manifest["name"] == "io.github.cizambra/kyno"
    assert f"<!-- mcp-name: {manifest['name']} -->" in readme
    assert manifest["version"] == project["version"]
    package = manifest["packages"][0]
    assert package["identifier"] == project["name"] == "kyno"
    assert package["version"] == project["version"]
    assert package["registryType"] == "pypi"
    assert package["transport"] == {"type": "stdio"}
    assert project["scripts"]["kyno"] == "kyno.cli:app"
