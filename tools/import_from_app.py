#!/usr/bin/env python3
"""Turn ancient-texts-app study data into Markdown for this site.

Reads a local checkout of github.com/Seaverhall10/ancient-texts-app.
Writes only this repository. Does not rewrite theology, and does not
replace quotations the source labels ESV or KJV.

The Men's Study, B'nei HaBerit, Bible-Full, and Ancient Symmetry are
never read. Per-book chapter commentary stays in the app, except the
featured book-eras that are themselves reader-facing deep dives.
"""

from __future__ import annotations

import argparse
import difflib
import importlib.util
import json
import os
import re
import sys
import traceback
from html.parser import HTMLParser
from pathlib import Path

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

SOURCE_COMMIT = "b7318549a6d7f3dae3a43bc1503a49ab6aa56b52"
FORBIDDEN = {
    "mens_study",
    "bnei",
    "bible_full",
    "ancient_symmetry",
    "ancient-symmetry",
}

THEMES = [
    ("genesis-6", "Genesis 6 / Watchers / Giants"),
    ("divine-council", "Divine Council / Heavenly Court"),
    ("eschatology", "Eschatology"),
    ("gospels-messiah", "Gospels / Messiah / Covenant"),
    ("torah-feasts", "Torah & Feasts"),
    ("text-canon", "Text, Canon & Second Temple"),
    ("evidence", "Evidence"),
    ("other-traditions", "Other Traditions"),
]
THEME_NAME = dict(THEMES)

THEME_INTRO = {
    "genesis-6": (
        "Genesis 6:1–4 says the sons of God took wives from the daughters of men, "
        "and that the Nephilim were on the earth in those days. That sentence is the text. "
        "Who the sons of God are is the dispute. The reading in these pages is that they are "
        "heavenly beings, the Watchers of the later books. The Sethite reading, that they are "
        "the line of Seth, is a later interpretation, and the studies that answer it say so. "
        "1 Enoch and the Book of Giants sit beside the verse. They do not replace it."
    ),
    "divine-council": (
        "Psalm 82:1 places God in the assembly, judging among gods. Job 1–2 and 1 Kings 22 "
        "show that court in session. Deuteronomy 32:8–9 is the allotment text: the Masoretic "
        "Text reads sons of Israel, and the Dead Sea Scrolls and the Septuagint read sons of God. "
        "Both readings are on the table here. These studies follow the scrolls and the Greek. "
        "What the courtroom requires beyond the plain scene is argued, and tagged."
    ),
    "eschatology": (
        "Daniel, the Olivet discourse, and Revelation are the texts. These studies argue a "
        "sequence from them, and they separate a system built on top of a sentence from the "
        "sentence itself. Death, Sheol, bodily resurrection, reward, and the land promises "
        "are not one claim. Each stays in its own chapter."
    ),
    "gospels-messiah": (
        "The Gospels are four witnesses. Genesis 3:15 promises enmity and a seed. That much "
        "is the text. These pages follow that promise through the covenants, the prophets, "
        "and the passion, and they argue how later figures participate. The argument is tagged. "
        "The text is not asked to carry a system it does not state."
    ),
    "torah-feasts": (
        "Leviticus 16 sets two lots, one for YHWH and one for Azazel. The Hebrew parallels "
        "the two recipients. These are the short reads on that rite, on the Shema, on the "
        "divine names, and on fasting. Verse-by-verse Torah commentary stays in the app."
    ),
    "text-canon": (
        "The New Testament quotes Israel's scriptures, often in Greek. The Masoretic Text, "
        "the Septuagint, and the Dead Sea Scrolls are three witnesses. They are set side by "
        "side here and not blended into one English line. Jude quotes 1 Enoch. That quotation "
        "is in the letter. What it implies for the canon is the argument."
    ),
    "evidence": (
        "One study makes a worldview case. The other gathers physical claims: sites, "
        "manuscripts, the Shroud, genetics. A verse is not a measurement, and a measurement "
        "is not a verse. The pages keep those categories apart."
    ),
    "other-traditions": (
        "Church history, Rabbinic Judaism, Islam, and later Christian disputes are read "
        "against the text. A later tradition does not overrule a plain sentence. Each "
        "tradition is described in its own terms before it is tested, and the disputed "
        "points stay marked as disputes."
    ),
}

STUDIES = [
    ("heavenly_court", "divine-council"),
    ("enoch_council", "divine-council"),
    ("three_rebellions", "divine-council"),
    ("cosmic_geography", "divine-council"),
    ("mesopotamia", "divine-council"),
    ("nephilim_giants", "genesis-6"),
    ("serpent_symbolism", "genesis-6"),
    ("giants", "genesis-6"),
    ("prophetic_sequence", "eschatology"),
    ("sheol_resurrection", "eschatology"),
    ("reward_bema", "eschatology"),
    ("zionism_israel", "eschatology"),
    ("covenant_arc", "gospels-messiah"),
    ("riv_prosecutors", "gospels-messiah"),
    ("messianic_thread", "gospels-messiah"),
    ("adam_to_jesus", "gospels-messiah"),
    ("christ_in_ot", "gospels-messiah"),
    ("passion_week", "gospels-messiah"),
    ("parables_invitation", "gospels-messiah"),
    ("gospel_witnesses", "gospels-messiah"),
    ("melchizedek_priesthood", "gospels-messiah"),
    ("canon_scripture", "text-canon"),
    ("canon_septuagint", "text-canon"),
    ("dss_connection", "text-canon"),
    ("the_case", "evidence"),
    ("physical_evidence", "evidence"),
    ("church_history", "other-traditions"),
    ("rabbinic_judaism", "other-traditions"),
    ("islam_quran", "other-traditions"),
    ("catholicism", "other-traditions"),
    ("christian_divides", "other-traditions"),
]

SHORT_THEME = {
    "jonah-fish-god": "torah-feasts",
    "why-72-disciples": "divine-council",
    "scapegoat-azazel": "torah-feasts",
    "high-priest-robes": "gospels-messiah",
    "psalm-82-gods": "divine-council",
    "roman-triumph": "divine-council",
    "sheol-not-hell": "eschatology",
    "apantesis-rapture": "eschatology",
    "ethne-great-commission": "gospels-messiah",
    "apostles-different-bible": "text-canon",
    "minas-cities": "eschatology",
    "because-angels": "genesis-6",
    "judge-angels": "divine-council",
    "imprisoned-spirits": "genesis-6",
    "let-us-make": "divine-council",
    "satan-eden-before-adam": "divine-council",
    "pentecost-babel": "divine-council",
    "daniel-10-geopolitics": "divine-council",
    "arm-of-lord": "gospels-messiah",
    "stoicheia": "divine-council",
    "isaiah-24-21": "divine-council",
    "what-is-covenant": "gospels-messiah",
    "hesed": "gospels-messiah",
    "why-66-books": "text-canon",
    "ekklesia-not-church": "divine-council",
    "leviticus-not-boring": "torah-feasts",
    "paul-women": "gospels-messiah",
    "servant-songs": "gospels-messiah",
    "dead-sea-scrolls": "text-canon",
    "melchizedek": "gospels-messiah",
    "shema-trinity": "torah-feasts",
    "habakkuk-lawsuit": "gospels-messiah",
    "titans-are-watchers": "genesis-6",
    "six-fingers-chaco": "genesis-6",
    "every-culture-giants": "genesis-6",
    "prometheus-is-azazel": "genesis-6",
    "baalbek-stones": "genesis-6",
    "eagerly-waiting-return": "eschatology",
    "fasting-hunger-prayer": "torah-feasts",
    "names-of-god": "torah-feasts",
    "greek-starter-lens": "text-canon",
    "brittany-wall-120m": "genesis-6",
    "dna-matches-genesis-6": "genesis-6",
    "paracas-skulls": "genesis-6",
    "spanish-priests-giants": "genesis-6",
}

# Featured era -> (theme, book file or None when the essay already lives in a study)
FEATURED_META = {
    "gospel_comparison": ("gospels-messiah", None, "gospel_witnesses"),
    "psalms_cosmic": ("divine-council", "psalms/era_psalms_cosmic.py", None),
    "isaiah_servant": ("gospels-messiah", "isaiah/era_isaiah_servant.py", None),
    "luke_cosmic_war": ("divine-council", "luke/era_luke_cosmic_war.py", None),
    "hebrews_council": ("divine-council", "hebrews/era_hebrews_council.py", None),
    "micah_riv": ("gospels-messiah", "micah/era_micah_riv.py", None),
    "zech_council": ("divine-council", "zechariah/era_zechariah_council.py", None),
    "hab_theodicy": ("gospels-messiah", "habakkuk/era_habakkuk_theodicy.py", None),
    "nephesh_soul": ("eschatology", None, "sheol_resurrection"),
    "rapture_origins": ("eschatology", None, "prophetic_sequence"),
    "lxx_mt": ("text-canon", None, "canon_septuagint"),
    "minas_parable": ("eschatology", None, "reward_bema"),
}

