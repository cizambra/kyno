"""Build the legacy GitHub Pages redirect or full-site fallback artifact."""

import argparse
import json
import shutil
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site"
OUTPUT = ROOT / "pages-site"
OLD = "https://cizambra.github.io/kyno/"
NEW = "https://kyno.epicureandigital.com/"


def redirect_html(destination):
    url = escape(destination, quote=True)
    # Run before the refresh so JavaScript-capable browsers retain search/hash.
    # The instant refresh and link still work if JavaScript is disabled.
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Kyno has moved</title>
  <link rel="canonical" href="{url}">
  <script>
    const destination = new URL({json.dumps(destination)});
    destination.search = window.location.search;
    destination.hash = window.location.hash;
    window.location.replace(destination.href);
  </script>
  <meta http-equiv="refresh" content="0; url={url}">
</head>
<body>
  <p>Kyno has moved. <a href="{url}">Continue to the new website</a>.</p>
</body>
</html>
"""


def build(source=SOURCE, output=OUTPUT, *, mode="redirect"):
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("Source and output must not overlap")
    if mode not in {"redirect", "fallback"}:
        raise ValueError(f"Unknown Pages mode: {mode}")

    redirects = {}
    if mode == "redirect":
        for path in source.rglob("*.html"):
            relative = path.relative_to(source)
            route = relative.as_posix()
            if relative.name == "index.html":
                route = route.removesuffix("index.html")
            redirects[relative] = quote(route, safe="/")
        sitemap = ET.parse(source / "sitemap.xml")
        urls = [loc.text for loc in sitemap.findall(".//{*}loc")]
        if (
            not urls
            or len(urls) != len(set(urls))
            or set(urls) != {OLD + route for route in redirects.values()}
        ):
            raise ValueError("Legacy sitemap and redirect routes must match exactly")

    if output.exists():
        shutil.rmtree(output)
    shutil.copytree(source, output)
    for relative, route in redirects.items():
        (output / relative).write_text(redirect_html(NEW + route), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("redirect", "fallback"), default="redirect")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    build(output=args.output, mode=args.mode)


if __name__ == "__main__":
    main()
