"""Build an isolated Netlify copy; leave GitHub Pages source unchanged."""

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site"
OUTPUT = ROOT / "netlify-site"
OLD = "https://cizambra.github.io/kyno/"
NEW = "https://kyno.epicureandigital.com/"


def build(source=SOURCE, output=OUTPUT, *, context=None):
    if context is None:
        context = os.environ.get("CONTEXT", "local")
    if output.exists():
        shutil.rmtree(output)
    shutil.copytree(source, output)
    for path in output.rglob("*"):
        if path.is_file() and path.suffix in {".html", ".xml", ".js", ".css"}:
            content = path.read_text(encoding="utf-8")
            content = content.replace(OLD, NEW)
            content = content.replace('"/kyno/', '"/')
            content = content.replace("'/kyno/", "'/")
            path.write_text(content, encoding="utf-8")
    # Netlify header rules match paths, not individual hostnames. A preview
    # build must not compete with production; production must remain indexable.
    if context != "production":
        (output / "_headers").write_text("/*\n  X-Robots-Tag: noindex\n", encoding="utf-8")
    (output / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nSitemap: " + NEW + "sitemap.xml\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    build()