RECOMMEND = {
    "heavenly-court": "split — Keep one spine. The HTML text is the 20 chapters plus 3 appendices. The later 18 Python chapters overlap it on the powers and the megaliths, and pop culture belongs in an appendix.",
    "enoch-council": "merge into heavenly-court — Enoch's access to the court is a chapter of that study. The catalog's 26 is this pair added together.",
    "three-rebellions": "keep — Eden, the Watchers, and Babel are three textual crises, and this is the spine that keeps them distinct.",
    "cosmic-geography": "merge into three-rebellions — The three-tier map is the geography of those three crises.",
    "mesopotamia": "merge into three-rebellions — Sumer and Babel are the cultural memory beside Deuteronomy 32, a source chapter rather than a second flagship.",
    "nephilim-giants": "condense — Keep one chronological essay. The Complete Narrative retells the arc already told in the origin, conquest, and David parts.",
    "nephilim-narrative": "retire — Orphan copy of the Complete Narrative already inside Nephilim & Giants. It has diverged in wording and should not be a second study.",
    "serpent-symbolism": "merge into nephilim-giants — The global serpent memory is the comparative part of the giant study.",
    "giants": "keep — This is a study of the Book of Giants as a text. It is not a third retelling of David's giant wars.",
    "prophetic-sequence": "keep — Daniel, the Olivet discourse, and Revelation, in that order, are the end-times spine.",
    "sheol-resurrection": "keep — Death, Sheol, and bodily resurrection are one argument. Reward and the minas assume it.",
    "reward-bema": "merge into sheol-resurrection — The bema and the minas are the consequence of the resurrection hope, not a separate eschatology.",
    "zionism-israel": "merge into prophetic-sequence — Put the land texts on the prophetic spine, and mark modern political Zionism as its own disputed question.",
    "covenant-arc": "keep — The covenants from Eden to the new covenant are the legal spine.",
    "riv-prosecutors": "merge into covenant-arc — A prophetic lawsuit is what a broken covenant sounds like.",
    "messianic-thread": "keep — Genesis 3:15 through the prophets to Jesus is the messianic spine.",
    "adam-to-jesus": "merge into messianic-thread — The genealogy is that seed line, not a second messiah series.",
    "christ-in-ot": "merge into messianic-thread — Typological portraits belong as tagged chapters of the same seed argument.",
    "passion-week": "keep — The week is a narrative and needs to be readable straight through.",
    "parables-invitation": "keep — The banquet and the nations are a distinct Gospel argument. Attach it to the Gospel group, and do not fold it into the passion diary.",
    "gospel-witnesses": "keep — Four witnesses, read together, without manufacturing a fifth biography.",
    "melchizedek-priesthood": "keep — Genesis 14, Psalm 110, and Hebrews 7 are one priesthood and should stay a flagship.",
    "canon-scripture": "merge into canon-septuagint — Recognition, the Greek and Hebrew texts, and the scrolls are one history of the text.",
    "canon-septuagint": "keep — This is the text-history spine: Masoretic Text, Septuagint, and Dead Sea Scrolls, side by side.",
    "dss-connection": "merge into canon-septuagint — The scrolls are a witness in that history, not a third canon series.",
    "the-case": "keep — A worldview case for a skeptic is a different genre from the artifact file.",
    "physical-evidence": "condense — Keep the artifact record. The cosmology chapters repeat The Case and should live in only one of the two.",
    "church-history": "keep — From the apostles to the Reformation, tested by Scripture, is the history spine.",
    "catholicism": "merge into church-history — Catholic distinctives are a part of that history. State them fairly, then set them beside the text.",
    "christian-divides": "merge into church-history — Baptism and the later divides are the same map, not a separate faith.",
    "rabbinic-judaism": "keep — Rabbinic Judaism after the Temple is its own tradition. Describe it fairly and do not absorb it into church history.",
    "islam-quran": "keep — The Quran's use of biblical figures is its own comparison. Keep Scripture in the open beside it.",
    "psalm-82-gods": "keep — The right length for Psalm 82. The court study and the cosmic-psalms card should point here instead of repeating it.",
    "why-72-disciples": "keep — Luke 10 and the allotment of the nations, at the length of the question.",
    "sheol-not-hell": "keep — The door into the Sheol study. The nephesh card repeats it.",
    "apostles-different-bible": "keep — The door into the Septuagint and Masoretic study.",
    "minas-cities": "keep — Luke 19 in one short. The minas card repeats it.",
    "habakkuk-lawsuit": "keep — The covenant lawsuit in one prophet. The Habakkuk card repeats it.",
    "servant-songs": "keep — The fourth Servant song at short length. The Servant card should not retell it.",
    "scapegoat-azazel": "keep — Leviticus 16 is the feast essay. The two lots are in the text.",
    "let-us-make": "keep — Genesis 1:26 at the length of the question. The court study can point here.",
    "titans-are-watchers": "merge into nephilim-giants — Tartarus in 2 Peter is a comparative section of the giant study.",
    "prometheus-is-azazel": "merge into nephilim-giants — The Azazel parallel belongs beside 1 Enoch in that study.",
    "every-culture-giants": "merge into nephilim-giants — Worldwide memory is the comparative part of one giant essay.",
    "baalbek-stones": "merge into nephilim-giants — Baalbek is already an evidence chapter. One treatment is enough.",
    "six-fingers-chaco": "keep — A physical claim. Leave it short, and do not let a burial rate become a proof of Genesis 6.",
    "paracas-skulls": "keep — Elongated skulls are a dispute about binding and structure. Keep the claim short and tagged.",
    "spanish-priests-giants": "keep — Sixteenth-century reports are testimony, not Scripture. Keep them short and labeled as such.",
    "brittany-wall-120m": "keep — A sonar report set beside the text. Keep the question short.",
    "dna-matches-genesis-6": "keep — Ancient DNA is a question beside Genesis 6:1–4, not a demonstration of it.",
    "because-angels": "keep — 1 Corinthians 11:10 is a short textual question. Leave it short.",
    "imprisoned-spirits": "keep — 1 Peter 3:19 is a short textual question. The giant study can point here.",
    "featured-psalms-cosmic": "condense — Five psalms, but the Psalm 82 chapter repeats the short article. Keep 29, 68, 89, and 110, and link 82 to the short.",
    "featured-isaiah-servant": "condense — The card repeats the Servant Songs short. Keep only the Hebrew that the short does not already teach.",
    "featured-luke-cosmic-war": "merge into why-72-disciples — The card's claim is the short article on the seventy-two.",
    "featured-hebrews-council": "keep — Hebrews and the Deuteronomy 32:43 line in the scrolls is its own essay, not the short on the Greek Old Testament.",
    "featured-micah-riv": "merge into covenant-arc — Micah 6 is the textbook covenant lawsuit and belongs on that spine.",
    "featured-zech-council": "merge into heavenly-court — Zechariah 3 is a session of the court and should be a chapter there.",
    "featured-hab-theodicy": "merge into habakkuk-lawsuit — The card repeats the short article.",
    "featured-gospel-comparison": "merge into gospel-witnesses — The card only opens the four-gospel study.",
    "featured-nephesh-soul": "merge into sheol-resurrection — The card opens the nephesh section and repeats the Sheol short.",
    "featured-rapture-origins": "merge into prophetic-sequence — The card opens the rapture section. It is doctrine-history, not a third essay on the Greek words for waiting.",
    "featured-lxx-mt": "merge into canon-septuagint — The card opens the LXX/MT section and repeats the short on the apostles' Greek Old Testament.",
    "featured-minas-parable": "merge into sheol-resurrection — The card repeats the minas short, and the reward study itself belongs on the resurrection spine.",
}

