#!/usr/bin/env python3
"""Check internal links in a built MkDocs site.

External URLs are reported and not fetched. A missing local file or a
fragment that does not match an id in the target page is a failure.
"""

from __future__ import annotations

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key: value for key, value in attrs if value is not None}
        if "id" in data:
            self.ids.add(data["id"])
        if tag == "a" and "href" in data:
            self.refs.append(("href", data["href"]))
        if tag in {"img", "script", "source"} and "src" in data:
            self.refs.append(("src", data["src"]))


def is_external(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https", "mailto", "tel", "javascript", "data"}


def resolve_target(page: Path, site: Path, url: str) -> tuple[Path | None, str]:
    parsed = urlparse(url)
    fragment = unquote(parsed.fragment)
    path = unquote(parsed.path)
    if not path:
        return page, fragment
    if path.startswith("/"):
        target = (site / path.lstrip("/")).resolve()
    else:
        target = (page.parent / path).resolve()
    if target.is_dir():
        target = target / "index.html"
    elif not target.suffix:
        index = target / "index.html"
        if index.is_file():
            target = index
        elif Path(str(target) + ".html").is_file():
            target = Path(str(target) + ".html")
    return target, fragment


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python tools/check_links.py site", file=sys.stderr)
        return 2
    site = Path(sys.argv[1]).resolve()
    if not site.is_dir():
        print(f"site directory not found: {site}", file=sys.stderr)
        return 2

    pages = sorted(site.rglob("*.html"))
    parsed: dict[Path, PageParser] = {}
    for page in pages:
        parser = PageParser()
        parser.feed(page.read_text(encoding="utf-8", errors="replace"))
        parsed[page.resolve()] = parser

    missing: list[str] = []
    external = 0
    checked = 0
    for page, parser in parsed.items():
        for kind, url in parser.refs:
            if not url or url.startswith("#") and kind == "src":
                continue
            if is_external(url):
                external += 1
                continue
            checked += 1
            target, fragment = resolve_target(page, site, url)
            if target is None or not target.is_file():
                missing.append(f"{page.relative_to(site)} {kind} -> {url}")
                continue
            if fragment and target in parsed and fragment not in parsed[target].ids:
                missing.append(f"{page.relative_to(site)} {kind} -> {url} (no id {fragment})")

    print(f"pages {len(pages)} internal {checked} external {external} missing {len(missing)}")
    for item in missing:
        print(item)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
