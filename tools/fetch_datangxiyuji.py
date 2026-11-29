#!/usr/bin/env python3
"""从维基文库抓《大唐西域記》（简体转换页 https://zh.wikisource.org/zh-hans/大唐西域記 及 /卷1…/卷6、/增補），存原文快照与修订号，并生成各作业的骨架。
用法：python3 tools/fetch_datangxiyuji.py
  → sources/datangxiyuji/wikisource/datangxiyuji.json（每页原文块、修订号、SHA-256）
  → sources/datangxiyuji/skeleton/<页>__<k>.txt（骨架：每个原文段“原：…… || ”，题解、白话、注释待填）、parts.json（作业表）
成品写到 src/datangxiyuji/<页>/0k.txt。"""
import hashlib, json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
BASE = '大唐西域記'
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


def parse(body, skip=(), fallback=None):
    rev = re.search(r'"wgRevisionId":(\d+)', body).group(1)
    main_ = BeautifulSoup(body, 'html.parser').select_one('#mw-content-text .mw-parser-output')
    secs, h2, h3 = [], '', ''
    for el in main_.find_all(['p', 'h2', 'h3', 'h4']):
        if el.name in ('h2', 'h3', 'h4'):
            t = el.get_text(' ', strip=True).replace('[ 编辑 ]', '').strip()
            if el.name == 'h2':
                h2, h3, title = t, '', t
            elif el.name == 'h3':
                h3, title = t, f'{h2}·{t}'
            else:
                title = f'{h2}·{h3}·{t}'
            secs.append({'title': title, 'lines': []})
        elif secs:
            secs[-1]['lines'] += [x.strip() for x in clean(el).split('\n') if x.strip()]
    if not secs and fallback:
        secs.append({'title': fallback, 'lines': []})
        for el in main_.find_all('p'):
            secs[-1]['lines'] += [x.strip() for x in clean(el).split('\n') if x.strip()]
    for s_ in secs:      # 维基文库页尾的版权标识（公有领域说明）不是原文
        s_['lines'] = [l for l in s_['lines'] if '在全世界都属于公有领域' not in l and not l.startswith('Public domain')]
    secs = [s for s in secs if s['lines'] and s['title'] not in skip]
    return rev, secs


def main():
    pages = []
    for i, nm in enumerate(['序一', '序二']):
        url, body = get(f'{BASE}/{nm}')
        rev, secs = parse(body, fallback=nm)
        pages.append({'slug': f'xu{i + 1}', 'title': nm, 'url': url, 'revision': rev, 'sections': secs})
    names = ['三十四国', '三国', '八国', '十五国', '六国', '四国', '五国', '一国', '一国', '十七国', '二十三国', '二十二国']
    for i in range(1, 13):
        url, body = get(f'{BASE}/{i:02d}')
        rev, secs = parse(body)
        pages.append({'slug': f'juan{i:02d}', 'title': f'卷{cn(i)}（{names[i - 1]}）', 'url': url, 'revision': rev, 'sections': secs})
        time.sleep(0.5)
    text = '\n'.join(l for p in pages for s in p['sections'] for l in s['lines'])
    out = {'title': BASE, 'downloaded': datetime.now(timezone.utc).isoformat(timespec='seconds'),
           'text_sha256': hashlib.sha256(text.encode()).hexdigest(), 'pages': pages}
    d = ROOT / 'sources/datangxiyuji/wikisource'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'datangxiyuji.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf8')
    sk = ROOT / 'sources/datangxiyuji/skeleton'
    sk.mkdir(parents=True, exist_ok=True)
    parts = {}
    for p in pages:
        units = []          # (节号, 起段, 止段, 字数)；超长的节按段切开
        for si, sec in enumerate(p['sections']):
            lines, n0, acc, st = sec['lines'], 0, 0, 0
            if sum(len(l) for l in lines) <= LIMIT:
                units.append((si, 0, len(lines), sum(len(l) for l in lines)))
                continue
            for k, l in enumerate(lines):
                if acc and acc + len(l) > LIMIT:
                    units.append((si, st, k, acc)); st, acc = k, 0
                acc += len(l)
            units.append((si, st, len(lines), acc))
        groups, cur, size = [], [], 0
        for u in units:
            if cur and size + u[3] > LIMIT:
                groups.append(cur); cur, size = [], 0
            cur.append(u); size += u[3]
        if cur:
            groups.append(cur)
        for k, g in enumerate(groups, 1):
            lines = []
            for si, a_, b_, _n in g:
                s = p['sections'][si]
                lines += [f'# {s["title"]}', '题解：（待写）' if a_ == 0 else '题解：（承上，不用写）'] + [f'原：{l} || ' for l in s['lines'][a_:b_]] + ['']
            pid = f'{p["slug"]}__{k}'
            (sk / f'{pid}.txt').write_text('\n'.join(lines), encoding='utf8')
            parts[pid] = {'page': p['slug'], 'file': f'{k:02d}.txt', 'items': [[si, a_, b_] for si, a_, b_, _n in g],
                          'chars': sum(n for *_x, n in g)}
    (sk / 'parts.json').write_text(json.dumps(parts, ensure_ascii=False, indent=1), encoding='utf8')
    print(len(pages), len(parts), sum(v['chars'] for v in parts.values()))


main()