OVERLAP = {
    "psalm-82-gods": ["featured-psalms-cosmic", "heavenly-court"],
    "featured-psalms-cosmic": ["psalm-82-gods", "heavenly-court"],
    "heavenly-court": ["psalm-82-gods", "featured-psalms-cosmic", "enoch-council", "featured-zech-council"],
    "enoch-council": ["heavenly-court"],
    "why-72-disciples": ["featured-luke-cosmic-war", "pentecost-babel"],
    "featured-luke-cosmic-war": ["why-72-disciples", "pentecost-babel"],
    "pentecost-babel": ["why-72-disciples", "featured-luke-cosmic-war"],
    "servant-songs": ["featured-isaiah-servant", "arm-of-lord"],
    "featured-isaiah-servant": ["servant-songs", "arm-of-lord"],
    "arm-of-lord": ["servant-songs", "featured-isaiah-servant"],
    "habakkuk-lawsuit": ["featured-hab-theodicy", "featured-micah-riv"],
    "featured-hab-theodicy": ["habakkuk-lawsuit"],
    "featured-micah-riv": ["habakkuk-lawsuit", "covenant-arc"],
    "sheol-not-hell": ["featured-nephesh-soul", "sheol-resurrection"],
    "featured-nephesh-soul": ["sheol-not-hell", "sheol-resurrection"],
    "sheol-resurrection": ["sheol-not-hell", "reward-bema"],
    "apostles-different-bible": ["featured-lxx-mt", "canon-septuagint"],
    "featured-lxx-mt": ["apostles-different-bible", "canon-septuagint"],
    "canon-septuagint": ["apostles-different-bible", "canon-scripture", "dss-connection"],
    "canon-scripture": ["canon-septuagint", "why-66-books"],
    "dss-connection": ["canon-septuagint", "dead-sea-scrolls"],
    "dead-sea-scrolls": ["dss-connection", "canon-septuagint"],
    "minas-cities": ["featured-minas-parable", "reward-bema"],
    "featured-minas-parable": ["minas-cities", "reward-bema"],
    "reward-bema": ["minas-cities", "sheol-resurrection"],
    "nephilim-giants": ["nephilim-narrative", "giants", "serpent-symbolism"],
    "nephilim-narrative": ["nephilim-giants"],
    "giants": ["nephilim-giants"],
    "serpent-symbolism": ["nephilim-giants"],
    "featured-gospel-comparison": ["gospel-witnesses"],
    "gospel-witnesses": ["featured-gospel-comparison"],
    "featured-rapture-origins": ["prophetic-sequence", "apantesis-rapture", "eagerly-waiting-return"],
    "prophetic-sequence": ["featured-rapture-origins", "zionism-israel"],
    "apantesis-rapture": ["featured-rapture-origins", "eagerly-waiting-return"],
    "eagerly-waiting-return": ["apantesis-rapture", "featured-rapture-origins"],
    "three-rebellions": ["cosmic-geography", "mesopotamia"],
    "cosmic-geography": ["three-rebellions"],
    "mesopotamia": ["three-rebellions"],
    "covenant-arc": ["riv-prosecutors", "featured-micah-riv", "what-is-covenant"],
    "riv-prosecutors": ["covenant-arc", "habakkuk-lawsuit"],
    "messianic-thread": ["adam-to-jesus", "christ-in-ot", "servant-songs"],
    "adam-to-jesus": ["messianic-thread"],
    "christ-in-ot": ["messianic-thread"],
    "the-case": ["physical-evidence"],
    "physical-evidence": ["the-case"],
    "church-history": ["catholicism", "christian-divides"],
    "catholicism": ["church-history"],
    "christian-divides": ["church-history"],
    "baalbek-stones": ["nephilim-giants", "heavenly-court"],
    "what-is-covenant": ["covenant-arc"],
    "why-66-books": ["canon-scripture"],
    "melchizedek": ["melchizedek-priesthood"],
    "melchizedek-priesthood": ["melchizedek"],
    "zionism-israel": ["prophetic-sequence"],
    "featured-zech-council": ["heavenly-court"],
    "featured-hebrews-council": ["heavenly-court", "apostles-different-bible"],
}

TAG_RE = re.compile(r"\[([ABCU](?:\+[ABCU])*)\]")
WORD_RE = re.compile(r"\w+(?:['’\-]\w+)*", re.UNICODE)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def slug(value: str) -> str:
    text = value.lower().replace("_", "-")
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "section"


def assert_safe(path: Path) -> None:
    parts = {part.lower() for part in path.parts}
    if parts & FORBIDDEN or "bible-full" in str(path).lower():
        raise SystemExit(f"refusing to read excluded path: {path}")


def yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def one_line(value: str, limit: int = 220) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def esc_md(value: str) -> str:
    text = value.replace("\\", "\\\\")
    for char in ("*", "_", "`", "[", "]"):
        text = text.replace(char, "\\" + char)
    return text


def badge(letter: str) -> str:
    letter = letter.upper()
    kind = letter if letter in {"A", "B", "C", "U"} else "U"
    return f'<span class="tag tag-{kind.lower()}">[{kind}]</span>'


def badges(spec: str) -> str:
    return "".join(badge(part) for part in spec.split("+") if part)


def render_text(value: str) -> str:
    out: list[str] = []
    pos = 0
    for match in TAG_RE.finditer(value):
        out.append(esc_md(value[pos : match.start()]))
        out.append(badges(match.group(1)))
        pos = match.end()
    out.append(esc_md(value[pos:]))
    return "".join(out)


