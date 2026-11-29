#!/usr/bin/env python3
"""从维基文库抓《尔雅》（简体转换页 https://zh.wikisource.org/zh-hans/爾雅），存原文快照与版本信息，并生成各页骨架。
用法：python3 tools/fetch_erya.py            → sources/erya/wikisource/erya.json（原文块、修订号、SHA-256）、sources/erya/skeleton/pNN.txt
骨架里每个原文条目一行“原：…… || ”，题解、白话、注释待填；填好的成品放 src/erya/pNN/01.txt。"""
import hashlib, json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
TITLE = '爾雅'
URL = 'https://zh.wikisource.org/zh-hans/' + quote(TITLE)


def main():
    req = Request(URL, headers={'User-Agent': 'ClassicalChineseLibrary/1.0 (public-domain text research)'})
    body = urlopen(req, timeout=45).read().decode('utf-8')
    rev = re.search(r'"wgRevisionId":(\d+)', body).group(1)
    soup = BeautifulSoup(body, 'html.parser')
    main_ = soup.select_one('#mw-content-text .mw-parser-output')
    pages = []                       # [{title, sections:[{title, lines}]}]
    for el in main_.find_all(['p', 'h2', 'h3']):
        if el.name == 'h2':
            t = el.get_text(' ', strip=True).replace('[ 编辑 ]', '').strip()
            pages.append({'title': t.replace(' ', ''), 'short': t.split()[0], 'sections': []})
        elif el.name == 'h3':
            t = el.get_text(' ', strip=True).replace('[ 编辑 ]', '').strip()
            pages[-1]['sections'].append({'title': t, 'lines': []})
        elif pages:
            lines = [x.strip() for x in el.get_text().split('\n') if x.strip()]
            if not lines:
                continue
            if not pages[-1]['sections']:
                pages[-1]['sections'].append({'title': pages[-1]['short'], 'lines': []})
            pages[-1]['sections'][-1]['lines'].extend(lines)
    text = '\n'.join(l for p in pages for s in p['sections'] for l in s['lines'])
    out = {'title': TITLE, 'url': URL, 'revision': rev, 'downloaded': datetime.now(timezone.utc).isoformat(timespec='seconds'),
           'text_sha256': hashlib.sha256(text.encode()).hexdigest(), 'pages': pages}
    d = ROOT / 'sources/erya/wikisource'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'erya.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf8')
    sk = ROOT / 'sources/erya/skeleton'
    sk.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(pages, 1):
        lines = []
        for s in p['sections']:
            lines += [f'# {s["title"]}', '题解：（待写）']
            lines += [f'原：{l} || ' for l in s['lines']]
            lines.append('')
        (sk / f'p{i:02d}.txt').write_text('\n'.join(lines), encoding='utf8')
    print(rev, len(pages), sum(len(s['lines']) for p in pages for s in p['sections']), len(text))


main()
