#!/usr/bin/env python3
"""从维基文库抓《焚書》（简体转换页 https://zh.wikisource.org/zh-hans/焚書 及 /卷1…/卷6、/增補），存原文快照与修订号，并生成各作业的骨架。
用法：python3 tools/fetch_fenshu.py
  → sources/fenshu/wikisource/fenshu.json（每页原文块、修订号、SHA-256）
  → sources/fenshu/skeleton/<页>__<k>.txt（骨架：每个原文段“原：…… || ”，题解、白话、注释待填）、parts.json（作业表）
成品写到 src/fenshu/<页>/0k.txt。"""
import hashlib, json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
BASE = '焚書'
CN = '一二三四五六七八九十'
LIMIT = 12700


def cn(n):
    return CN[n - 1] if n <= 10 else ('十' + CN[n - 11] if n < 20 else '二十')


def get(title):
    url = 'https://zh.wikisource.org/zh-hans/' + quote(title, safe='/')
    for k in range(4):
        try:
            body = urlopen(Request(url, headers={'User-Agent': 'ClassicalChineseLibrary/1.0 (public-domain text research)'}), timeout=45).read().decode('utf-8')
            break
        except Exception:
            if k == 3:
                raise
            time.sleep(2 ** k)
    return url, body


def clean(el):
    for dfn in el.find_all('dfn'):          # 维基文库标注“私有区字符无法识别”的占位
        dfn.replace_with('□')
    t = el.get_text()
    t = re.sub(r'<[^<>]*[-][^<>]*>', '□', t)
    t = re.sub(r'[-]|[\U000f0000-\U0010ffff]', '□', t)
    return t


def parse(body, skip=()):
    rev = re.search(r'"wgRevisionId":(\d+)', body).group(1)
    main_ = BeautifulSoup(body, 'html.parser').select_one('#mw-content-text .mw-parser-output')
    secs = []
    for el in main_.find_all(['p', 'h2', 'h3']):
        if el.name in ('h2', 'h3'):
            t = el.get_text(' ', strip=True).replace('[ 编辑 ]', '').strip()
            secs.append({'title': t, 'lines': []})
        elif secs:
            secs[-1]['lines'] += [x.strip() for x in clean(el).split('\n') if x.strip()]
    secs = [s for s in secs if s['lines'] and s['title'] not in skip]
    return rev, secs


def main():
    pages = []
    url, body = get(BASE)
    rev, secs = parse(body, skip=('目录',))
    pages.append({'slug': 'xu', 'title': '序', 'url': url, 'revision': rev, 'sections': secs})
    for i in range(1, 7):
        t = f'{BASE}/卷{i}'
        url, body = get(t)
        rev, secs = parse(body)
        pages.append({'slug': f'juan{i:02d}', 'title': f'卷{cn(i)} ' + ['书答', '书答', '杂述', '杂述', '读史', '诗汇'][i - 1], 'url': url, 'revision': rev, 'sections': secs})
        time.sleep(0.5)
    url, body = get(f'{BASE}/增補')
    rev, secs = parse(body)
    pages.append({'slug': 'zengbu', 'title': '增补', 'url': url, 'revision': rev, 'sections': secs})
    text = '\n'.join(l for p in pages for s in p['sections'] for l in s['lines'])
    out = {'title': BASE, 'downloaded': datetime.now(timezone.utc).isoformat(timespec='seconds'),
           'text_sha256': hashlib.sha256(text.encode()).hexdigest(), 'pages': pages}
    d = ROOT / 'sources/fenshu/wikisource'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'fenshu.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf8')
    sk = ROOT / 'sources/fenshu/skeleton'
    sk.mkdir(parents=True, exist_ok=True)
    parts = {}
    for p in pages:
        groups, cur, size = [], [], 0
        for si, s in enumerate(p['sections']):
            n = sum(len(l) for l in s['lines'])
            if cur and size + n > LIMIT:
                groups.append(cur); cur, size = [], 0
            cur.append(si); size += n
        if cur:
            groups.append(cur)
        for k, g in enumerate(groups, 1):
            lines = []
            for si in g:
                s = p['sections'][si]
                lines += [f'# {s["title"]}', '题解：（待写）'] + [f'原：{l} || ' for l in s['lines']] + ['']
            pid = f'{p["slug"]}__{k}'
            (sk / f'{pid}.txt').write_text('\n'.join(lines), encoding='utf8')
            parts[pid] = {'page': p['slug'], 'file': f'{k:02d}.txt', 'sections': g,
                          'chars': sum(len(l) for si in g for l in p['sections'][si]['lines'])}
    (sk / 'parts.json').write_text(json.dumps(parts, ensure_ascii=False, indent=1), encoding='utf8')
    print(len(pages), len(parts), sum(v['chars'] for v in parts.values()))


main()
