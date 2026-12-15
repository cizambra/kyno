"""Build an isolated Netlify copy; leave GitHub Pages source unchanged."""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site"
OUTPUT = ROOT / "netlify-site"
OLD = "https://cizambra.github.io/kyno/"
NEW = "https://kyno.epicureandigital.com/"


def build():
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    shutil.copytree(SOURCE, OUTPUT)
    for path in OUTPUT.rglob("*"):
        if path.suffix in {".html", ".xml", ".js", ".css"}:
            content = path.read_text(encoding="utf-8")
            content = content.replace(OLD, NEW)
            content = content.replace('"/kyno/', '"/')
            content = content.replace("'/kyno/", "'/")
            path.write_text(content, encoding="utf-8")
    # Preview hosts must not compete with the canonical production domain.
    (OUTPUT / "_headers").write_text(
        "https://kyno-h6rz.netlify.app/*\n  X-Robots-Tag: noindex\n",
        encoding="utf-8",
    )
    (OUTPUT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nSitemap: " + NEW + "sitemap.xml\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    build()