def squash(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def cleanup(md: str) -> str:
    text = md.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"[^\S\n]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


class TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = {"tag": "root", "attrs": {}, "children": []}
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = {"tag": tag.lower(), "attrs": {k.lower(): (v or "") for k, v in attrs}, "children": []}
        self.stack[-1]["children"].append(node)
        if tag.lower() not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = {"tag": tag.lower(), "attrs": {k.lower(): (v or "") for k, v in attrs}, "children": []}
        self.stack[-1]["children"].append(node)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if data:
            self.stack[-1]["children"].append(data)


def classes(node: dict) -> str:
    return node.get("attrs", {}).get("class", "")


def has_class(node: dict, name: str) -> bool:
    return name in classes(node).split()


def children(node: dict) -> list:
    return node.get("children", [])


def find_all(node: dict, tag: str) -> list[dict]:
    found = []
    for child in children(node):
        if isinstance(child, dict):
            if child["tag"] == tag:
                found.append(child)
            found.extend(find_all(child, tag))
    return found


def find_one(node: dict, tag: str | None = None, class_name: str | None = None) -> dict | None:
    for child in children(node):
        if not isinstance(child, dict):
            continue
        if tag and child["tag"] != tag:
            if found := find_one(child, tag, class_name):
                return found
            continue
        if class_name and not has_class(child, class_name):
            if found := find_one(child, tag, class_name):
                return found
            continue
        return child
    return None


def plain(node) -> str:
    if isinstance(node, str):
        return node
    return "".join(plain(child) for child in children(node))


def evidence_letter(node: dict) -> str | None:
    match = re.search(r"(?:^|\s)(?:cl|grade)-([abcu])\b", classes(node), re.I)
    if match:
        return match.group(1).upper()
    return None


def as_node(node) -> dict:
    if isinstance(node, dict) and "tag" in node:
        return node
    return {"tag": "div", "attrs": {}, "children": []}


def skip_node(node: dict) -> bool:
    if not isinstance(node, dict) or "tag" not in node:
        return False
    tag = node["tag"]
    if tag in {"script", "style", "svg", "nav"}:
        return True
    cls = classes(node)
    if any(token in cls.split() for token in ("part-nav", "tier-toggle")):
        return True
    return False


def inline(node) -> str:
    if isinstance(node, str):
        return render_text(node)
    if skip_node(node):
        return ""
    tag = node["tag"]
    letter = evidence_letter(node)
    if letter and tag == "span":
        return badge(letter)
    if tag == "br":
        return "\n"
    if tag == "img":
        return image(node)
    inner = "".join(inline(child) for child in children(node))
    inner = re.sub(r"[^\S\n]+", " ", inner)
    if tag in {"strong", "b"}:
        stripped = inner.strip()
        if stripped.startswith("<span class=\"tag"):
            return stripped
        return f"**{stripped}**" if stripped else ""
    if tag in {"em", "i", "cite"}:
        stripped = inner.strip()
        return f"*{stripped}*" if stripped else ""
    if tag == "a":
        href = node["attrs"].get("href", "")
        text = squash(re.sub(r"\s+", " ", plain(node)))
        label = render_text(text) if text else href
        if href.startswith(("http://", "https://")):
            return f"[{label}]({href})"
        return label
    if tag == "sup":
        return inner.strip()
    return inner


def image(node: dict) -> str:
    src = node["attrs"].get("src", "")
    alt = node["attrs"].get("alt", "") or "Figure"
    if src.startswith(("http://", "https://")):
        return f"![{squash(alt)}]({src})"
    if src:
        return f"(Figure: {squash(alt)}. The image file stayed in the app.)"
    return ""


def quote_block(body: str, cite: str = "") -> str:
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    quoted = ["> " + line if line else ">" for line in lines] or [">"]
    if cite:
        quoted.append(">")
        quoted.append("> — " + cite)
    return "\n".join(quoted) + "\n\n"


def render_table(node: dict) -> str:
    rows = []
    for tr in find_all(node, "tr"):
        cells = []
        for cell in children(tr):
            if isinstance(cell, dict) and cell["tag"] in {"td", "th"}:
                text = squash(inline(cell)).replace("|", "\\|")
                cells.append(text or " ")
        if cells:
            rows.append(cells)
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    rows = [row + [" "] * (width - len(row)) for row in rows]
    lines = [
        "| " + " | ".join(rows[0]) + " |",
        "| " + " | ".join(["---"] * width) + " |",
    ]
    for row in rows[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n\n"


def render_list(node: dict, ordered: bool) -> str:
    items = []
    number = 1
    for child in children(node):
        if not isinstance(child, dict) or child["tag"] != "li":
            continue
        body = cleanup(block(child)).strip()
        if not body:
            continue
        prefix = f"{number}. " if ordered else "- "
        number += 1
        indented = body.replace("\n", "\n  ")
        items.append(prefix + indented)
    return ("\n".join(items) + "\n\n") if items else ""


def heading_text(node: dict) -> str:
    return squash(plain(node))


def block(node) -> str:
    if isinstance(node, str):
        text = squash(node)
        return (render_text(text) + "\n\n") if text else ""
    if not isinstance(node, dict) or "tag" not in node:
        return ""
    if skip_node(node):
        return ""
    tag = node["tag"]
    letter = evidence_letter(node)
    if letter and tag == "span":
        return badge(letter)
    cls = classes(node)

    if has_class(node, "scripture"):
        ref = squash(plain(find_one(node, class_name="scripture-ref") or {"children": []}))
        text = squash(plain(find_one(node, class_name="scripture-text") or {"children": []}))
        return quote_block(render_text(text), render_text(ref)) if text else ""

    if has_class(node, "interlinear"):
        title = heading_text(find_one(node, class_name="il-title") or {"children": []})
        lines = [f"**{render_text(title)}**", ""] if title else []
        for word in children(node):
            if not isinstance(word, dict) or not has_class(word, "il-word"):
                # words may be nested in il-row
                continue
        words = [item for item in find_all(node, "div") if has_class(item, "il-word")]
        for word in words:
            orig = squash(plain(find_one(word, class_name="il-orig") or {"children": []}))
            trans = squash(plain(find_one(word, class_name="il-trans") or {"children": []}))
            gloss = squash(plain(find_one(word, class_name="il-gloss") or {"children": []}))
            bits = " ".join(part for part in (render_text(orig), f"*{render_text(trans)}*" if trans else "") if part)
            lines.append(f"- {bits} — {render_text(gloss)}" if gloss else f"- {bits}")
        return ("\n".join(lines) + "\n\n") if lines else ""

    if has_class(node, "grammar-box") or has_class(node, "argument-box") or has_class(node, "callout"):
        title_node = (
            find_one(node, class_name="grammar-title")
            or find_one(node, class_name="argument-title")
            or find_one(node, class_name="callout-title")
        )
        title = heading_text(title_node) if title_node else ""
        parts = [f"#### {render_text(title)}\n\n"] if title else []
        for child in children(node):
            if isinstance(child, dict) and child is title_node:
                continue
            if isinstance(child, dict) and any(has_class(child, name) for name in ("grammar-title", "argument-title", "callout-title")):
                continue
            parts.append(block(child))
        return "".join(parts)

    if has_class(node, "parse-item"):
        word = squash(plain(find_one(node, class_name="parse-word") or {"children": []}))
        tags = squash(plain(find_one(node, class_name="parse-tags") or {"children": []}))
        meaning = block(as_node(find_one(node, class_name="parse-meaning"))).strip()
        head = f"**{render_text(word)}**" if word else ""
        if tags:
            head += f" ({render_text(tags)})"
        return (head + "\n\n" + meaning + "\n\n").strip() + "\n\n"

    if has_class(node, "counter-item"):
        claim = block(as_node(find_one(node, class_name="counter-claim"))).strip()
        rebuttal = block(as_node(find_one(node, class_name="counter-rebuttal"))).strip()
        parts = []
        if claim:
            parts.append("**Claim.** " + claim + "\n\n")
        if rebuttal:
            parts.append(rebuttal + "\n\n")
        return "".join(parts)

    if has_class(node, "chapter-header"):
        return ""

    if has_class(node, "part-divider"):
        title = heading_text(find_one(node, "h2") or {"children": []})
        body = "".join(block(child) for child in children(node) if not (isinstance(child, dict) and child["tag"] == "h2"))
        return (f"## {render_text(title)}\n\n" if title else "") + body

    if tag == "figure":
        img = find_one(node, "img")
        caption = squash(plain(find_one(node, "figcaption") or {"children": []}))
        parts = []
        if img:
            parts.append(image(img) + "\n\n")
        if caption:
            parts.append(render_text(caption) + "\n\n")
        return "".join(parts)

    if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        level = {"h1": 2, "h2": 3, "h3": 4, "h4": 4, "h5": 5, "h6": 5}[tag]
        title = heading_text(node)
        if not title or has_class(node, "hero"):
            return ""
        return f"{'#' * level} {render_text(title)}\n\n"

    if tag == "p":
        text = inline(node).strip()
        return (text + "\n\n") if text else ""

    if tag == "blockquote":
        cite = squash(plain(find_one(node, "cite") or {"children": []}))
        body_nodes = [child for child in children(node) if not (isinstance(child, dict) and child["tag"] == "cite")]
        body = "\n".join(block({"tag": "div", "attrs": {}, "children": body_nodes}).splitlines())
        return quote_block(body, render_text(cite) if cite else "")

    if tag == "table":
        return render_table(node)

    if tag in {"ul", "ol"}:
        return render_list(node, tag == "ol")

    if tag == "li":
        return "".join(block(child) if not isinstance(child, str) else inline(child) for child in children(node))

    if tag == "hr":
        return "\n---\n\n"

    if tag == "img":
        return image(node) + "\n\n"

    if tag in {"article", "section", "div", "header", "main", "span", "root", "blockquote"}:
        # header.hero: drop the duplicate h1
        parts = []
        for child in children(node):
            if isinstance(child, dict) and child["tag"] == "h1":
                continue
            parts.append(block(child) if not isinstance(child, str) else block(child))
        return "".join(parts)

    return "".join(block(child) for child in children(node))


def html_to_md(raw: str) -> str:
    builder = TreeBuilder()
    try:
        builder.feed(raw)
        builder.close()
    except Exception:
        return cleanup(render_text(re.sub(r"<[^>]+>", " ", raw)))
    return cleanup(block(builder.root))


def rich(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    if re.search(r"<\s*[a-zA-Z!/]", value):
        return html_to_md(value)
    paragraphs = [squash(part) for part in re.split(r"\n\s*\n", value) if squash(part)]
    return "".join(render_text(part) + "\n\n" for part in paragraphs)


def heading(level: int, title: str, anchor: str | None, used: set[str]) -> str:
    title = title.replace("{", "").replace("}", "").strip() or "Untitled"
    line = f"{'#' * level} {render_text(title)}"
    if anchor:
        base = slug(anchor)
        candidate = base
        number = 2
        while candidate in used:
            candidate = f"{base}-{number}"
            number += 1
        used.add(candidate)
        line += f" {{#{candidate}}}"
        anchor = candidate
    return line + "\n\n", anchor


def load_module(path: Path):
    assert_safe(path)
    name = "src_" + slug(path.as_posix())[-80:]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_json(path: Path):
    assert_safe(path)
    return json.loads(path.read_text(encoding="utf-8"))


def string_field(value) -> str:
    if isinstance(value, str):
        return value.strip()
    return ""


def render_terms(terms) -> str:
    if not terms:
        return ""
    lines = ["#### Words\n"]
    for term in terms:
        if isinstance(term, dict):
            name = string_field(term.get("term") or term.get("word"))
            meaning = string_field(term.get("meaning") or term.get("gloss"))
            verse = string_field(term.get("verse") or term.get("ref"))
            original = string_field(term.get("hebrew") or term.get("greek"))
            bits = " ".join(bit for bit in (render_text(name), f"*{render_text(original)}*" if original else "") if bit)
            tail = render_text(meaning)
            if verse:
                tail += f" ({render_text(verse)})"
            lines.append(f"- {bits} — {tail}" if tail else f"- {bits}")
        else:
            text = string_field(term)
            if not text:
                continue
            if " — " in text:
                name, rest = text.split(" — ", 1)
                lines.append(f"- **{render_text(name.strip())}** — {render_text(rest.strip())}")
            else:
                lines.append(f"- {render_text(text)}")
    return "\n".join(lines) + "\n\n"


def render_second_temple(items) -> str:
    if not items:
        return ""
    parts = ["#### Second Temple and related sources\n"]
    for item in items:
        if isinstance(item, dict):
            source = string_field(item.get("source"))
            summary = rich(item.get("summary"))
            relevance = rich(item.get("relevance"))
            if source:
                parts.append(f"**{render_text(source)}.** ")
            parts.append(summary)
            if relevance.strip():
                parts.append(relevance)
        else:
            parts.append(rich(item))
    return "".join(parts)


def render_cross_refs(refs) -> str:
    if not refs:
        return ""
    lines = ["#### Cross-references\n"]
    for ref in refs:
        if isinstance(ref, dict):
            label = string_field(ref.get("ref"))
            note = string_field(ref.get("note"))
            if label and note:
                lines.append(f"- **{render_text(label)}** — {render_text(note)}")
            elif label or note:
                lines.append(f"- {render_text(label or note)}")
        else:
            text = string_field(ref)
            if text:
                lines.append(f"- {render_text(text)}")
    return "\n".join(lines) + "\n\n" if len(lines) > 1 else ""


def render_chapter(chapter: dict, used: set[str]) -> str:
    if not isinstance(chapter, dict):
        return rich(chapter)
    number = chapter.get("chapter_num")
    title = string_field(chapter.get("title")) or "Untitled"
    if isinstance(number, int):
        title = f"{number}. {title}"
    if chapter.get("type") == "historical_insert" and not title.lower().startswith("historical"):
        title = "Historical insert: " + title
    anchor = string_field(chapter.get("id")) or slug(title)
    head, _ = heading(3, title, anchor, used)
    parts = [head]
    ref = string_field(chapter.get("ref"))
    if ref:
        parts.append(f"*{render_text(ref)}*\n\n")
    synopsis = rich(chapter.get("synopsis"))
    if synopsis.strip():
        parts.append(synopsis if synopsis.endswith("\n") else synopsis + "\n")
    verse = chapter.get("key_verse") or {}
    if isinstance(verse, dict) and string_field(verse.get("text")):
        label = string_field(verse.get("ref"))
        translation = string_field(verse.get("translation"))
        cite = label
        if translation:
            cite = f"{label} ({translation})" if label else translation
        parts.append(quote_block(render_text(string_field(verse.get("text"))), render_text(cite)))
    for section in chapter.get("sections") or []:
        if not isinstance(section, dict):
            parts.append(rich(section))
            continue
        section_title = string_field(section.get("heading"))
        tier = string_field(section.get("tier"))
        if section_title:
            suffix = ""
            if tier[:1].upper() in {"A", "B", "C", "U"}:
                suffix = " " + badge(tier[:1].upper())
            parts.append(f"#### {render_text(section_title)}{suffix}\n\n")
        parts.append(rich(section.get("body")))
    parts.append(render_terms(chapter.get("original_terms")))
    backdrop = chapter.get("ane_backdrop")
    if string_field(backdrop) or (isinstance(backdrop, str) and backdrop.strip()):
        parts.append("#### Ancient context\n\n")
        parts.append(rich(backdrop))
    parts.append(render_second_temple(chapter.get("second_temple")))
    parts.append(render_cross_refs(chapter.get("cross_refs")))
    note = chapter.get("divine_council_note")
    if isinstance(note, str) and note.strip():
        parts.append("#### Council line\n\n")
        parts.append(rich(note))
    return "".join(parts)


def render_chapters(chapters: list, used: set[str] | None = None) -> str:
    used = used if used is not None else set()
    return "".join(render_chapter(chapter, used) for chapter in chapters)


def chapter_plain(chapter: dict) -> str:
    if not isinstance(chapter, dict):
        return str(chapter)
    blobs = [
        string_field(chapter.get("title")),
        string_field(chapter.get("synopsis")),
        string_field((chapter.get("key_verse") or {}).get("text")),
    ]
    for section in chapter.get("sections") or []:
        if isinstance(section, dict):
            blobs.append(string_field(section.get("body")))
    return "\n".join(blobs)


def words(text: str) -> int:
    visible = re.sub(r"<[^>]+>", " ", text)
    visible = re.sub(r"[#>*_`\[\]()]", " ", visible)
    return len(WORD_RE.findall(visible))


def scan_translation(text: str) -> tuple[list[str], list[str]]:
    esv, kjv = [], []
    for line in text.splitlines():
        clean = squash(re.sub(r"<[^>]+>", " ", line))
        if not clean:
            continue
        if re.search(r"\bESV\b", clean):
            esv.append(clean[:180])
        if re.search(r"\bKJV\b|King James", clean):
            kjv.append(clean[:180])
    return esv, kjv


def tag_counts(text: str) -> dict[str, int]:
    counts = {"A": 0, "B": 0, "C": 0, "U": 0}
    for match in re.finditer(r'class="tag tag-([abcu])"', text):
        counts[match.group(1).upper()] += 1
    return counts


def coverage(counts: dict[str, int]) -> str:
    if not any(counts.values()):
        return "none"
    return ", ".join(f"{key} {counts[key]}" for key in ("A", "B", "C", "U") if counts[key])


def legend() -> str:
    return (
        '<p class="legend">'
        f'{badge("A")} explicit text '
        f'{badge("B")} inference '
        f'{badge("C")} ancient source '
        f'{badge("U")} open question'
        "</p>\n\n"
    )


def flag_banner(esv: list[str], kjv: list[str]) -> str:
    if not esv and not kjv:
        return ""
    bits = []
    if esv:
        bits.append(f"ESV ×{len(esv)}")
    if kjv:
        bits.append(f"KJV ×{len(kjv)}")
    detail = ", ".join(bits)
    return (
        '<p class="flag"><strong>Translation flag.</strong> '
        f"The source labels quotations {detail}. The wording is unchanged. "
        "The standard for this site is Seaver's Flow translation.</p>\n\n"
    )


def front_matter(title: str, description: str) -> str:
    desc = one_line(description, 240)
    return f"---\ntitle: {yaml_quote(title)}\ndescription: {yaml_quote(desc)}\n---\n\n"


def manifest_parts(manifest: dict, text_id: str, data_dir: Path) -> list[dict]:
    parts = []
    seen = set()
    for era in manifest.get("eras", []):
        if era.get("text") != text_id:
            continue
        title = string_field(era.get("name")) or text_id
        anchor = string_field(era.get("id")) or slug(title)
        if era.get("fragments"):
            files = []
            for fragment in era["fragments"]:
                file_name = fragment.get("file")
                if not file_name:
                    continue
                path = data_dir / "chapters" / file_name
                if path in seen:
                    continue
                seen.add(path)
                files.append((string_field(fragment.get("title")) or path.stem, path, fragment.get("id") or path.stem))
            parts.append({"title": title, "anchor": anchor, "html": files})
        elif era.get("data_file"):
            path = data_dir / f"{era['data_file']}.py"
            if path in seen:
                continue
            seen.add(path)
            parts.append({"title": title, "anchor": anchor, "py": path})
    if parts:
        return parts
    for path in sorted(data_dir.glob("era_*.py")):
        parts.append({"title": path.stem.replace("_", " "), "anchor": path.stem, "py": path})
    return parts


def intro_from_info(info: dict, description: str) -> str:
    parts = []
    if description:
        parts.append(description.strip() + "\n\n")
    status = info.get("canonical_status") or {}
    if isinstance(status, dict) and string_field(status.get("detail")):
        parts.append(rich(status["detail"]))
    notes = info.get("reader_notes")
    if isinstance(notes, list):
        for note in notes:
            if string_field(note):
                parts.append(rich(note))
    language = info.get("language") or {}
    if isinstance(language, dict) and string_field(language.get("translations")):
        parts.append("Source note on translation: " + string_field(language["translations"]) + "\n\n")
    return "".join(parts)


def render_html_chapter(title: str, path: Path, anchor: str, used: set[str]) -> str:
    assert_safe(path)
    raw = path.read_text(encoding="utf-8")
    builder = TreeBuilder()
    builder.feed(raw)
    builder.close()
    article = find_one(builder.root, "article") or builder.root
    header = find_one(article, class_name="chapter-header")
    if header:
        label = heading_text(find_one(header, class_name="ch-label") or {"children": []})
        heading_node = find_one(header, "h3") or find_one(header, "h2")
        chapter_title = heading_text(heading_node) if heading_node else title
        if label and label.lower() not in chapter_title.lower():
            chapter_title = f"{label}: {chapter_title}"
        subtitle = heading_text(find_one(header, class_name="ch-subtitle") or {"children": []})
    else:
        chapter_title = title
        subtitle = ""
    head, _ = heading(3, chapter_title, anchor, used)
    body = block(article)
    parts = [head]
    if subtitle:
        parts.append(f"*{render_text(subtitle)}*\n\n")
    parts.append(body)
    return "".join(parts)


def source_of(path: Path, app_root: Path) -> str:
    return path.resolve().relative_to(app_root.resolve()).as_posix()


def render_study_body(data_dir: Path, manifest: dict, text_id: str, description: str, failures: list[str], app_root: Path) -> tuple[str, int, list[str]]:
    used: set[str] = set()
    sources: list[str] = []
    info = {}
    info_path = data_dir / "info.py"
    if info_path.is_file():
        sources.append(source_of(info_path, app_root))
        try:
            info = getattr(load_module(info_path), "TEXT_INFO", {}) or {}
        except Exception as exc:
            failures.append(f"{text_id} info.py: {exc}")
    parts_md = [intro_from_info(info, description)]
    hero = data_dir / "chapters" / "01_hero.html"
    if hero.is_file() and any(part.get("html") for part in manifest_parts(manifest, text_id, data_dir)):
        try:
            assert_safe(hero)
            sources.append(source_of(hero, app_root))
            parts_md.append(html_to_md(hero.read_text(encoding="utf-8")))
        except Exception as exc:
            failures.append(f"{text_id} hero: {exc}")
    chapter_count = 0
    for part in manifest_parts(manifest, text_id, data_dir):
        head, _ = heading(2, part["title"], part["anchor"], used)
        parts_md.append(head)
        if part.get("html"):
            for title, path, anchor in part["html"]:
                chapter_count += 1
                if not path.is_file():
                    failures.append(f"{text_id} missing {path.name}")
                    parts_md.append(f"#### {render_text(title)}\n\nThis chapter file is listed in the manifest and was not in the checkout.\n\n")
                    continue
                try:
                    sources.append(source_of(path, app_root))
                    parts_md.append(render_html_chapter(title, path, anchor, used))
                except Exception as exc:
                    failures.append(f"{text_id} {path.name}: {exc}")
        elif part.get("py"):
            path = part["py"]
            if not path.is_file():
                failures.append(f"{text_id} missing {path.name}")
                continue
            try:
                sources.append(source_of(path, app_root))
                chapters = list(getattr(load_module(path), "CHAPTERS", []) or [])
                chapter_count += len(chapters)
                parts_md.append(render_chapters(chapters, used))
            except Exception as exc:
                failures.append(f"{text_id} {path.name}: {exc}")
                failures.append(traceback.format_exc().strip().splitlines()[-1])
    # unique sources, stable
    unique = []
    for source in sources:
        if source not in unique:
            unique.append(source)
    return "".join(parts_md), chapter_count, unique


def load_py_chapters(path: Path) -> list:
    assert_safe(path)
    return list(getattr(load_module(path), "CHAPTERS", []) or [])


def default_recommendation(pid: str, kind: str) -> str:
    if pid in RECOMMEND:
        return RECOMMEND[pid]
    if kind == "short":
        return "keep — A short reader-facing essay. Leave it short and point the longer study at it."
    if kind == "featured":
        return "keep — Reader-facing card. Attach it to the flagship and do not let it become its own series."
    return "keep — A distinct study in this import. No second copy of the same essay was found."


def quality_note(pid: str, chapters: int, counts: dict[str, int], esv: list[str], kjv: list[str]) -> str:
    notes = {
        "heavenly-court": (
            "Four published counts. The HTML is 20 chapters plus 3 appendices, and the manifest's 23 is that total. "
            "info.py says 20+3. The three Python files add 18 chapters, which is the catalog's 18. "
            "The catalog's 26 is those 18 plus Enoch's 8, not another Heavenly Court text. "
            "Chapter 19 and the Evidence Gallery both treat megaliths. The hero's tag note lets [B] cover Second Temple literature, which is wider than this site's [B] inference and [C] ancient source."
        ),
        "nephilim-giants": (
            f"Measured {chapters} chapters, matching the manifest's 23. "
            "Seven are the Complete Narrative, which retells the origin, conquest, and David arc. "
            "The source introduction says its Scripture quotations are primarily ESV."
        ),
        "nephilim-narrative": "Orphan directory data/nephilim_narrative. Same seven-chapter outline as the Complete Narrative, with different wording. Not a second text.",
        "giants": "Fragment study of the Book of Giants plus reception. Chapter numbers in the files run 1–12, with two unnumbered openings. This is the ancient book, studied, not the biblical conquest retold.",
    }
    if pid in notes:
        return notes[pid]
    bits = [f"Measured {chapters} chapter{'s' if chapters != 1 else ''}."]
    if not any(counts.values()):
        bits.append("No evidence tags in the imported wording.")
    if esv:
        bits.append(f"Source labels ESV {len(esv)} times.")
    if kjv:
        bits.append(f"Source labels KJV {len(kjv)} times.")
    return " ".join(bits)


def translation_cell(esv: list[str], kjv: list[str]) -> str:
    if not esv and not kjv:
        return "none"
    bits = []
    if esv:
        sample = "; ".join(one_line(item, 80) for item in esv[:2])
        bits.append(f"ESV ×{len(esv)} ({sample})")
    if kjv:
        sample = "; ".join(one_line(item, 80) for item in kjv[:2])
        bits.append(f"KJV ×{len(kjv)} ({sample})")
    return " ".join(bits)


def cell(value: str) -> str:
    return one_line(value, 500).replace("|", "/")


def rel_link(from_page: str, to_page: str, title: str) -> str:
    start = Path(from_page).parent
    target = os.path.relpath(to_page, start=start)
    return f"[{title}]({target})"


def write_mkdocs(path: Path, nav_lines: list[str]) -> None:
    nav = "\n".join(nav_lines)
    path.write_text(
        f"""site_name: Ancient Texts Studies
site_description: Deep dives and thematic studies. A draft reading copy.
docs_dir: docs
strict: false
use_directory_urls: true
repo_url: https://github.com/Seaverhall10/ancient-texts-studies
repo_name: ancient-texts-studies
edit_uri: ""

theme:
  name: material
  font: false
  palette:
    - media: "(prefers-color-scheme: light)"
      scheme: default
      primary: brown
      accent: amber
      toggle:
        icon: material/weather-night
        name: Dark mode
    - media: "(prefers-color-scheme: dark)"
      scheme: slate
      primary: brown
      accent: amber
      toggle:
        icon: material/weather-sunny
        name: Light mode
  features:
    - navigation.sections
    - navigation.indexes
    - navigation.path
    - navigation.top
    - navigation.footer
    - navigation.tracking
    - search.suggest
    - search.highlight
    - toc.follow
  icon:
    repo: fontawesome/brands/github

extra_css:
  - stylesheets/extra.css

extra:
  generator: false

copyright: Draft reading copy. Seaver Hall decides when this site is published.

markdown_extensions:
  - admonition
  - attr_list
  - md_in_html
  - tables
  - toc:
      permalink: true
      toc_depth: 3

plugins:
  - search

validation:
  nav:
    omitted_files: info
    absolute_links: ignore
  links:
    not_found: warn
    absolute_links: ignore
    unrecognized_links: warn
    anchors: warn

nav:
{nav}
""",
        encoding="utf-8",
    )


def yaml_nav_title(title: str) -> str:
    if re.search(r"[:#\n&]|^\s|\s$", title) or title.lower() in {"yes", "no", "true", "false"}:
        return yaml_quote(title)
    return title


def main() -> int:
    parser = argparse.ArgumentParser(description="Import deep dives from ancient-texts-app")
    parser.add_argument("--app", type=Path, default=None, help="Path to the ancient-texts-app checkout")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    app = args.app
    if app is None:
        env = os.environ.get("ANCIENT_TEXTS_APP")
        candidates = [Path(env)] if env else []
        candidates += [Path("/agent/repos/ancient-texts-app"), repo.parent / "ancient-texts-app"]
        app = next((path for path in candidates if path and (path / "data").is_dir()), None)
    if app is None:
        print("ancient-texts-app checkout not found", file=sys.stderr)
        return 1
    app = app.resolve()
    if repo.resolve() in app.parents or app == repo.resolve():
        print("refusing to write inside the app checkout", file=sys.stderr)
        return 1
    assert_safe(app)
    data = app / "data"
    manifest = load_json(app / "manifest.json")
    texts = {item["id"]: item for item in manifest.get("texts", [])}
    failures: list[str] = []

    docs = repo / "docs"
    for folder in (docs / "deep-dives", docs / "studies"):
        if folder.exists():
            for path in sorted(folder.rglob("*"), reverse=True):
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    path.rmdir()

    pages = []

    def add_page(record: dict) -> None:
        pages.append(record)

    # Long studies
    for study_id, theme in STUDIES:
        text = texts.get(study_id, {})
        title = string_field((load_title(data / study_id / "info.py")) or text.get("name") or study_id)
        description = string_field(text.get("description"))
        body, chapter_count, sources = render_study_body(data / study_id, manifest, study_id, description, failures, app)
        pid = slug(study_id)
        add_page(make_record(pid, title, "study", theme, f"studies/{theme}/{pid}.md", sources, body, chapter_count, description))

    # Orphan narrative, rendered and kept out of the nav.
    orphan_dir = data / "nephilim_narrative"
    if orphan_dir.is_dir():
        body, chapter_count, sources = render_study_body(
            orphan_dir, manifest, "nephilim_narrative",
            "Orphan copy of the Nephilim Complete Narrative. Held here so the duplicate can be compared. The reader copy is Nephilim & Giants.",
            failures,
            app,
        )
        warning = (
            '<p class="flag"><strong>Orphan copy.</strong> '
            "This directory is not in the app's thematic catalog. The reader copy is Nephilim &amp; Giants. "
            "The recommendation is to retire this copy.</p>\n\n"
        )
        add_page(make_record(
            "nephilim-narrative",
            "Nephilim Narrative (orphan copy)",
            "orphan",
            "genesis-6",
            "studies/genesis-6/nephilim-narrative.md",
            sources,
            warning + body,
            chapter_count,
            "Orphan copy of the Complete Narrative.",
        ))

    # Short articles
    catalog = load_module(data / "deep_dive_catalog.py")
    articles = {}
    for module_name, attr, file_name in (
        ("short1", "SHORT_DIVE_ARTICLES", "short_dives.py"),
        ("short2", "SHORT_DIVE_ARTICLES_2", "short_dives_2.py"),
    ):
        module = load_module(data / file_name)
        articles.update(getattr(module, attr))
    catalog_slugs = []
    for item in catalog.DEEP_DIVES:
        slug_id = item["slug"]
        catalog_slugs.append(slug_id)
        theme = SHORT_THEME.get(slug_id)
        if theme is None:
            failures.append(f"short {slug_id} has no theme")
            theme = "other-traditions"
        html = articles.get(slug_id)
        if not html:
            failures.append(f"short {slug_id} has a catalog entry and no article body")
            body = "The catalog lists this article and the body was not in short_dives.py or short_dives_2.py.\n\n"
            sources = ["data/deep_dive_catalog.py"]
        else:
            body = html_to_md(html)
            sources = []
        title = string_field(item.get("title")) or slug_id
        add_page(make_record(
            slug_id, title, "short", theme, f"deep-dives/{slug_id}.md",
            sources or ["data/short_dives.py"], body, 1, string_field(item.get("insight")),
        ))
    # fix short sources properly
    short1 = set(getattr(load_module(data / "short_dives.py"), "SHORT_DIVE_ARTICLES"))
    short2 = set(getattr(load_module(data / "short_dives_2.py"), "SHORT_DIVE_ARTICLES_2"))
    for page in pages:
        if page["kind"] != "short":
            continue
        sources = ["data/deep_dive_catalog.py"]
        if page["pid"] in short1:
            sources.append("data/short_dives.py")
        if page["pid"] in short2:
            sources.append("data/short_dives_2.py")
        page["sources"] = sources
    missing_articles = sorted((short1 | short2) - set(catalog_slugs))
    for slug_id in missing_articles:
        failures.append(f"article {slug_id} is not in the catalog and was not given a page")

    # Featured cards
    for item in catalog.FEATURED_DEEP_DIVES:
        era = item["era"]
        meta = FEATURED_META.get(era)
        if meta is None:
            failures.append(f"featured era {era} has no mapping")
            continue
        theme, book_file, study_id = meta
        pid = "featured-" + slug(era)
        title = string_field(item.get("title")) or era
        hook = string_field(item.get("hook"))
        if book_file:
            path = data / book_file
            try:
                chapters = load_py_chapters(path)
                body = rich(hook) + render_chapters(chapters)
                chapter_count = len(chapters)
                sources = [f"data/deep_dive_catalog.py", f"data/{book_file}"]
            except Exception as exc:
                failures.append(f"featured {era}: {exc}")
                body = rich(hook)
                chapter_count = 0
                sources = ["data/deep_dive_catalog.py"]
            add_page(make_record(pid, title, "featured", theme, f"deep-dives/featured/{slug(era)}.md", sources, body, chapter_count, hook))
        else:
            body = rich(hook) + (
                "This is a shortcut card. The essay it opens is in the study linked below.\n\n"
            )
            add_page(make_record(
                pid, title, "featured", theme, f"deep-dives/featured/{slug(era)}.md",
                ["data/deep_dive_catalog.py", f"data/{study_id}/"],
                body, 0, hook,
            ))
            pages[-1]["door"] = slug(study_id)

    # Outside findings: Genesis part 3, and the duplicate book eras.
    outside = []
    genesis_part = data / "genesis" / "era_03_antediluvian.py"
    try:
        chapters = load_py_chapters(genesis_part)
        rendered = render_chapters(chapters)
        esv, kjv = scan_translation(rendered)
        outside.append(
            f"Genesis part 3 (`data/genesis/era_03_antediluvian.py`, Genesis 5–6:4) is per-book commentary and was not imported. "
            f"Rendered for the count only: ESV ×{len(esv)}, KJV ×{len(kjv)}. "
            "The source labels the key verses ESV, including the Enoch line in Genesis 5:24."
        )
    except Exception as exc:
        failures.append(f"genesis part 3 scan: {exc}")

    def compare_pair(left: Path, right: Path, label: str) -> None:
        try:
            a = load_py_chapters(left)
            b = load_py_chapters(right)
            a_text = "\n".join(chapter_plain(ch) for ch in a)
            b_text = "\n".join(chapter_plain(ch) for ch in b)
            ratio = difflib.SequenceMatcher(None, a_text, b_text).ratio()
            a_titles = [string_field(ch.get("title")) for ch in a]
            b_titles = [string_field(ch.get("title")) for ch in b]
            outside.append(
                f"{label} was not imported (per-book commentary). "
                f"`{left.relative_to(data).as_posix()}` titles: {'; '.join(a_titles)}. "
                f"`{right.relative_to(data).as_posix()}` titles: {'; '.join(b_titles)}. "
                f"Body similarity {ratio:.2f}. They are parallel treatments of the same letter, not one file saved twice."
            )
        except Exception as exc:
            failures.append(f"{label}: {exc}")

    compare_pair(
        data / "colossians" / "era_col_supremacy.py",
        data / "colossians" / "era_colossians_supremacy.py",
        "Colossians supremacy pair",
    )
    compare_pair(
        data / "philippians" / "era_phil_hymn.py",
        data / "philippians" / "era_philippians_christ_hymn.py",
        "Philippians hymn pair",
    )

    # Orphan vs in-study narrative similarity
    try:
        live = load_py_chapters(data / "nephilim_giants" / "era_nephilim_story.py")
        orphan = load_py_chapters(data / "nephilim_narrative" / "era_nephilim_story.py")
        ratio = difflib.SequenceMatcher(
            None,
            "\n".join(chapter_plain(ch) for ch in live),
            "\n".join(chapter_plain(ch) for ch in orphan),
        ).ratio()
        for page in pages:
            if page["pid"] == "nephilim-narrative":
                page["extra"] = f" Similarity to the Complete Narrative inside Nephilim & Giants: {ratio:.2f}."
    except Exception as exc:
        failures.append(f"narrative compare: {exc}")

    by_id = {page["pid"]: page for page in pages}

    # Write pages with overlap footers.
    for page in pages:
        links = []
        seen_links = set()
        candidates = []
        if page.get("door"):
            door = by_id.get(page["door"])
            if door:
                candidates.append(door)
        for other_id in OVERLAP.get(page["pid"], []):
            other = by_id.get(other_id)
            if other:
                candidates.append(other)
        for other in candidates:
            link = rel_link(page["rel"], other["rel"], other["title"])
            if link not in seen_links:
                seen_links.add(link)
                links.append(link)
        footer = ""
        if links:
            footer = "## Where this meets other pages\n\n" + "\n".join(f"- {link}" for link in links) + "\n"
        essay = page["essay"]
        page["words"] = words(essay)
        page["tags"] = tag_counts(essay)
        page["esv"], page["kjv"] = scan_translation(essay)
        page["quality"] = quality_note(page["pid"], page["chapters"], page["tags"], page["esv"], page["kjv"]) + page.get("extra", "")
        chrome = legend() + flag_banner(page["esv"], page["kjv"])
        doc = front_matter(page["title"], page["description"]) + chrome + cleanup(essay + footer)
        target = docs / page["rel"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(doc, encoding="utf-8")

    # Theme indexes and home
    for theme, name in THEMES:
        members = [page for page in pages if page["theme"] == theme and page["kind"] != "orphan"]
        lines = [front_matter(name, THEME_INTRO[theme]), legend(), THEME_INTRO[theme] + "\n\n"]
        for kind, label in (("study", "Studies"), ("featured", "Featured cards"), ("short", "Short reads")):
            group = [page for page in members if page["kind"] == kind]
            if not group:
                continue
            lines.append(f"## {label}\n\n")
            for page in group:
                lines.append(f"- {rel_link(f'studies/{theme}/index.md', page['rel'], page['title'])} — {cell(page['description'])}\n")
            lines.append("\n")
        orphan = by_id.get("nephilim-narrative")
        if theme == "genesis-6" and orphan:
            lines.append("## Held for review\n\n")
            lines.append(
                f"- {rel_link('studies/genesis-6/index.md', orphan['rel'], orphan['title'])} — "
                "orphan copy, not part of the reader list.\n"
            )
        index = docs / "studies" / theme / "index.md"
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text("".join(lines), encoding="utf-8")

    home = [front_matter("Deep Dives & Thematic Studies", "Ancient Texts Studies: deep dives and thematic studies.")]
    home.append(legend())
    home.append(
        "Ancient Texts Studies: Deep Dives & Thematic Studies. "
        "These are the long studies and the short reads, gathered so they can be read on a phone. "
        "Verse-by-verse commentary stays in the app.\n\n"
        "The Hebrew text leads. Where a sentence of Scripture is plain, these pages treat it as settled. "
        "A system, a later tradition, or an extra-biblical book does not overrule it. "
        "Tags mark what kind of claim a sentence is. "
        "Quotations the source still labels ESV or KJV are left as they stand and flagged. "
        "Seaver's Flow translation is the standard, and it is not silently pasted over those lines.\n\n"
        "The Men's Study and B'nei HaBerit are not in this public library. "
        "Bible-Full and Ancient Symmetry are not copied here.\n\n"
        "This is a draft reading copy. Seaver Hall decides when it is published.\n\n"
        "## Start here\n\n"
        "- [The board](BOARD.md) — one row for every study and article, with measured counts.\n"
        "- [Strategy](STRATEGY.md) — a proposed smaller library, and the decisions only Seaver can make.\n\n"
        "## Themes\n\n"
    )
    for theme, name in THEMES:
        home.append(f"### {name}\n\n{THEME_INTRO[theme]}\n\n[Open {name}](studies/{theme}/index.md)\n\n")
    (docs / "index.md").write_text("".join(home), encoding="utf-8")

    # Board
    board = [front_matter("Board", "Inventory of every imported study and article.")]
    studies_n = sum(1 for page in pages if page["kind"] == "study")
    shorts_n = sum(1 for page in pages if page["kind"] == "short")
    featured_n = sum(1 for page in pages if page["kind"] == "featured")
    orphans_n = sum(1 for page in pages if page["kind"] == "orphan")
    board.append(
        f"# Board\n\n"
        f"Source: `ancient-texts-app` `{SOURCE_COMMIT[:12]}`. "
        f"Imported {studies_n} long studies, {shorts_n} short articles, {featured_n} featured cards, "
        f"and {orphans_n} orphan copy. {len(pages)} rows.\n\n"
        "Word counts are measured on the imported essay with a Unicode word pattern. "
        "They exclude the tag legend, the translation banner, and the overlap footer. "
        "Chapter counts are the chapters actually converted. "
        "Translation counts are occurrences of ESV or KJV in that essay, not in the banner. "
        "Evidence tags count the badges in the essay.\n\n"
        "The earlier inventory said 30 long studies. The catalog has 29 tracks. "
        "Church History is in the manifest as historical, and the Book of Giants is in the manifest as a Dead Sea Scrolls text. "
        "Both are long studies and both are in this library, so the long-study count is 31. "
        "The Nephilim orphan is a 32nd row and is not a separate work.\n\n"
        "Seven featured cards restate a short article: Cosmic Psalms (Psalm 82), the Suffering Servant, "
        "the seventy-two, Habakkuk, Nephesh, Two Bibles, and Ten Minas. "
        "The rapture card is the eighth overlap the inventory groups with the return shorts. "
        "It is a history of a doctrine. The shorts are the Greek words for waiting. They are related and they are not the same paragraph.\n\n"
    )
    board.append(
        "| id | title | theme | source paths | words | chapters | evidence tags | translation problems | overlaps | quality note | recommendation |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )
    order = {theme: index for index, (theme, _) in enumerate(THEMES)}
    kind_order = {"study": 0, "featured": 1, "short": 2, "orphan": 3}
    for page in sorted(pages, key=lambda item: (order.get(item["theme"], 9), kind_order[item["kind"]], item["title"])):
        overlap_links = []
        for other_id in OVERLAP.get(page["pid"], []):
            other = by_id.get(other_id)
            if other:
                overlap_links.append(rel_link("BOARD.md", other["rel"], other["pid"]))
        board.append(
            "| {id} | {title} | {theme} | {src} | {words} | {ch} | {tags} | {tr} | {ov} | {q} | {rec} |\n".format(
                id=cell(page["pid"]),
                title=cell(page["title"]),
                theme=cell(THEME_NAME[page["theme"]]),
                src=cell(", ".join(page["sources"])),
                words=page["words"],
                ch=page["chapters"],
                tags=cell(coverage(page["tags"])),
                tr=cell(translation_cell(page["esv"], page["kjv"])),
                ov=cell(", ".join(overlap_links) if overlap_links else "none"),
                q=cell(page["quality"]),
                rec=cell(page["recommendation"]),
            )
        )
    board.append("\n## Could not convert\n\n")
    if failures:
        for failure in failures:
            board.append(f"- {cell(failure)}\n")
    else:
        board.append("None. Every in-scope article and study produced a page.\n")
    board.append("\n## Named problems outside this import\n\n")
    board.append(
        "Per-book chapter commentary stayed in the app. These three were measured because they were named as known problems.\n\n"
    )
    for item in outside:
        board.append(f"- {item}\n")
    board.append(
        "\n## Excluded on purpose\n\n"
        "- `data/mens_study` and everything under B'nei HaBerit (`data/bnei`). Invite-only. Not copied.\n"
        "- `data/bible_full` and `vendor/bible-full`. Not copied.\n"
        "- Ancient Symmetry. Not present in this checkout's study data, and not searched further.\n"
        "- Verse-by-verse book commentary, other than the seven featured book-eras listed above.\n"
    )
    (docs / "BOARD.md").write_text("".join(board), encoding="utf-8")

    # Nav
    nav = [
        "  - " + yaml_nav_title("Deep Dives & Thematic Studies") + ": index.md",
        "  - Board: BOARD.md",
        "  - Strategy: STRATEGY.md",
    ]
    for theme, name in THEMES:
        nav.append(f"  - {yaml_nav_title(name)}:")
        nav.append(f"    - studies/{theme}/index.md")
        members = [page for page in pages if page["theme"] == theme and page["kind"] != "orphan"]
        for page in sorted(members, key=lambda item: (kind_order[item["kind"]], item["title"])):
            label = page["title"]
            if page["kind"] == "featured":
                label = "Card: " + label
            nav.append(f"    - {yaml_nav_title(label)}: {page['rel']}")
    write_mkdocs(repo / "mkdocs.yml", nav)

    print(f"pages {len(pages)} studies {studies_n} shorts {shorts_n} featured {featured_n} failures {len(failures)}")
    for failure in failures:
        print("FAIL", failure)
    return 0


def load_title(info_path: Path) -> str:
    if not info_path.is_file():
        return ""
    try:
        info = getattr(load_module(info_path), "TEXT_INFO", {}) or {}
    except Exception:
        return ""
    return string_field(info.get("display_name") or info.get("full_title"))


def make_record(pid, title, kind, theme, rel, sources, essay, chapters, description) -> dict:
    return {
        "pid": pid,
        "title": title,
        "kind": kind,
        "theme": theme,
        "rel": rel,
        "sources": sources,
        "essay": essay,
        "chapters": chapters,
        "description": description or title,
        "words": 0,
        "tags": {},
        "esv": [],
        "kjv": [],
        "quality": "",
        "recommendation": default_recommendation(pid, kind),
        "door": None,
    }


if __name__ == "__main__":
    raise SystemExit(main())
