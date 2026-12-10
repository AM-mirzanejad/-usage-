#!/usr/bin/env python3
"""Daily AI/ML Research Digest — fetches recent papers from arXiv across cs.AI, cs.LG, cs.CL, and cs.CV."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

CATEGORIES = ["cs.AI", "cs.LG", "cs.CL", "cs.CV"]
MAX_RESULTS = 20
DIGESTS_DIR = Path("digests")
INDEX_PATH = DIGESTS_DIR / "index.json"
README_PATH = Path("README.md")

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def fetch_arxiv_papers(categories: list[str], max_results: int = MAX_RESULTS) -> list[dict[str, object]]:
    query = " OR ".join(f"cat:{cat}" for cat in categories)
    params = urllib.parse.urlencode(
        {
            "search_query": query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    url = f"https://export.arxiv.org/api/query?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "ai-research-daily-digest/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        xml_data = resp.read()

    root = ET.fromstring(xml_data)
    papers: list[dict[str, object]] = []
    seen_ids: set[str] = set()

    for entry in root.findall("atom:entry", ATOM_NS):
        raw_id = entry.findtext("atom:id", default="", namespaces=ATOM_NS)
        arxiv_id = raw_id.rsplit("/", 1)[-1]
        if not arxiv_id or arxiv_id in seen_ids:
            continue
        seen_ids.add(arxiv_id)

        title = clean_text(entry.findtext("atom:title", default="", namespaces=ATOM_NS))
        summary = clean_text(entry.findtext("atom:summary", default="", namespaces=ATOM_NS))
        published = entry.findtext("atom:published", default="", namespaces=ATOM_NS)[:10]
        authors = [
            clean_text(a.findtext("atom:name", default="", namespaces=ATOM_NS))
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        cats = [
            c.attrib.get("term", "")
            for c in entry.findall("atom:category", ATOM_NS)
            if c.attrib.get("term") in CATEGORIES
        ]
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        abs_url = f"https://arxiv.org/abs/{arxiv_id}"

        papers.append(
            {
                "id": arxiv_id,
                "title": title,
                "authors": authors[:4],
                "categories": cats or ["cs.AI"],
                "published": published,
                "summary": summary[:320] + ("..." if len(summary) > 320 else ""),
                "abs_url": abs_url,
                "pdf_url": pdf_url,
            }
        )

    return papers


def render_daily_markdown(date_str: str, papers: list[dict[str, object]]) -> str:
    lines = [
        f"# AI & ML Research Digest — {date_str}",
        "",
        f"Collected **{len(papers)}** recent papers from arXiv (`cs.AI`, `cs.LG`, `cs.CL`, `cs.CV`).",
        "",
    ]
    for idx, p in enumerate(papers, 1):
        authors_str = ", ".join(p["authors"])
        cats_str = " ".join(f"`{c}`" for c in p["categories"])
        lines.extend(
            [
                f"## {idx}. {p['title']}",
                f"- **Published:** {p['published']} | **Categories:** {cats_str}",
                f"- **Authors:** {authors_str}",
                f"- **Links:** [Abstract]({p['abs_url']}) • [PDF]({p['pdf_url']})",
                "",
                f"> {p['summary']}",
                "",
            ]
        )
    return "\n".join(lines)


def render_readme(date_str: str, papers: list[dict[str, object]], archive_dates: list[str]) -> str:
    table_rows = []
    for p in papers[:10]:
        cats = ", ".join(f"`{c}`" for c in p["categories"])
        title_esc = str(p["title"]).replace("|", "\\|")
        table_rows.append(
            f"| [{title_esc}]({p['abs_url']}) | {cats} | {p['published']} | [PDF]({p['pdf_url']}) |"
        )

    archive_links = " • ".join(f"[{d}](./digests/{d}.md)" for d in archive_dates[:14])

    return "\n".join(
        [
            "# AI Research Daily Digest",
            "",
            "Automated daily tracker of recent **Artificial Intelligence**, **Machine Learning**, **NLP**, and **Computer Vision** preprints from the official [arXiv API](https://arxiv.org/help/api).",
            "",
            "## Features",
            "- Fetches latest papers across `cs.AI`, `cs.LG`, `cs.CL`, and `cs.CV` using Python's standard library (`urllib` + `xml.etree.ElementTree`, zero external dependencies).",
            "- Generates clean daily Markdown digests in [`digests/`](./digests/) and maintains a JSON index in [`digests/index.json`](./digests/index.json).",
            "- Runs automatically once per day via GitHub Actions (`.github/workflows/daily-digest.yml`).",
            "",
            "## Local Usage",
            "```bash",
            "python3 digest.py",
            "```",
            "",
            f"## Latest Papers ({date_str})",
            "",
            "| Title | Categories | Published | PDF |",
            "| :--- | :--- | :--- | :--- |",
            *table_rows,
            "",
            "## Recent Daily Digests",
            archive_links or f"[{date_str}](./digests/{date_str}.md)",
            "",
        ]
    )


def main() -> None:
    DIGESTS_DIR.mkdir(parents=True, exist_ok=True)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    papers = fetch_arxiv_papers(CATEGORIES, MAX_RESULTS)
    daily_path = DIGESTS_DIR / f"{today_str}.md"
    daily_path.write_text(render_daily_markdown(today_str, papers), encoding="utf-8")

    index_data: dict[str, dict[str, object]] = {}
    if INDEX_PATH.exists():
        try:
            index_data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        except Exception:
            index_data = {}

    index_data[today_str] = {
        "count": len(papers),
        "categories": CATEGORIES,
        "file": f"digests/{today_str}.md",
        "top_ids": [p["id"] for p in papers[:5]],
    }
    INDEX_PATH.write_text(json.dumps(index_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    archive_dates = sorted(index_data.keys(), reverse=True)
    README_PATH.write_text(render_readme(today_str, papers, archive_dates), encoding="utf-8")
    print(f"Saved {len(papers)} papers to {daily_path} and updated {README_PATH}")


if __name__ == "__main__":
    main()
