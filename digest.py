#!/usr/bin/env python3
"""AI Research Radar — Multi-source daily AI/ML paper aggregator (Hugging Face Daily Papers + arXiv).

Outputs:
- digests/YYYY-MM-DD.md   (Categorized Markdown digest)
- digests/YYYY-MM-DD.bib  (Ready-to-use BibTeX citations for LaTeX / Overleaf)
- digests/latest.json     (Structured JSON feed)
- docs/data/latest.json   (Web Radar data bundle)
- feed.xml                (RSS 2.0 subscription feed)
- README.md               (Live landing page with top trending & code-available papers)
"""

from __future__ import annotations

import argparse
import html
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

CONFIG_PATH = Path("config.json")
DIGESTS_DIR = Path("digests")
DOCS_DATA_DIR = Path("docs/data")
INDEX_PATH = DIGESTS_DIR / "index.json"
README_PATH = Path("README.md")
FEED_PATH = Path("feed.xml")

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}
GITHUB_URL_RE = re.compile(r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
HF_URL_RE = re.compile(r"https?://huggingface\.co/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")

CATEGORY_LABELS = {
    "cs.CL": "LLMs & NLP",
    "cs.CV": "Computer Vision",
    "cs.LG": "Machine Learning",
    "cs.AI": "AI & Reasoning",
    "cs.RO": "Robotics & Agents",
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {
        "arxiv_categories": ["cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.RO"],
        "max_arxiv_results": 25,
        "max_hf_results": 25,
        "tracked_keywords": ["LLM", "Agent", "Reasoning", "RAG", "Diffusion", "Multimodal"],
    }


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def extract_code_url(text: str) -> str | None:
    for regex in (GITHUB_URL_RE, HF_URL_RE):
        match = regex.search(text)
        if match:
            return match.group(0).rstrip(".,);]")
    return None


def make_bibtex(paper: dict) -> str:
    raw_id = str(paper["id"]).replace(".", "_")
    first_author = (paper["authors"][0].split()[-1] if paper["authors"] else "author").lower()
    first_author = re.sub(r"[^a-z0-9]", "", first_author) or "research"
    year = str(paper["published"])[:4] or "2026"
    cite_key = f"{first_author}{year}_{raw_id}"
    authors_bib = " and ".join(paper["authors"]) if paper["authors"] else "Unknown"
    title_clean = str(paper["title"]).replace("{", "").replace("}", "")
    return (
        f"@article{{{cite_key},\n"
        f"  title={{{title_clean}}},\n"
        f"  author={{{authors_bib}}},\n"
        f"  journal={{arXiv preprint arXiv:{paper['id']}}},\n"
        f"  year={{{year}}},\n"
        f"  url={{{paper['abs_url']}}}\n"
        f"}}"
    )


def fetch_hf_daily_papers(limit: int) -> list[dict]:
    url = "https://huggingface.co/api/daily_papers"
    req = urllib.request.Request(url, headers={"User-Agent": "ai-research-radar/2.0"})
    papers: list[dict] = []
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            items = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return papers

    for item in items[:limit]:
        p = item.get("paper", {}) or {}
        arxiv_id = str(p.get("id", "")).strip()
        if not arxiv_id:
            continue
        title = clean_text(p.get("title") or item.get("title") or "")
        summary = clean_text(p.get("ai_summary") or p.get("summary") or item.get("summary") or "")
        raw_authors = p.get("authors") or []
        authors = [clean_text(a.get("name", "")) for a in raw_authors if isinstance(a, dict) and a.get("name")][:5]
        published = str(p.get("publishedAt") or item.get("publishedAt") or "")[:10]
        upvotes = int(p.get("upvotes") or 0)
        keywords = [str(k) for k in (p.get("ai_keywords") or [])[:5]]
        code_url = extract_code_url(summary + " " + str(p.get("summary") or ""))

        paper_obj = {
            "id": arxiv_id,
            "source": "Hugging Face Daily",
            "title": title,
            "authors": authors,
            "categories": ["Trending HF"],
            "domain": "Trending HF",
            "published": published,
            "upvotes": upvotes,
            "keywords": keywords,
            "summary": summary[:340] + ("..." if len(summary) > 340 else ""),
            "abs_url": f"https://arxiv.org/abs/{arxiv_id}",
            "pdf_url": f"https://arxiv.org/pdf/{arxiv_id}.pdf",
            "hf_url": f"https://huggingface.co/papers/{arxiv_id}",
            "code_url": code_url,
        }
        paper_obj["bibtex"] = make_bibtex(paper_obj)
        papers.append(paper_obj)

    papers.sort(key=lambda x: x["upvotes"], reverse=True)
    return papers


def fetch_arxiv_papers(categories: list[str], max_results: int) -> list[dict]:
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
    req = urllib.request.Request(url, headers={"User-Agent": "ai-research-radar/2.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        xml_data = resp.read()

    root = ET.fromstring(xml_data)
    papers: list[dict] = []
    for entry in root.findall("atom:entry", ATOM_NS):
        raw_id = entry.findtext("atom:id", default="", namespaces=ATOM_NS)
        arxiv_id = raw_id.rsplit("/", 1)[-1].split("v")[0]
        if not arxiv_id:
            continue
        title = clean_text(entry.findtext("atom:title", default="", namespaces=ATOM_NS))
        summary = clean_text(entry.findtext("atom:summary", default="", namespaces=ATOM_NS))
        published = entry.findtext("atom:published", default="", namespaces=ATOM_NS)[:10]
        authors = [
            clean_text(a.findtext("atom:name", default="", namespaces=ATOM_NS))
            for a in entry.findall("atom:author", ATOM_NS)
        ][:5]
        cats = [
            c.attrib.get("term", "")
            for c in entry.findall("atom:category", ATOM_NS)
            if c.attrib.get("term") in categories
        ] or ["cs.AI"]
        primary_cat = cats[0]
        domain = CATEGORY_LABELS.get(primary_cat, "AI & Reasoning")
        code_url = extract_code_url(summary)

        paper_obj = {
            "id": arxiv_id,
            "source": "arXiv",
            "title": title,
            "authors": authors,
            "categories": cats,
            "domain": domain,
            "published": published,
            "upvotes": 0,
            "keywords": [],
            "summary": summary[:340] + ("..." if len(summary) > 340 else ""),
            "abs_url": f"https://arxiv.org/abs/{arxiv_id}",
            "pdf_url": f"https://arxiv.org/pdf/{arxiv_id}.pdf",
            "hf_url": None,
            "code_url": code_url,
        }
        paper_obj["bibtex"] = make_bibtex(paper_obj)
        papers.append(paper_obj)

    return papers


def merge_papers(hf_papers: list[dict], arxiv_papers: list[dict], tracked_keywords: list[str]) -> list[dict]:
    by_id: dict[str, dict] = {}
    for p in hf_papers:
        by_id[p["id"]] = p
    for p in arxiv_papers:
        if p["id"] in by_id:
            existing = by_id[p["id"]]
            existing["categories"] = list(dict.fromkeys(existing["categories"] + p["categories"]))
            if not existing["code_url"] and p["code_url"]:
                existing["code_url"] = p["code_url"]
        else:
            by_id[p["id"]] = p

    merged = list(by_id.values())
    kw_lower = [k.lower() for k in tracked_keywords]
    for p in merged:
        hay = f"{p['title']} {p['summary']}".lower()
        matched = [tracked_keywords[i] for i, kw in enumerate(kw_lower) if kw in hay]
        p["matched_topics"] = matched
    return merged


def render_daily_markdown(date_str: str, papers: list[dict]) -> str:
    code_count = sum(1 for p in papers if p.get("code_url"))
    hf_count = sum(1 for p in papers if p.get("source") == "Hugging Face Daily")
    lines = [
        f"# AI Research Radar — {date_str}",
        "",
        f"> **{len(papers)}** curated papers (**{hf_count}** Hugging Face Daily Trending • **{code_count}** with Open-Source Code) | [Download BibTeX](./{date_str}.bib)",
        "",
    ]
    for idx, p in enumerate(papers, 1):
        badges = [f"`{p['domain']}`"]
        if p.get("upvotes", 0) > 0:
            badges.append(f"`▲ {p['upvotes']} HF Upvotes`")
        if p.get("code_url"):
            badges.append("[💻 Code](%s)" % p["code_url"])
        authors_str = ", ".join(p["authors"]) or "Unknown"
        lines.extend(
            [
                f"## {idx}. {p['title']}",
                f"- **Meta:** {p['published']} • {' • '.join(badges)}",
                f"- **Authors:** {authors_str}",
                f"- **Links:** [arXiv]({p['abs_url']}) • [PDF]({p['pdf_url']})"
                + (f" • [HF Paper]({p['hf_url']})" if p.get("hf_url") else ""),
                "",
                f"> {p['summary']}",
                "",
            ]
        )
    return "\n".join(lines)


def render_rss(date_str: str, papers: list[dict]) -> str:
    items_xml = []
    for p in papers[:25]:
        title = html.escape(p["title"])
        link = html.escape(p["abs_url"])
        desc = html.escape(f"[{p['domain']}] {p['summary']} (PDF: {p['pdf_url']})")
        guid = html.escape(p["id"])
        items_xml.append(
            f"    <item>\n"
            f"      <title>{title}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid isPermaLink=\"false\">{guid}</guid>\n"
            f"      <description>{desc}</description>\n"
            f"    </item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        "    <title>AI Research Radar — Daily ML &amp; AI Digest</title>\n"
        "    <link>https://github.com/AM-mirzanejad/ai-research-radar</link>\n"
        "    <description>Daily curated Hugging Face Trending &amp; arXiv AI/ML papers with BibTeX &amp; code links.</description>\n"
        f"    <lastBuildDate>{date_str}</lastBuildDate>\n"
        + "\n".join(items_xml)
        + "\n  </channel>\n</rss>\n"
    )


def render_readme(date_str: str, papers: list[dict], archive_dates: list[str]) -> str:
    trending = [p for p in papers if p.get("source") == "Hugging Face Daily"][:8]
    with_code = [p for p in papers if p.get("code_url")][:6]
    latest_arxiv = [p for p in papers if p.get("source") == "arXiv"][:8]

    def make_rows(subset: list[dict]) -> list[str]:
        rows = []
        for p in subset:
            title_esc = str(p["title"]).replace("|", "\\|")
            upv = f"▲ {p['upvotes']}" if p.get("upvotes") else "—"
            code_cell = f"[💻 Repo]({p['code_url']})" if p.get("code_url") else "—"
            rows.append(
                f"| [{title_esc}]({p['abs_url']}) | `{p['domain']}` | {upv} | {code_cell} | [PDF]({p['pdf_url']}) |"
            )
        return rows

    archive_links = " • ".join(f"[{d}](./digests/{d}.md)" for d in archive_dates[:14])

    return "\n".join(
        [
            '<div align="center">',
            "  <h1>🛰️ AI Research Radar</h1>",
            "  <p><strong>Daily Trending AI/ML Papers • Hugging Face + arXiv • Auto-Generated BibTeX, RSS &amp; Live Search App</strong></p>",
            "  <p>",
            '    <a href="https://am-mirzanejad.github.io/ai-research-radar/"><img src="https://img.shields.io/badge/Live_Web_App-Search_%26_Copy_BibTeX-0EA5E9?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Live Web App" /></a>',
            '    <a href="./feed.xml"><img src="https://img.shields.io/badge/RSS_Feed-Subscribe-F59E0B?style=for-the-badge&logo=rss&logoColor=white" alt="RSS Feed" /></a>',
            f'    <a href="./digests/{date_str}.bib"><img src="https://img.shields.io/badge/BibTeX-Download_Today-10B981?style=for-the-badge&logo=latex&logoColor=white" alt="BibTeX" /></a>',
            "  </p>",
            "</div>",
            "",
            "---",
            "",
            "## ✨ Why Researchers & Engineers Use This",
            "- 🔥 **Dual-Source Signal:** Combines **Hugging Face Daily Papers** (ranked by community upvotes) with fresh **arXiv** preprints (`cs.AI`, `cs.LG`, `cs.CL`, `cs.CV`, `cs.RO`).",
            "- 💻 **Open-Source Code Detection:** Automatically extracts GitHub & Hugging Face model/code links from paper abstracts.",
            "- 📚 **1-Click LaTeX BibTeX:** Every daily digest exports a ready-to-use `.bib` file (`digests/YYYY-MM-DD.bib`) plus 1-click Copy BibTeX in the Web App.",
            "- 🌐 **Interactive Web Radar (`docs/index.html`):** Instant search, topic filters, and `Has Code` filtering on GitHub Pages.",
            "- 📡 **Zero-Dependency CLI & Forkable Config:** Edit `config.json` to track your own research keywords (`LLM`, `Agent`, `Diffusion`, `ECG`, etc.).",
            "",
            f"## 🔥 Top Trending AI Papers ({date_str})",
            "",
            "| Title | Category | HF Upvotes | Code | PDF |",
            "| :--- | :--- | :---: | :---: | :---: |",
            *(make_rows(trending) or make_rows(papers[:8])),
            "",
            "## 💻 Papers with Open-Source Code",
            "",
            "| Title | Category | HF Upvotes | Code | PDF |",
            "| :--- | :--- | :---: | :---: | :---: |",
            *(make_rows(with_code) or ["| *No GitHub/HF code URLs extracted in today's batch* | — | — | — | — |"]),
            "",
            "## 🆕 Fresh from arXiv",
            "",
            "| Title | Category | HF Upvotes | Code | PDF |",
            "| :--- | :--- | :---: | :---: | :---: |",
            *(make_rows(latest_arxiv) or make_rows(papers[:8])),
            "",
            "## 🛠️ CLI Usage & Customization",
            "```bash",
            "# Run full daily digest (Markdown + BibTeX + RSS + JSON)",
            "python3 digest.py",
            "",
            "# Filter by keyword or only papers with GitHub code",
            'python3 digest.py --topic "agent" --code-only',
            "```",
            "",
            "## 📅 Daily Archive",
            archive_links or f"[{date_str}](./digests/{date_str}.md)",
            "",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Research Radar — Daily arXiv + Hugging Face Paper Digest")
    parser.add_argument("--topic", type=str, default="", help="Optional keyword filter for CLI inspection")
    parser.add_argument("--code-only", action="store_true", help="Show only papers with detected GitHub/HF code")
    args = parser.parse_args()

    cfg = load_config()
    hf_papers = fetch_hf_daily_papers(int(cfg.get("max_hf_results", 25)))
    arxiv_papers = fetch_arxiv_papers(
        cfg.get("arxiv_categories", ["cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.RO"]),
        int(cfg.get("max_arxiv_results", 25)),
    )
    papers = merge_papers(hf_papers, arxiv_papers, cfg.get("tracked_keywords", []))

    if args.topic or args.code_only:
        filtered = papers
        if args.topic:
            q = args.topic.lower()
            filtered = [p for p in filtered if q in f"{p['title']} {p['summary']}".lower()]
        if args.code_only:
            filtered = [p for p in filtered if p.get("code_url")]
        for i, p in enumerate(filtered[:15], 1):
            print(f"{i}. [{p['domain']}] {p['title']}\n   PDF: {p['pdf_url']} | Code: {p.get('code_url') or 'N/A'}")
        return

    DIGESTS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    (DIGESTS_DIR / f"{today_str}.md").write_text(render_daily_markdown(today_str, papers), encoding="utf-8")
    (DIGESTS_DIR / f"{today_str}.bib").write_text("\n\n".join(p["bibtex"] for p in papers) + "\n", encoding="utf-8")

    payload = {
        "updated_at": today_str,
        "total": len(papers),
        "hf_count": sum(1 for p in papers if p.get("source") == "Hugging Face Daily"),
        "code_count": sum(1 for p in papers if p.get("code_url")),
        "papers": papers,
    }
    payload_json = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    (DIGESTS_DIR / "latest.json").write_text(payload_json, encoding="utf-8")
    (DOCS_DATA_DIR / "latest.json").write_text(payload_json, encoding="utf-8")

    index_data: dict[str, dict] = {}
    if INDEX_PATH.exists():
        try:
            index_data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        except Exception:
            index_data = {}

    index_data[today_str] = {
        "count": len(papers),
        "hf_count": payload["hf_count"],
        "code_count": payload["code_count"],
        "markdown": f"digests/{today_str}.md",
        "bibtex": f"digests/{today_str}.bib",
    }
    INDEX_PATH.write_text(json.dumps(index_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    archive_dates = sorted(index_data.keys(), reverse=True)
    FEED_PATH.write_text(render_rss(today_str, papers), encoding="utf-8")
    README_PATH.write_text(render_readme(today_str, papers, archive_dates), encoding="utf-8")
    print(f"Radar updated: {len(papers)} papers ({payload['hf_count']} HF, {payload['code_count']} with code)")


if __name__ == "__main__":
    main()
