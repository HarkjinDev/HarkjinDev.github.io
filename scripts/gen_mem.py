#!/usr/bin/env python3
"""Generate the mnemonic list and quiz data from Notion domain pages."""
import json
import re
from datetime import datetime, timezone, timedelta
from html import escape
from itertools import chain
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString
from gen_topics import DOMAINS, is_topic_heading

BRACKETS = re.compile(r"<([^<>]+)>|＜([^＜＞]+)＞|〈([^〈〉]+)〉")
VALUE = re.compile(r"[가-힣A-Za-z0-9·,/ ~-]+")
BLOCKS = {"p", "div", "li", "ul", "ol", "td", "th", "tr", "br", "hr",
          "blockquote", "summary", "figcaption", "h1", "h2", "h3", "h4"}


def mnemonics_in(text):
    for match in BRACKETS.finditer(text):
        value = " ".join(match[match.lastindex].split())
        if not VALUE.fullmatch(value) or not re.search(r"[가-힣A-Za-z]", value):
            continue
        # Comparisons such as x < y > z, including a pair of ASCII variables.
        before, after = text[:match.start()].rstrip(), text[match.end():].lstrip()
        if (re.search(r"[a-zA-Z0-9Α-ω)]$", before) and
                re.match(r"[a-zA-Z0-9Α-ω(]", after)):
            continue
        yield f"<{value}>"


def text_parts(node):
    """Join inline formatting, keeping separate cells and list items apart."""
    if isinstance(node, Comment):
        return
    if isinstance(node, NavigableString):
        yield str(node)
        return
    if node.name in {"script", "style", "pre", "code", "math"} or node.has_attr("data-tex") or (
            {"katex", "math-inline", "math-block"} & set(node.get("class", []))):
        yield None
        return
    if is_topic_heading(node):
        yield node
        return
    if node.name in BLOCKS:
        yield None
    for child in node.children:
        yield from text_parts(child)
    if node.name in BLOCKS:
        yield None


def extract_mnemonics(html_path):
    soup = BeautifulSoup(Path(html_path).read_text(encoding="utf-8"), "html.parser")
    topic = None
    items = {}
    buffer = []
    for part in chain(text_parts(soup.body), [None]):
        if isinstance(part, str):
            buffer.append(part)
            continue
        if buffer and topic:
            for mnemonic in mnemonics_in("".join(buffer)):
                items[topic, mnemonic] = None
        buffer.clear()
        if part is not None:
            topic = part.get_text(strip=True)
    return list(items)


