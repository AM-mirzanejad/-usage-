const STORAGE_KEY = 'ai_research_radar_reading_v2';

const TOPIC_RULES = [
  { id: 'LLM', re: /\b(llm|language model|transformer|gpt|llama|qwen|token)\b/i },
  { id: 'Agents', re: /\b(agent|agentic|tool[- ]use|workflow|multi-agent)\b/i },
  { id: 'Vision', re: /\b(vision|image|video|diffusion|vit|segmentation|3d)\b/i },
  { id: 'Multimodal', re: /\b(multimodal|omnimodal|vlm|audio-visual|speech)\b/i },
  { id: 'Reasoning', re: /\b(reasoning|chain-of-thought|math|theorem|verification)\b/i },
  { id: 'RAG', re: /\b(rag|retrieval|embedding|vector|search)\b/i },
  { id: 'Medical AI', re: /\b(medical|clinical|health|patient|radiology|ecg)\b/i },
  { id: 'RL', re: /\b(reinforcement learning|rlhf|grpo|ppo|policy)\b/i },
];

const UI_I18N = {
  en: {
    uiSubtitle: 'Daily HF & arXiv Papers • Live arXiv Search • Reading List • BibTeX / RIS',
    btnExportBib: 'Export .bib',
    btnExportRis: 'Export .ris',
    btnExportMd: 'Export .md',
    lblTotal: 'Papers Loaded',
    lblHf: 'HF Daily Trending',
    lblCode: 'With GitHub Code',
    lblSaved: 'Saved / Reading List',
    btnLiveArxiv: '🔎 Search All arXiv',
    searchPh: 'Filter loaded papers or search all of arXiv...',
    notePh: 'Personal note for thesis / review...',
    allTopics: 'All Topics',
    copied: 'Copied citation to clipboard!',
  },
  fa: {
    uiSubtitle: 'مقالات روز HuggingFace و arXiv • جستجوی زنده arXiv • لیست مطالعه • خروجی BibTeX / RIS',
    btnExportBib: 'خروجی .bib',
    btnExportRis: 'خروجی .ris',
    btnExportMd: 'خروجی .md',
    lblTotal: 'کل مقالات بارگذاری‌شده',
    lblHf: 'ترندهای روز HF',
    lblCode: 'دارای کد گیت‌هاب',
    lblSaved: 'ذخیره‌شده / لیست مطالعه',
    btnLiveArxiv: '🔎 جستجو در کل arXiv',
    searchPh: 'جستجو در مقالات روز یا کل آرشیو arXiv...',
    notePh: 'یادداشت شخصی برای پایان‌نامه یا مرور مقاله...',
    allTopics: 'همه موضوعات',
    copied: 'استناد در کلیپ‌بورد کپی شد!',
  },
};

const el = (id) => document.getElementById(id);
let allPapers = [];
let activeTopic = 'ALL';
let currentLang = 'en';
let readingState = {};

try {
  readingState = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
} catch {
  readingState = {};
}

function saveReadingState() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(readingState)); } catch {}
}

function node(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}

function detectTopics(paper) {
  const txt = `${paper.title || ''} ${paper.summary || ''}`;
  const tags = TOPIC_RULES.filter((r) => r.re.test(txt)).map((r) => r.id);
  return tags.length ? tags : ['AI/ML'];
}

function formatApa(p) {
  const authors = (p.authors || []).slice(0, 3).join(', ') + ((p.authors || []).length > 3 ? ', et al.' : '');
  const yr = (p.published || '2026').slice(0, 4);
  return `${authors} (${yr}). ${p.title}. arXiv preprint ${p.id}. ${p.abs_url}`;
}

function formatIeee(p) {
  const authors = (p.authors || []).slice(0, 3).join(', ') + ((p.authors || []).length > 3 ? ', et al.' : '');
  const yr = (p.published || '2026').slice(0, 4);
  return `${authors}, "${p.title}," arXiv:${p.id}, ${yr}.`;
}

function formatBibtex(p) {
  if (p.bibtex) return p.bibtex;
  const yr = (p.published || '2026').slice(0, 4);
  const first = ((p.authors && p.authors[0]) || 'author').split(/\s+/).pop().toLowerCase().replace(/[^a-z]/g, '');
  const key = `${first}${yr}_${String(p.id).replace(/[^a-z0-9]/gi, '_')}`;
  return `@article{${key},\n  title={${p.title}},\n  author={${(p.authors || []).join(' and ')}},\n  journal={arXiv preprint arXiv:${p.id}},\n  year={${yr}},\n  url={${p.abs_url}}\n}`;
}

function formatRis(p) {
  const yr = (p.published || '2026').slice(0, 4);
  const lines = ['TY  - JOUR', `TI  - ${p.title}`];
  (p.authors || []).forEach((a) => lines.push(`AU  - ${a}`));
  lines.push(`PY  - ${yr}`, `UR  - ${p.abs_url}`, 'ER  - ');
  return lines.join('\n');
}

