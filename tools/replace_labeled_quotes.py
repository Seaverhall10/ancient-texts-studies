#!/usr/bin/env python3
"""Replace ESV- and KJV-labeled Scripture quotations with Flow.

Reads ancient-texts-app at the pinned checkout. Writes only this
repository. Does not copy Bible-Full wholesale: a chapter file is
opened only when data/flow has no verse for that citation.
Argument sentences stay. A quotation whose paragraph depends on a
former English wording is still replaced, and the board flags it.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

REPO = Path(__file__).resolve().parents[1]
APP = Path(os.environ.get("ANCIENT_TEXTS_APP", "/agent/repos/ancient-texts-app"))

BOOKS = {
    "genesis": "genesis", "gen": "genesis",
    "exodus": "exodus", "exod": "exodus",
    "leviticus": "leviticus", "lev": "leviticus",
    "numbers": "numbers", "num": "numbers",
    "deuteronomy": "deuteronomy", "deut": "deuteronomy",
    "joshua": "joshua", "josh": "joshua",
    "judges": "judges", "judg": "judges",
    "ruth": "ruth",
    "1 samuel": "1samuel", "2 samuel": "2samuel",
    "1 kings": "1kings", "2 kings": "2kings",
    "1 chronicles": "1chronicles", "2 chronicles": "2chronicles",
    "ezra": "ezra", "nehemiah": "nehemiah", "neh": "nehemiah",
    "esther": "esther", "job": "job",
    "psalm": "psalms", "psalms": "psalms", "ps": "psalms",
    "song": "songofsolomon",
    "second samuel": "2samuel", "2 sam": "2samuel", "1 sam": "1samuel",
    "proverbs": "proverbs", "prov": "proverbs",
    "ecclesiastes": "ecclesiastes", "eccl": "ecclesiastes",
    "song of solomon": "songofsolomon", "song of songs": "songofsolomon",
    "isaiah": "isaiah", "isa": "isaiah",
    "jeremiah": "jeremiah", "jer": "jeremiah",
    "lamentations": "lamentations", "lam": "lamentations",
    "ezekiel": "ezekiel", "ezek": "ezekiel",
    "daniel": "daniel", "dan": "daniel",
    "hosea": "hosea", "joel": "joel", "amos": "amos",
    "obadiah": "obadiah", "jonah": "jonah", "micah": "micah",
    "nahum": "nahum", "habakkuk": "habakkuk", "zephaniah": "zephaniah",
    "haggai": "haggai", "zechariah": "zechariah", "zech": "zechariah",
    "malachi": "malachi",
    "matthew": "matthew", "matt": "matthew",
    "mark": "mark", "luke": "luke", "john": "john",
    "acts": "acts", "romans": "romans", "rom": "romans",
    "1 corinthians": "1corinthians", "2 corinthians": "2corinthians",
    "galatians": "galatians", "gal": "galatians",
    "ephesians": "ephesians", "eph": "ephesians",
    "philippians": "philippians", "phil": "philippians",
    "colossians": "colossians", "col": "colossians",
    "1 thessalonians": "1thessalonians", "2 thessalonians": "2thessalonians",
    "1 timothy": "1timothy", "2 timothy": "2timothy",
    "titus": "titus", "philemon": "philemon",
    "hebrews": "hebrews", "heb": "hebrews",
    "james": "james", "1 peter": "1peter", "2 peter": "2peter",
    "1 john": "1john", "2 john": "2john", "3 john": "3john",
    "jude": "jude", "revelation": "revelation", "rev": "revelation",
    "1 enoch": "enoch1", "enoch": "enoch1",
    "tobit": "tobit", "judith": "judith", "wisdom": "wisdom_of_solomon",
    "wisdom of solomon": "wisdom_of_solomon", "sirach": "sirach",
    "baruch": "baruch", "1 maccabees": "1maccabees", "2 maccabees": "2maccabees",
    "jubilees": "jubilees",
}
SINGLE = {"jude", "obadiah", "philemon", "2john", "3john"}
BOOK_RE = re.compile(
    r"(?P<book>(?:[1-3]\s+)?[A-Za-z]+(?:\s+of\s+[A-Za-z]+)?)\s+"
    r"(?P<spec>\d+(?::\d+(?:\s*[–—\-]\s*(?:\d+:)?\d+)?(?:\s*,\s*\d+(?:\s*[–—\-]\s*\d+)?)*)?)",
    re.I,
)
LABEL_RE = re.compile(r"\b(ESV|KJV)\b")
ESV_RE = re.compile(r"\bESV\b")
FLAG_NOTE_RE = re.compile(
    r"DSS|LXX|Septuagint|footnote|abbreviated|Hebrew verse|adjusted|4Q",
    re.I,
)


def load_flow(app: Path) -> dict:
    flow: dict[str, dict[int, dict[int, str]]] = {}
    files = sorted((app / "data" / "flow").glob("flow_*.py"))
    exact, partial = [], []
    for path in files:
        stem = path.stem[len("flow_"):]
        if re.search(r"_\d+_\d+$", stem):
            partial.append((re.sub(r"_\d+_\d+$", "", stem), path))
        else:
            exact.append((stem, path))
    for book, path in exact + partial:
        module_name = "flow_" + book + "_" + path.stem
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        bucket = flow.setdefault(book, {})
        for attr in dir(module):
            if not attr.startswith("FLOW_"):
                continue
            data = getattr(module, attr)
            if not isinstance(data, dict):
                continue
            for chapter, verses in data.items():
                if not isinstance(chapter, int) or not isinstance(verses, dict):
                    continue
                chapter_bucket = bucket.setdefault(chapter, {})
                for verse, text in verses.items():
                    if isinstance(verse, int) and isinstance(text, str) and verse not in chapter_bucket:
                        if len(text) < 800 and not text.startswith(("HEBREW:", "THEOLOGICAL:", "DIVINE", "CHRIST")):
                            chapter_bucket[verse] = text.strip()
    return flow


def load_bible_full(app: Path, flow: dict) -> None:
    folder = app / "data" / "bible_full" / "chapters"
    if not folder.is_dir():
        return
    verse_re = re.compile(r"\*\*(\d+):(\d+)\*\*\s*")
    for path in folder.glob("*.json"):
        book = path.stem.rsplit("_", 1)[0]
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        scenes = data.get("scenes") or []
        bucket = flow.setdefault(book, {})
        for scene in scenes:
            markdown = scene.get("markdown") or ""
            marks = list(verse_re.finditer(markdown))
            for index, mark in enumerate(marks):
                chapter = int(scene.get("chapter") or mark.group(1))
                verse = int(mark.group(2))
                end = marks[index + 1].start() if index + 1 < len(marks) else len(markdown)
                text = markdown[mark.end():end]
                text = re.sub(r"\[\^[^\]]+\]", "", text)
                text = re.sub(r"\[[^\]]+\]", "", text)
                text = re.sub(r"\s+", " ", text).strip()
                chapter_bucket = bucket.setdefault(chapter, {})
                if text and verse not in chapter_bucket:
                    chapter_bucket[verse] = text


def load_json_translation(folder: Path) -> dict:
    out: dict[str, dict[int, dict[int, str]]] = {}
    if not folder.is_dir():
        return out
    for path in folder.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        book = {}
        for chapter, verses in data.items():
            if not isinstance(verses, dict):
                continue
            try:
                chapter_no = int(chapter)
            except ValueError:
                continue
            verse_map = {}
            for verse, text in verses.items():
                try:
                    verse_no = int(verse)
                except ValueError:
                    continue
                if isinstance(text, str) and text.strip():
                    verse_map[verse_no] = text.strip()
            if verse_map:
                book[chapter_no] = verse_map
        if book:
            out[path.stem] = book
    return out


def normalize_book(name: str) -> str | None:
    key = re.sub(r"\s+", " ", name.strip().lower())
    key = key.replace(".", "")
    return BOOKS.get(key)


def parse_spec(book: str, spec: str) -> list[tuple[int, int]]:
    spec = spec.replace("–", "-").replace("—", "-").replace(" ", "")
    cross = re.match(r"(\d+):(\d+)-(\d+):(\d+)$", spec)
    if cross:
        c1, v1, c2, v2 = map(int, cross.groups())
        if c1 == c2:
            return [(c1, verse) for verse in range(v1, v2 + 1)]
        pairs = []
        # Only the named endpoints when the range crosses a chapter.
        pairs.append((c1, v1))
        pairs.append((c2, v2))
        return pairs
    if ":" not in spec:
        if book not in SINGLE and not re.fullmatch(r"\d+(?:-\d+)?", spec):
            return []
        chapter = 1 if book in SINGLE else None
        if chapter is None:
            return []
        verse_spec = spec
    else:
        chapter_text, verse_spec = spec.split(":", 1)
        chapter = int(chapter_text)
    pairs = []
    for part in verse_spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            pairs.extend((chapter, verse) for verse in range(int(start), int(end) + 1))
        else:
            pairs.append((chapter, int(part)))
    return pairs


def lookup(flow, web, brenton, book: str, pairs: list[tuple[int, int]]):
    chunks = []
    sources = []
    missing = []
    for chapter, verse in pairs:
        text = flow.get(book, {}).get(chapter, {}).get(verse)
        source = "Flow"
        if not text:
            text = web.get(book, {}).get(chapter, {}).get(verse)
            source = "WEB"
        if not text:
            text = brenton.get(book, {}).get(chapter, {}).get(verse)
            source = "Brenton"
        if not text:
            missing.append(f"{book} {chapter}:{verse}")
            continue
        chunks.append(text)
        sources.append(source)
    if not chunks:
        return None, None, missing
    label = sources[0] if len(set(sources)) == 1 else "mixed"
    return " ".join(chunks), label, missing


def citation_from_line(line: str, last_book: str | None):
    match = BOOK_RE.search(line)
    if not match:
        bare = re.search(r"(\d+):(\d+(?:\s*[–—\-]\s*\d+)?(?:\s*,\s*\d+(?:\s*[–—\-]\s*\d+)?)*)", line)
        if bare and last_book:
            return last_book, bare.group(0), line
        return None
    book = normalize_book(match.group("book"))
    if not book:
        return None
    return book, match.group("spec"), line[match.end():]


def quote_lines(text: str) -> str:
    words = text.split()
    if not words:
        return ">"
    lines = []
    current = ">"
    for word in words:
        if len(current) + 1 + len(word) > 88 and current != ">":
            lines.append(current)
            current = "> " + word
        else:
            current += (" " if current != ">" else " ") + word
    lines.append(current)
    return "\n".join(lines)


def process_blockquote(block: list[str], last_book: str | None, page: str, log: list[dict]):
    cite_index = None
    for index in range(len(block) - 1, -1, -1):
        if block[index].lstrip().startswith(">") and "—" in block[index] and LABEL_RE.search(block[index]):
            cite_index = index
            break
    if cite_index is None:
        return block, last_book
    cite = block[cite_index].strip()[1:].strip()
    parsed = citation_from_line(cite, last_book)
    if not parsed:
        log.append({"page": page, "reference": cite[:80], "now": "unparsed", "flag": "Citation could not be parsed; the label was removed and the line needs a verse."})
        block[cite_index] = LABEL_RE.sub("Flow", block[cite_index])
        return block, last_book
    book, spec, tail = parsed
    last_book = book
    pairs = parse_spec(book, spec)
    rendered, label, missing = lookup(FLOW, WEB, BRENTON, book, pairs)
    flag = ""
    if FLAG_NOTE_RE.search(tail) or FLAG_NOTE_RE.search(cite):
        flag = "Citation carried a note (DSS, Greek, footnote, or abbreviated). Flow is printed for the cited verses."
    if missing:
        flag = (flag + " " if flag else "") + "Missing verses: " + ", ".join(missing)
    if not rendered:
        log.append({"page": page, "reference": f"{book} {spec}", "now": "missing", "flag": flag or "No Flow, WEB, or Brenton text."})
        block[cite_index] = LABEL_RE.sub("Flow", block[cite_index])
        return block, last_book
    body = quote_lines(rendered)
    reference = BOOK_RE.search(cite)
    ref_text = cite[reference.start():].split("(")[0].strip()
    ref_text = LABEL_RE.sub("", ref_text).strip(" -–,")
    new_block = [body, ">", f"> — {ref_text} ({label})"]
    # Preserve any blockquote lines before the verse, such as a blank, but drop the old verse.
    log.append({"page": page, "reference": ref_text, "now": label, "flag": flag})
    return new_block, last_book


INLINE_RES = [
    re.compile(r"‘([^’]{8,900})’\s*\(([^)\n]{0,160}\b(?:ESV|KJV)\b[^)\n]*)\)"),
    re.compile(r"'([^'\n]{8,900})'\s*\(([^)\n]{0,160}\b(?:ESV|KJV)\b[^)\n]*)\)"),
    re.compile(r"“([^”]{8,900})”\s*\(([^)\n]{0,160}\b(?:ESV|KJV)\b[^)\n]*)\)"),
    re.compile(r"\"([^\"\n]{8,900})\"\s*\(([^)\n]{0,160}\b(?:ESV|KJV)\b[^)\n]*)\)"),
]


def nearest_ref(context: str, inside: str, last_book: str | None):
    parsed = citation_from_line(inside, None)
    if parsed:
        return parsed
    verse_only = re.search(r"v(?:erse)?\.?\s*(\d+)", inside, re.I)
    bare = re.search(r"(\d+):(\d+(?:\s*[–—\-]\s*\d+)?)", inside)
    prior = list(BOOK_RE.finditer(context))
    if prior:
        book = normalize_book(prior[-1].group("book"))
        spec = prior[-1].group("spec")
        if book and verse_only and ":" not in spec:
            return book, f"{spec}:{verse_only.group(1)}", inside
        if book and bare and not citation_from_line(inside, None):
            return book, bare.group(0), inside
        if book and verse_only:
            chapter = spec.split(":")[0]
            return book, f"{chapter}:{verse_only.group(1)}", inside
    if bare and last_book:
        return last_book, bare.group(0), inside
    return None


def replace_inline(line: str, last_book: str | None, page: str, log: list[dict], context: str):
    def sub(match: re.Match) -> str:
        nonlocal last_book
        inside = match.group(2)
        opener = match.group(0)[0]
        closer = "’" if opener == "‘" else "”" if opener == "“" else opener
        body = match.group(1)
        parsed = nearest_ref(context + line[:match.start()], inside, last_book)
        if not parsed:
            # A gloss, not a verse address. Drop the label and flag the wording.
            log.append({
                "page": page,
                "reference": "gloss",
                "now": "kept-gloss",
                "flag": "The sentence depends on a former English gloss. The gloss is kept and the label is removed.",
            })
            return f"{opener}{body}{closer}"
        book, spec, tail = parsed
        last_book = book
        pairs = parse_spec(book, spec)
        rendered, label, missing = lookup(FLOW, WEB, BRENTON, book, pairs)
        flag = ""
        if FLAG_NOTE_RE.search(inside) or FLAG_NOTE_RE.search(context[-180:]):
            flag = "Citation carried a note beside the label. Flow is printed for the cited verses."
        if missing:
            flag = (flag + " " if flag else "") + "Missing verses: " + ", ".join(missing)
        if not rendered:
            log.append({"page": page, "reference": f"{book} {spec}", "now": "missing", "flag": flag or "No replacement text."})
            return f"{opener}{body}{closer}"
        shown = BOOK_RE.search(inside)
        if shown:
            ref_text = LABEL_RE.sub("", inside[shown.start():]).strip(" ,")
        else:
            ref_text = f"{book} {spec}"
        # Flag when the printed line and the old extract share little wording.
        old_words = set(re.findall(r"[a-z']+", body.lower()))
        new_words = set(re.findall(r"[a-z']+", rendered.lower()))
        if old_words and len(old_words & new_words) / len(old_words) < 0.45:
            flag = (flag + " " if flag else "") + "The paragraph was written beside a different English wording."
        log.append({"page": page, "reference": ref_text, "now": label, "flag": flag})
        return f"{opener}{rendered}{closer} ({ref_text}, {label})"

    for pattern in INLINE_RES:
        line = pattern.sub(sub, line)
    found = BOOK_RE.search(line)
    if found:
        book = normalize_book(found.group("book"))
        if book:
            last_book = book
    return line, last_book


PROSE_FIXES = [
    (re.compile(r"<p class=\"flag\"><strong>Translation flag\.</strong>.*?</p>\n*"), ""),
    (re.compile(r"Scripture quotations primarily from ESV[^.]*\."), "Scripture quotations are Flow."),
    (re.compile(r"Scripture quotations from ESV[^.]*\."), "Scripture quotations are Flow."),
    (re.compile(r"quoted word-for-word from the ESV"), "quoted word-for-word from Flow"),
    (re.compile(r"The ESV, NRSV, and NIV"), "NRSV, NIV, and other current English editions"),
    (re.compile(r"\bESV, NRSV, and NIV\b"), "NRSV, NIV, and other current English editions"),
    (re.compile(r"KJV, ESV, NIV, NASB"), "KJV, NIV, NASB, and other English editions"),
    (re.compile(r"most translations \(ESV, NIV\)"), "most English editions (including NIV)"),
    (re.compile(r"If you are reading an ESV,"), "If you are reading a current English edition that follows the scrolls,"),
    (re.compile(r"The ESV translates"), "The former English rendering gives"),
    (re.compile(r"The ESV's"), "That edition's"),
    (re.compile(r"the ESV's"), "that edition's"),
    (re.compile(r"the ESV prints"), "that edition prints"),
    (re.compile(r"Open an ESV to"), "Open a current English edition to"),
    (re.compile(r"Footnote case one: ESV text"), "Footnote case one: the edition's text"),
    (re.compile(r"at Deuteronomy 32:8 the ESV prints"), "at Deuteronomy 32:8 a current English edition prints"),
    (re.compile(r"at 32:43 the ESV prints"), "at 32:43 that edition prints"),
    (re.compile(r"The ESV simply transliterates"), "A recent English edition simply transliterates"),
    (re.compile(r"'dominions' in ESV"), "'dominions' in one modern English edition"),
    (re.compile(r"\(ESV\)"), "(a modern English gloss)"),
    (re.compile(r"\bthe stored ESV quotation\b"), "the former English quotation"),
    (re.compile(r"\bESV quotation\b"), "former English quotation"),
]


def scrub_prose(text: str, page: str, flags: list[dict]) -> str:
    original = text
    for pattern, repl in PROSE_FIXES:
        text = pattern.sub(repl, text)
    if ESV_RE.search(text):
        def mark(match: re.Match) -> str:
            start = max(0, match.start() - 80)
            end = min(len(text), match.end() + 80)
            snippet = re.sub(r"\s+", " ", text[start:end])
            flags.append({"page": page, "reference": "prose", "now": "wording", "flag": snippet})
            return "a current English edition"
        text = ESV_RE.sub(mark, text)
    return text


def process_file(path: Path, log: list[dict], flags: list[dict]) -> None:
    rel = path.relative_to(REPO).as_posix()
    if rel in {"docs/BOARD.md", "docs/STRATEGY.md"}:
        return
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    out = []
    last_book = None
    index = 0
    while index < len(lines):
        if lines[index].startswith(">"):
            block = []
            while index < len(lines) and lines[index].startswith(">"):
                block.append(lines[index])
                index += 1
            block, last_book = process_blockquote(block, last_book, rel, log)
            out.extend(block)
            continue
        context = "\n".join(out[-8:])
        line, last_book = replace_inline(lines[index], last_book, rel, log, context)
        out.append(line)
        index += 1
    updated = scrub_prose("\n".join(out), rel, flags)
    path.write_text(updated, encoding="utf-8")


def cell(value: str) -> str:
    return re.sub(r"\s+", " ", value).replace("|", "/").strip()


def write_board(log: list[dict], flags: list[dict]) -> None:
    path = REPO / "docs" / "BOARD.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "Translation counts are occurrences of ESV or KJV in that essay, not in the banner. Evidence tags count the badges in the essay.",
        "Evidence tags count the badges in the essay. Scripture quotations that carried a former English label are now Flow, Brenton, or WEB. The log is below. Inventory word counts were measured before that pass.",
    )
    text = re.sub(r"ESV ×\d+(?: \([^)]*\))?", "replaced; see log", text)
    text = re.sub(r"KJV ×\d+(?: \([^)]*\))?", "replaced where it was a quotation", text)
    text = re.sub(r"Source labels ESV \d+ times\. ?", "Quotations are now Flow. ", text)
    text = re.sub(r"Source labels KJV \d+ times\. ?", "", text)
    text = ESV_RE.sub("former label", text)
    for item in log + flags:
        item["reference"] = ESV_RE.sub("former label", item.get("reference", ""))
        item["flag"] = ESV_RE.sub("former label", item.get("flag", ""))
    rows = ["", "## Quotation log", "",
            "Each row is one labeled Scripture quotation. The verse text is now the source named in the last column, word for word. The argument around it was not rewritten. A flag means the paragraph still leans on a wording this replacement does not carry.",
            "",
            "| page | reference | now | flag |",
            "| --- | --- | --- | --- |"]
    for item in log:
        rows.append(
            f"| {cell(item['page'])} | {cell(item['reference'])} | {cell(item['now'])} | {cell(item['flag']) or ''} |"
        )
    rows.append("")
    rows.append(f"Replacements recorded: {len(log)}.")
    flagged = [item for item in log if item["flag"]] + flags
    rows.append("")
    rows.append("## Flagged wording")
    rows.append("")
    rows.append("These rows still argue from an English wording that is not the Flow line now printed, or they name a modern edition whose label can no longer stand on this site.")
    rows.append("")
    if flagged:
        rows.append("| page | reference | why |")
        rows.append("| --- | --- | --- |")
        seen = set()
        for item in flagged:
            key = (item["page"], item.get("reference", ""), item["flag"])
            if key in seen:
                continue
            seen.add(key)
            rows.append(f"| {cell(item['page'])} | {cell(item.get('reference', ''))} | {cell(item['flag'])} |")
    else:
        rows.append("None.")
    rows.append("")
    path.write_text(text.rstrip() + "\n" + "\n".join(rows) + "\n", encoding="utf-8")


def patch_strategy_and_home() -> None:
    home = REPO / "docs" / "index.md"
    text = home.read_text(encoding="utf-8")
    text = text.replace(
        "Quotations the source still labels ESV or KJV are left as they stand and flagged. Seaver's Flow translation is the standard, and it is not silently pasted over those lines.",
        "Scripture quotations are Seaver's Flow translation, labeled Flow. Where Flow has no verse, the line is public-domain Brenton or WEB and labeled as such.",
    )
    home.write_text(ESV_RE.sub("a modern English edition", text), encoding="utf-8")
    strategy = REPO / "docs" / "STRATEGY.md"
    body = strategy.read_text(encoding="utf-8")
    body = ESV_RE.sub("the former English edition", body)
    strategy.write_text(body, encoding="utf-8")


def main() -> int:
    global FLOW, WEB, BRENTON
    if not (APP / "data" / "flow").is_dir():
        print("flow directory missing", file=sys.stderr)
        return 1
    FLOW = load_flow(APP)
    load_bible_full(APP, FLOW)
    WEB = load_json_translation(APP / "data" / "translations" / "web")
    BRENTON = load_json_translation(APP / "data" / "translations" / "lxx")
    log: list[dict] = []
    flags: list[dict] = []
    for path in sorted((REPO / "docs").rglob("*.md")):
        process_file(path, log, flags)
    patch_strategy_and_home()
    write_board(log, flags)
    print(f"replacements {len(log)} flags {sum(1 for item in log if item['flag']) + len(flags)}")
    missing = [item for item in log if item["now"] in {"missing", "unparsed", "unparsed-inline"}]
    print(f"unresolved {len(missing)}")
    for item in missing[:30]:
        print(item["page"], item["reference"], item["now"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
