# Ancient Texts Studies: Deep Dives & Thematic Studies

This repository is the single source of truth for the long-form deep dives and thematic studies that accompany the [Ancient Texts](https://ancient-texts-app.web.app) app. The app links out here so the studies can be read, shared, and kept in one place.

Anyone with the link can read these studies.

## Purpose

The studies gather Scripture and ancient sources on topics that run across books: Genesis 6 and the Watchers, the Divine Council and Heavenly Court, end times, Messiah and covenant, canon and the Dead Sea Scrolls, and related themes. Each study is meant to read straight through on a phone, with a table of contents and evidence tags.

Verse-by-verse commentary for each book stays in the app. This repository is for the long-form work only.

## Status

The studies are in this repository as a MkDocs reading site. The site is a draft. GitHub Pages is not enabled, and nothing here is published until Seaver Hall says so.

Build locally:

```bash
pip install -r requirements.txt
mkdocs build --strict
```

`tools/import_from_app.py` reads the private app checkout and writes Markdown. It does not modify that repository. Re-running it needs a local clone. The committed pages are what the site builds.