def generate_mem_html(subnote_dir: str = "subnote"):
    KST = timezone(timedelta(hours=9))
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")

    sections_html = ""
    total_count   = 0
    all_mnemonics = []

    for fname, label, desc in DOMAINS:
        html_path = f"{subnote_dir}/{fname}.html"
        items     = extract_mnemonics(html_path)

        if not items:
            print(f"[{label}] 두음 없음 또는 파일 없음")
            continue

        print(f"[{label}] 두음 {len(items)}개")
        total_count += len(items)
        topic_map = {}
        for topic, mnemonic in items:
            topic_map.setdefault(topic, []).append(mnemonic)
            all_mnemonics.append({"domain": label, "fname": fname, "topic": topic, "mnemonic": mnemonic})

        # 도메인별 요약 표 생성: 토픽명 | 두음 | 보기
        rows_html = ""
        for topic, mnemonics in topic_map.items():
            for mnemonic in mnemonics:
                safe_topic = escape(topic)
                safe_mnemonic = escape(mnemonic)
                rows_html += f"""
          <tr>
            <td class="col-topic">{safe_topic}</td>
            <td class="col-mnemonic">
              <span class="mnemonic">{safe_mnemonic}</span>
              <button class="view-btn"
                data-domain="{label}"
                data-fname="{fname}"
                data-topic="{safe_topic}"
                title="내용 보기">↓</button>
            </td>
          </tr>"""

        domain_table = f"""
<table class="domain-table">
  <thead>
    <tr>
      <th>토픽명</th>
      <th>두음</th>
    </tr>
  </thead>
  <tbody>{rows_html}
  </tbody>
</table>"""

        sections_html += f"""
<section class="domain">
  <h2 class="domain-title">
    <span class="domain-label">{label}</span>
    <span class="domain-desc">{desc}</span>
  </h2>
  {domain_table}
</section>
<hr>
"""

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>두음 모음 (mem)</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      max-width: 860px; margin: 0 auto; padding: 20px;
      color: #333; background: #fafafa;
    }}
    h1 {{ font-size: 1.6rem; margin-bottom: 4px; }}
    .meta {{ color: #999; font-size: 0.85rem; margin-bottom: 32px; }}
    .meta a {{ color: #999; text-decoration: none; }}
    .meta a:hover {{ text-decoration: underline; }}
    hr {{ border: none; border-top: 1px solid #e5e5e5; margin: 32px 0; }}
    .domain {{ margin-bottom: 8px; }}
    .domain-title {{
      font-size: 1.3rem; margin: 24px 0 12px;
      display: flex; align-items: center; gap: 10px;
    }}
    .domain-label {{
      background: #2d3748; color: #fff;
      padding: 3px 10px; border-radius: 4px; font-size: 0.95rem;
    }}
    .domain-desc {{ color: #666; font-size: 0.95rem; font-weight: normal; }}

    /* ── 도메인 요약 표 ── */
    .domain-table {{
      border-collapse: collapse; width: 100%;
      font-size: 0.9rem; background: #fff;
      margin-bottom: 8px;
    }}
    .domain-table th {{
      background: #2d3748; color: #fff;
      padding: 9px 14px; text-align: left;
      font-weight: 600; white-space: nowrap;
    }}
    .domain-table td {{
      padding: 8px 14px; border-bottom: 1px solid #eee;
      vertical-align: middle;
    }}
    .domain-table tr:last-child td {{ border-bottom: none; }}
    .domain-table tr:hover td {{ background: #f7f9fc; }}
    .col-topic {{ color: #444; width: 70%; }}
    .col-mnemonic {{ width: 30%; }}

    /* ── 두음 배지 ── */
    span.mnemonic {{
      display: inline-block;
      background-color: #93c7e7; color: #d44c47;
      font-weight: 700; font-size: 1rem;
      padding: 3px 12px; border-radius: 4px;
      letter-spacing: 0.05em; max-width: 100%; overflow-wrap: anywhere;
    }}

    /* ── 보기 버튼 ── */
    .view-btn {{
      background: #e8f4fd; border: 1px solid #93c7e7;
      color: #2563a8; border-radius: 5px;
      padding: 2px 8px; font-size: .75rem;
      cursor: pointer; margin-left: 8px;
      vertical-align: middle; transition: all .15s;
      white-space: nowrap;
    }}
    .view-btn:hover {{ background: #bde3f5; }}
    .view-btn.active {{ background: #93c7e7; color: #fff; border-color: #5aacd4; }}

    /* ── 하단 패널 오버레이 ── */
    .bp-overlay {{
      display: none; position: fixed; inset: 0;
      background: rgba(0,0,0,.3); z-index: 100;
    }}
    .bp-overlay.show {{ display: block; }}

    /* ── 하단 패널 ── */
    .bottom-panel {{
      position: fixed; bottom: 0; left: 0; right: 0;
      height: 0;
      background: #fff;
      border-radius: 14px 14px 0 0;
      border-top: 2px solid #e0e0e0;
      box-shadow: 0 -4px 24px rgba(0,0,0,.13);
      z-index: 101;
      transition: height .3s cubic-bezier(.4,0,.2,1);
      overflow: hidden;
      display: flex; flex-direction: column;
    }}
    .bottom-panel.open {{ height: 55vh; }}

    .bp-header {{
      display: flex; align-items: center; gap: 10px;
      padding: 12px 16px; border-bottom: 1px solid #eee;
      background: #f7f9fc; flex-shrink: 0;
    }}
    .bp-domain-tag {{
      background: #2d3748; color: #fff;
      font-size: .7rem; font-weight: 700;
      padding: 2px 8px; border-radius: 4px; flex-shrink: 0;
    }}
    .bp-title {{
      flex: 1; font-size: .88rem; font-weight: 600;
      color: #333; overflow: hidden;
      text-overflow: ellipsis; white-space: nowrap;
    }}
    .bp-close {{
      background: none; border: none; font-size: 1.1rem;
      color: #999; cursor: pointer; padding: 4px 8px;
      border-radius: 6px; flex-shrink: 0; line-height: 1;
    }}
    .bp-close:hover {{ background: #eee; color: #333; }}

    .bp-body {{ flex: 1; position: relative; overflow: hidden; }}
    .bp-loading {{
      display: none; position: absolute; inset: 0;
      align-items: center; justify-content: center; background: #fff; z-index: 1;
    }}
    .bp-loading.show {{ display: flex; }}
    .bp-spinner {{
      width: 24px; height: 24px; border: 3px solid #eee;
      border-top-color: #93c7e7; border-radius: 50%;
      animation: bpspin .7s linear infinite;
    }}
    @keyframes bpspin {{ to {{ transform: rotate(360deg); }} }}
    #bpFrame {{ width: 100%; height: 100%; border: none; }}

    /* ── 본문 패딩 보정 (패널 열릴 때 가림 방지) ── */
    body.panel-open {{ padding-bottom: 55vh; }}

    @media (max-width: 640px) {{
      body {{ padding: 12px; }}
      h1 {{ font-size: 1.3rem; }}
      .domain-title {{ font-size: 1.1rem; }}
      .domain-table {{ font-size: 0.82rem; }}
      .domain-table td, .domain-table th {{ padding: 6px 10px; }}
      span.mnemonic {{ font-size: 0.88rem; padding: 2px 8px; }}
      .bottom-panel.open {{ height: 65vh; }}
      body.panel-open {{ padding-bottom: 65vh; }}
    }}
  </style>
</head>
<body>
  <h1>📝 두음 모음</h1>
  <p class="meta">
    총 {total_count}개 항목 &nbsp;|&nbsp; 마지막 업데이트: {now}
    &nbsp;|&nbsp; <a href="index.html">← 목록으로</a>
  </p>
  {sections_html}
</div>

<!-- ── 하단 패널 ── -->
<div class="bp-overlay" id="bpOverlay"></div>
<div class="bottom-panel" id="bottomPanel">
  <div class="bp-header">
    <span class="bp-domain-tag" id="bpDomainTag">-</span>
    <span class="bp-title" id="bpTitle">-</span>
    <button class="bp-close" id="bpClose">✕</button>
  </div>
  <div class="bp-body">
    <div class="bp-loading" id="bpLoading"><div class="bp-spinner"></div></div>
    <iframe id="bpFrame" title="토픽 내용"></iframe>
  </div>
</div>

<script>
let topicsData  = null;
let activeBtn   = null;

/* topics.json 로드 */
async function loadTopics() {{
  try {{
    const res = await fetch('topics.json', {{ cache: 'no-cache' }});
    topicsData = await res.json();
  }} catch(e) {{ console.warn('topics.json 로드 실패', e); }}
}}

/* 토픽명 → 파일 경로 매핑 */
function findFile(fname, topicName) {{
  if (!topicsData || !topicsData[fname]) return null;
  const topics = topicsData[fname].topics;

  // 1. 완전 일치
  let t = topics.find(t => t.name === topicName);
  // 2. 포함 관계
  if (!t) t = topics.find(t => t.name.includes(topicName) || topicName.includes(t.name));
  // 3. 앞 10자 비교
  if (!t) t = topics.find(t => t.name.slice(0,10) === topicName.slice(0,10));

  return t ? `topics/${{fname}}/${{t.id}}.html` : null;
}}

/* 패널 열기 */
function openPanel(btn) {{
  const domain = btn.dataset.domain;
  const fname  = btn.dataset.fname;
  const topic  = btn.dataset.topic;
  const file   = findFile(fname, topic);

  // 이전 활성 버튼 해제
  if (activeBtn && activeBtn !== btn) activeBtn.classList.remove('active');
  btn.classList.toggle('active');

  // 같은 버튼 재클릭 → 패널 닫기
  if (activeBtn === btn && !document.getElementById('bottomPanel').classList.contains('open')) {{
    activeBtn = btn;
  }} else if (activeBtn === btn) {{
    closePanel(); return;
  }}
  activeBtn = btn;

  const panel   = document.getElementById('bottomPanel');
  const overlay = document.getElementById('bpOverlay');
  const frame   = document.getElementById('bpFrame');
  const loading = document.getElementById('bpLoading');

  document.getElementById('bpDomainTag').textContent = domain;
  document.getElementById('bpTitle').textContent     = topic;
  document.body.classList.add('panel-open');
  panel.classList.add('open');
  overlay.classList.add('show');

  if (!file) {{
    loading.classList.remove('show');
    frame.srcdoc = '<div style="padding:24px;color:#999;text-align:center;font-family:sans-serif">토픽 파일을 찾을 수 없습니다</div>';
    return;
  }}

  loading.classList.add('show');
  frame.onload = () => loading.classList.remove('show');
  frame.src = file + '?v=' + Date.now();
}}

/* 패널 닫기 */
function closePanel() {{
  document.getElementById('bottomPanel').classList.remove('open');
  document.getElementById('bpOverlay').classList.remove('show');
  document.body.classList.remove('panel-open');
  if (activeBtn) {{ activeBtn.classList.remove('active'); activeBtn = null; }}
}}

document.getElementById('bpClose').addEventListener('click', closePanel);
document.getElementById('bpOverlay').addEventListener('click', closePanel);

/* 보기 버튼 이벤트 */
document.querySelectorAll('.view-btn').forEach(btn => {{
  btn.addEventListener('click', e => {{ e.stopPropagation(); openPanel(btn); }});
}});

/* 초기화 */
loadTopics();
</script>
</body>
</html>"""

    output_path = f"{subnote_dir}/mem.html"
    Path(output_path).write_text(html, encoding="utf-8")
    print(f"[완료] {output_path} 생성 (총 {total_count}개 두음)")

    # mnemonics.json 생성 (quiz.html에서 사용)
    json_path = f"{subnote_dir}/mnemonics.json"
    Path(json_path).write_text(
        json.dumps(all_mnemonics, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    print(f"[완료] {json_path} 생성 ({len(all_mnemonics)}개 두음)")


if __name__ == "__main__":
    generate_mem_html()