function getFilteredPapers() {
  const q = (el('searchInput').value || '').trim().toLowerCase();
  const src = el('sourceSelect').value;
  const sort = el('sortSelect').value;

  const list = allPapers.filter((p) => {
    const saved = !!readingState[p.id]?.saved;
    if (src === 'hf' && !String(p.source).toLowerCase().includes('hugging')) return false;
    if (src === 'arxiv' && String(p.source).toLowerCase().includes('hugging')) return false;
    if (src === 'code' && !p.code_url) return false;
    if (src === 'saved' && !saved) return false;
    if (activeTopic !== 'ALL' && !p._topics.includes(activeTopic)) return false;
    if (q) {
      const hay = `${p.title} ${(p.authors || []).join(' ')} ${p.summary} ${p.id}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  return list.sort((a, b) => {
    if (sort === 'date') return String(b.published || '').localeCompare(String(a.published || ''));
    return (b.upvotes || 0) - (a.upvotes || 0);
  });
}

function renderTopicPills() {
  const wrap = el('topicPills');
  wrap.replaceChildren();
  const counts = {};
  allPapers.forEach((p) => p._topics.forEach((t) => { counts[t] = (counts[t] || 0) + 1; }));
  const dict = UI_I18N[currentLang];

  const allBtn = node('button', `topic-pill${activeTopic === 'ALL' ? ' active' : ''}`, `${dict.allTopics} (${allPapers.length})`);
  allBtn.type = 'button';
  allBtn.addEventListener('click', () => { activeTopic = 'ALL'; renderAll(); });
  wrap.appendChild(allBtn);

  Object.entries(counts).sort((a, b) => b[1] - a[1]).forEach(([topic, cnt]) => {
    const btn = node('button', `topic-pill${activeTopic === topic ? ' active' : ''}`, `${topic} (${cnt})`);
    btn.type = 'button';
    btn.addEventListener('click', () => { activeTopic = topic; renderAll(); });
    wrap.appendChild(btn);
  });
}

function renderPapers() {
  const grid = el('papersGrid');
  grid.replaceChildren();
  const list = getFilteredPapers();
  const dict = UI_I18N[currentLang];

  el('kpiTotal').textContent = String(allPapers.length);
  el('kpiHf').textContent = String(allPapers.filter((p) => String(p.source).toLowerCase().includes('hugging')).length);
  el('kpiCode').textContent = String(allPapers.filter((p) => !!p.code_url).length);
  el('kpiSaved').textContent = String(Object.values(readingState).filter((r) => r.saved).length);
  el('statusLine').textContent = currentLang === 'fa'
    ? `نمایش ${list.length} مقاله از مجموع ${allPapers.length} مقاله`
    : `Showing ${list.length} of ${allPapers.length} papers`;

  list.forEach((p) => {
    const st = readingState[p.id] || { saved: false, status: 'unread', note: '' };
    const card = node('article', 'paper-card');

    const top = node('div', 'paper-top');
    top.append(node('span', '', `${p.source} • ${p.published || ''}`), node('span', '', p.upvotes ? `▲ ${p.upvotes}` : p.id));
    card.appendChild(top);

    const badges = node('div', 'paper-badges');
    p._topics.forEach((t) => badges.appendChild(node('span', 'tag', t)));
    if (p.code_url) badges.appendChild(node('span', 'tag code', 'GitHub Code'));
    card.appendChild(badges);

    card.appendChild(node('h3', 'paper-title', p.title));
    card.appendChild(node('p', 'paper-authors', (p.authors || []).slice(0, 5).join(', ')));
    card.appendChild(node('p', 'paper-summary', (p.summary || '').slice(0, 260) + ((p.summary || '').length > 260 ? '...' : '')));

    const noteRow = node('div', 'note-row');
    const sel = document.createElement('select');
    [['unread', 'Unread'], ['reading', 'Reading'], ['done', 'Done']].forEach(([val, lbl]) => {
      const o = node('option', '', lbl);
      o.value = val;
      sel.appendChild(o);
    });
    sel.value = st.status || 'unread';
    sel.addEventListener('change', () => {
      readingState[p.id] = { ...st, status: sel.value };
      saveReadingState();
    });

    const noteInp = document.createElement('input');
    noteInp.type = 'text';
    noteInp.value = st.note || '';
    noteInp.placeholder = dict.notePh;
    noteInp.addEventListener('input', () => {
      readingState[p.id] = { ...(readingState[p.id] || st), note: noteInp.value };
      saveReadingState();
    });
    noteRow.append(sel, noteInp);
    card.appendChild(noteRow);

    const actions = node('div', 'paper-actions');
    const starBtn = node('button', `btn sm star${st.saved ? ' active' : ''}`, st.saved ? '★ Saved' : '☆ Save');
    starBtn.type = 'button';
    starBtn.addEventListener('click', () => {
      const cur = readingState[p.id] || { saved: false, status: 'unread', note: '' };
      readingState[p.id] = { ...cur, saved: !cur.saved };
      saveReadingState();
      renderPapers();
    });
    actions.appendChild(starBtn);

    [['arXiv', p.abs_url], ['PDF', p.pdf_url], ['HF', p.hf_url], ['Code', p.code_url]].forEach(([lbl, url]) => {
      if (!url) return;
      const a = node('a', 'btn sm', lbl);
      a.href = url;
      a.target = '_blank';
      a.rel = 'noreferrer';
      actions.appendChild(a);
    });

    [['BibTeX', () => formatBibtex(p)], ['APA', () => formatApa(p)], ['IEEE', () => formatIeee(p)]].forEach(([lbl, gen]) => {
      const b = node('button', 'btn sm', lbl);
      b.type = 'button';
      b.addEventListener('click', () => {
        navigator.clipboard?.writeText(gen());
        el('statusLine').textContent = dict.copied;
      });
      actions.appendChild(b);
    });

    card.appendChild(actions);
    grid.appendChild(card);
  });
}

function renderAll() {
  renderTopicPills();
  renderPapers();
}

async function searchLiveArxiv() {
  const q = (el('searchInput').value || '').trim();
  if (!q) {
    el('statusLine').textContent = currentLang === 'fa' ? 'ابتدا یک کلیدواژه در کادر جستجو بنویسید.' : 'Type a keyword in the search box first.';
    return;
  }
  el('statusLine').textContent = currentLang === 'fa' ? `در حال جستجو در arXiv برای «${q}»...` : `Querying arXiv for "${q}"...`;
  try {
    const res = await fetch(`https://export.arxiv.org/api/query?search_query=all:${encodeURIComponent(q)}&start=0&max_results=12`);
    if (!res.ok) throw new Error(`arXiv HTTP ${res.status}`);
    const xml = new DOMParser().parseFromString(await res.text(), 'application/xml');
    const entries = Array.from(xml.querySelectorAll('entry'));
    const existingIds = new Set(allPapers.map((p) => p.id));
    let added = 0;
    entries.forEach((entry) => {
      const rawId = entry.querySelector('id')?.textContent || '';
      const id = rawId.split('/abs/').pop().replace(/v\d+$/, '');
      if (!id || existingIds.has(id)) return;
      const paper = {
        id,
        source: 'arXiv Live Search',
        title: (entry.querySelector('title')?.textContent || '').replace(/\s+/g, ' ').trim(),
        authors: Array.from(entry.querySelectorAll('author > name')).map((a) => a.textContent.trim()),
        published: (entry.querySelector('published')?.textContent || '').slice(0, 10),
        upvotes: 0,
        summary: (entry.querySelector('summary')?.textContent || '').replace(/\s+/g, ' ').trim(),
        abs_url: `https://arxiv.org/abs/${id}`,
        pdf_url: `https://arxiv.org/pdf/${id}.pdf`,
        hf_url: null,
        code_url: null,
      };
      paper._topics = detectTopics(paper);
      allPapers.unshift(paper);
      existingIds.add(id);
      added++;
    });
    renderAll();
    el('statusLine').textContent = currentLang === 'fa' ? `${added} مقاله جدید از arXiv اضافه شد.` : `Added ${added} live papers from arXiv.`;
  } catch (err) {
    el('statusLine').textContent = err.message;
  }
}

function downloadFile(name, content, mime) {
  const blob = new Blob([content], { type: mime });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function applyLang() {
  const dir = currentLang === 'fa' ? 'rtl' : 'ltr';
  document.documentElement.lang = currentLang;
  document.documentElement.dir = dir;
  document.body.dir = dir;
  const dict = UI_I18N[currentLang];
  Object.keys(dict).forEach((id) => {
    const target = el(id);
    if (target) target.textContent = dict[id];
  });
  el('searchInput').placeholder = dict.searchPh;
  renderAll();
}

el('searchInput').addEventListener('input', renderPapers);
el('sourceSelect').addEventListener('change', renderPapers);
el('sortSelect').addEventListener('change', renderPapers);
el('btnLiveArxiv').addEventListener('click', searchLiveArxiv);
el('langSelect').addEventListener('change', (e) => { currentLang = e.target.value; applyLang(); });

el('btnExportBib').addEventListener('click', () => {
  const list = getFilteredPapers();
  downloadFile('ai-research-radar.bib', list.map(formatBibtex).join('\n\n'), 'text/plain;charset=utf-8');
});

el('btnExportRis').addEventListener('click', () => {
  const list = getFilteredPapers();
  downloadFile('ai-research-radar.ris', list.map(formatRis).join('\n\n'), 'application/x-research-info-systems;charset=utf-8');
});

el('btnExportMd').addEventListener('click', () => {
  const list = getFilteredPapers();
  const md = ['# AI Research Radar — Literature Digest', '', ...list.map((p) => `- **${p.title}** (${p.published}) — ${(p.authors || []).slice(0, 3).join(', ')} | [arXiv](${p.abs_url})`)];
  downloadFile('ai-research-radar.md', md.join('\n'), 'text/markdown;charset=utf-8');
});

fetch('./data/latest.json')
  .then((r) => r.json())
  .then((data) => {
    allPapers = (data.papers || []).map((p) => ({ ...p, _topics: detectTopics(p) }));
    applyLang();
  })
  .catch((err) => {
    el('statusLine').textContent = err.message;
  });
