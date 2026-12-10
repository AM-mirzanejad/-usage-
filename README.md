<div align="center">
  <h1>📡 AI Research Radar</h1>
  <p><strong>Automated Daily AI/ML Paper Tracker — HuggingFace Daily Papers, Live arXiv Search, Reading List &amp; BibTeX / RIS / RSS</strong></p>
  <p>
    <a href="https://am-mirzanejad.github.io/ai-research-radar/"><img src="https://img.shields.io/badge/Live_Radar-Open_Web_App-0EA5E9?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Live Radar" /></a>
    <img src="https://img.shields.io/badge/Release-v2.0-6366F1?style=for-the-badge" alt="v2.0" />
    <img src="https://img.shields.io/badge/Bilingual-EN_LTR_%7C_FA_RTL-10B981?style=for-the-badge" alt="Bilingual" />
    <img src="https://img.shields.io/badge/Export-BibTeX_%7C_RIS_%7C_Markdown_%7C_RSS-F59E0B?style=for-the-badge" alt="Exports" />
  </p>
  <p>
    <a href="#-english-documentation">🇺🇸 English Documentation</a> •
    <a href="#-مستندات-فارسی">🇮🇷 مستندات فارسی</a>
  </p>
</div>

<p align="center">
  <img src="./assets/radar-preview.svg" alt="AI Research Radar v2.0 Preview" width="100%" />
</p>

---

## 🇺🇸 English Documentation

### ✨ Key Features

- 🤖 **Automated Daily Digest (`daily-digest.yml` + `digest.py`):** Automatically fetches trending **HuggingFace Daily Papers** and **arXiv** AI/ML papers every day, updates `docs/data/latest.json`, `digests/*.md`, `digests/*.bib`, and `feed.xml` (RSS).
- 🔎 **Live arXiv Search in Browser:** Search *all* of arXiv directly from the web UI (`export.arxiv.org/api/query`) and merge results into your workspace.
- 🏷️ **Smart Topic Radar:** Auto-tags papers into `LLM`, `Agents`, `Vision`, `Multimodal`, `Reasoning`, `RAG`, `Medical AI`, and `RL` with 1-click topic pills and source/code filters.
- ★ **Personal Reading List & Notes (`localStorage`):** Star papers, track reading status (`Unread`, `Reading`, `Done`), and keep personal thesis/literature-review notes.
- 📚 **1-Click Academic Citations & Batch Export:** Copy **BibTeX**, **APA**, or **IEEE** per paper, or export filtered/saved papers as **`.bib`**, **`.ris` (Zotero/Mendeley)**, or **`.md`**.
- 🌐 **100% Bilingual (`EN LTR` ↔ `FA RTL`):** Full English & Persian UI support.

### 🧪 Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

<div dir="rtl">

## 🇮🇷 مستندات فارسی

**AI Research Radar** یک رادار خودکار و روزانه برای پیگیری مقالات هوش مصنوعی و یادگیری ماشین است که هر روز مقالات برتر **HuggingFace Daily Papers** و **arXiv** را جمع‌آوری کرده و در یک داشبورد تعاملی، دوزبانه (**فارسی RTL / انگلیسی LTR**) و بدون نیاز به سرور ارائه می‌دهد.

🔗 **نسخهٔ زنده وب:** [ورود به داشبورد AI Research Radar](https://am-mirzanejad.github.io/ai-research-radar/)

### ✨ امکانات کلیدی

- 🤖 **به‌روزرسانی خودکار روزانه (`daily-digest.yml`):** دریافت خودکار مقالات روز HuggingFace و arXiv و تولید فایل‌های JSON، Markdown، BibTeX و فید **RSS** (`feed.xml`).
- 🔎 **جستجوی زنده در کل آرشیو arXiv:** علاوه‌بر مقالات روز، می‌توانید هر کلیدواژه دلخواه را مستقیم از مرورگر در کل arXiv جستجو کنید.
- 🏷️ **رادار موضوعات داغ روز:** برچسب‌گذاری خودکار مقالات در دسته‌های `LLM`، `Agents`، `Vision`، `Multimodal`، `Reasoning`، `RAG`، `Medical AI` و `RL` + فیلتر مقالات دارای کد گیت‌هاب.
- ★ **لیست مطالعه و یادداشت شخصی:** نشانه‌گذاری مقالات مهم، تعیین وضعیت مطالعه (`Unread / Reading / Done`) و ثبت یادداشت برای پایان‌نامه یا مرور ادبیات.
- 📚 **خروجی استناد دانشگاهی:** کپی یک‌کلیکهٔ فرمت‌های **BibTeX**، **APA** و **IEEE** برای هر مقاله و خروجی گروهی **`.bib`**، **`.ris`** (مناسب Zotero و Mendeley) و **`.md`**.

</div>
