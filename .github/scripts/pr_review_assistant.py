#!/usr/bin/env python3
"""PR & Code Review Assistant — analyzes git diffs for scope, security, hygiene, and test coverage.

Works both locally as a CLI tool and in GitHub Actions (posting/updating a sticky PR review comment).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

COMMENT_MARKER = "<!-- pr-review-assistant -->"

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("GitHub Token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35,}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("OpenAI-style Secret", re.compile(r"\bsk-[A-Za-z0-9]{24,}\b")),
]

UNSAFE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Dynamic eval()", re.compile(r"\beval\s*\(")),
    ("dangerouslySetInnerHTML", re.compile(r"\bdangerouslySetInnerHTML\b")),
    ("Direct innerHTML assignment", re.compile(r"\.innerHTML\s*=")),
]

DEBUG_PATTERN = re.compile(r"\b(?:console\.log|debugger)\b")
TODO_PATTERN = re.compile(r"\b(?:TODO|FIXME|HACK|XXX)\b")


@dataclass
class DiffReport:
    files_changed: list[str] = field(default_factory=list)
    added_lines: int = 0
    deleted_lines: int = 0
    modules: dict[str, int] = field(default_factory=dict)
    security_findings: list[str] = field(default_factory=list)
    hygiene_findings: list[str] = field(default_factory=list)
    large_files: list[tuple[str, int]] = field(default_factory=list)

    @property
    def size_label(self) -> str:
        total = self.added_lines + self.deleted_lines
        if total < 50:
            return "XS"
        if total < 200:
            return "S"
        if total < 500:
            return "M"
        if total < 1000:
            return "L"
        return "XL"

    @property
    def risk_level(self) -> str:
        if self.security_findings:
            return "HIGH"
        if self.size_label in ("L", "XL") or len(self.hygiene_findings) >= 4:
            return "MEDIUM"
        return "LOW"


def classify_module(path: str) -> str:
    if path.startswith("web/"):
        return "Web UI"
    if path.startswith("generator/"):
        return "LaTeX Generator"
    if path.startswith(".github/"):
        return "CI & Workflows"
    if "test" in path.lower() or path.startswith("scripts/"):
        return "Scripts & Tests"
    if path.startswith("docs/") or path.startswith("samples/") or path.endswith(".md"):
        return "Docs & Samples"
    return "Other"


def analyze_diff_text(diff_text: str, repo_root: Path | None = None) -> DiffReport:
    report = DiffReport()
    current_file = ""
    seen_files: set[str] = set()

    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            if current_file and current_file not in seen_files:
                seen_files.add(current_file)
                report.files_changed.append(current_file)
                mod = classify_module(current_file)
                report.modules[mod] = report.modules.get(mod, 0) + 1
                if repo_root is not None:
                    fpath = repo_root / current_file
                    if fpath.is_file():
                        size_kb = fpath.stat().st_size // 1024
                        if size_kb > 500 and not current_file.endswith((".pdf", ".png", ".docx")):
                            report.large_files.append((current_file, size_kb))
            continue

        if line.startswith("--- ") or line.startswith("@@") or line.startswith("diff --git"):
            continue

        if line.startswith("+"):
            content = line[1:]
            report.added_lines += 1

            # Skip scanner self-definitions
            if current_file.endswith("pr_review_assistant.py") or "test_pr_review_assistant" in current_file:
                continue

            for label, pat in SECRET_PATTERNS:
                if pat.search(content):
                    report.security_findings.append(f"Potential **{label}** in `{current_file}`")

            if current_file.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs")):
                for label, pat in UNSAFE_PATTERNS:
                    if pat.search(content):
                        report.security_findings.append(f"**{label}** added in `{current_file}`")
                if current_file.startswith(("web/src/", "generator/src/")) and DEBUG_PATTERN.search(content):
                    report.hygiene_findings.append(f"Debug statement (`console.log`/`debugger`) in `{current_file}`")

            if TODO_PATTERN.search(content):
                report.hygiene_findings.append(f"New `TODO/FIXME` marker in `{current_file}`")

        elif line.startswith("-"):
            report.deleted_lines += 1

    has_src_change = any(f.startswith(("web/src/", "generator/src/")) for f in report.files_changed)
    has_test_change = any("test" in f.lower() for f in report.files_changed)
    if has_src_change and not has_test_change:
        report.hygiene_findings.append("Source files (`src/`) modified without accompanying test changes.")

    if report.size_label == "XL":
        report.hygiene_findings.append(
            f"Large PR (`{report.added_lines + report.deleted_lines}` changed lines) — consider splitting for easier review."
        )

    return report


def render_markdown(report: DiffReport, base_ref: str, head_ref: str) -> str:
    mod_summary = ", ".join(f"`{k}` ({v})" for k, v in sorted(report.modules.items())) or "None"
    sec_block = (
        "\n".join(f"- 🔴 {item}" for item in dict.fromkeys(report.security_findings))
        if report.security_findings
        else "- ✅ No hardcoded secrets or unsafe DOM/eval patterns detected."
    )
    hygiene_items = list(dict.fromkeys(report.hygiene_findings))
    for path, kb in report.large_files:
        hygiene_items.append(f"Large file added: `{path}` ({kb} KB)")
    hygiene_block = (
        "\n".join(f"- 🟡 {item}" for item in hygiene_items)
        if hygiene_items
        else "- ✅ Clean diff: no debug leftovers, TODOs, or oversized files."
    )

    checklist = [
        "- [ ] Changes match the linked issue / PR description",
        "- [ ] Build passes (`cd web && npm run build`)" if "Web UI" in report.modules else "- [ ] Relevant scripts/tests pass",
        "- [ ] No unintended side effects or formatting regressions",
    ]

    return "\n".join(
        [
            COMMENT_MARKER,
            "## 🤖 PR & Code Review Assistant",
            "",
            f"| Metric | Value |",
            f"| :--- | :--- |",
            f"| **Diff Range** | `{base_ref}...{head_ref}` |",
            f"| **PR Size** | **{report.size_label}** (`+{report.added_lines}` / `-{report.deleted_lines}` across `{len(report.files_changed)}` files) |",
            f"| **Risk Level** | **{report.risk_level}** |",
            f"| **Affected Modules** | {mod_summary} |",
            "",
            "### 🔒 Security & Secret Scan",
            sec_block,
            "",
            "### 🧹 Code Hygiene & Test Coverage",
            hygiene_block,
            "",
            "### ✅ Reviewer Checklist",
            *checklist,
            "",
        ]
    )


def post_sticky_pr_comment(markdown: str) -> None:
    token = os.environ.get("GITHUB_TOKEN", "")
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not (token and event_path and repo and Path(event_path).is_file()):
        return

    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    pr_number = (event.get("pull_request") or {}).get("number")
    if not pr_number:
        return

    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "pr-review-assistant",
    }
    comments_url = f"https://api.github.com/repos/{repo}/issues/{pr_number}/comments"
    req = urllib.request.Request(comments_url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        comments = json.loads(resp.read().decode("utf-8"))

    existing_id = None
    for c in comments:
        if COMMENT_MARKER in (c.get("body") or ""):
            existing_id = c.get("id")
            break

    body_bytes = json.dumps({"body": markdown}).encode("utf-8")
    if existing_id:
        patch_url = f"https://api.github.com/repos/{repo}/issues/comments/{existing_id}"
        req2 = urllib.request.Request(patch_url, data=body_bytes, headers=headers, method="PATCH")
    else:
        req2 = urllib.request.Request(comments_url, data=body_bytes, headers=headers, method="POST")

    with urllib.request.urlopen(req2, timeout=15):
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze git diff and generate PR Review report")
    parser.add_argument("--base", default="main", help="Base git ref (default: main)")
    parser.add_argument("--head", default="HEAD", help="Head git ref (default: HEAD)")
    parser.add_argument("--post-comment", action="store_true", help="Post/update sticky PR comment in GitHub Actions")
    args = parser.parse_args()

    proc = subprocess.run(
        ["git", "diff", "--unified=0", f"{args.base}...{args.head}"],
        capture_output=True,
        text=True,
        check=False,
    )
    diff_text = proc.stdout if proc.returncode == 0 else ""
    report = analyze_diff_text(diff_text, Path.cwd())
    md = render_markdown(report, args.base, args.head)
    print(md)

    if args.post_comment:
        post_sticky_pr_comment(md)


if __name__ == "__main__":
    main()
