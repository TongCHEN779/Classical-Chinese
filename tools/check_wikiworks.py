#!/usr/bin/env python3
"""核验由维基文库快照整理的书的成品：python3 tools/check_wikiworks.py BOOK 作业号 [作业号 ...]   → 逐个输出 OK
作业号见 sources/BOOK/skeleton/parts.json（如 juan03__1），成品是 src/BOOK/<页>/<文件>。
核对：成品各节与快照对应节的标题、原文逐段一致；每段有白话且句数对应；注的词语在所属段原文里；每节有题解；注释密度。"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

book = sys.argv[1]
ref = {p['slug']: p for p in json.loads((ROOT / f'sources/{book}/wikisource/{book}.json').read_text(encoding='utf8'))['pages']}
parts = json.loads((ROOT / f'sources/{book}/skeleton/parts.json').read_text(encoding='utf8'))
PER = 150
bad_all = False
for pid in sys.argv[2:]:
    part = parts[pid]
    items = part.get('items') or [[i, 0, None] for i in part['sections']]
    want_secs = []
    for i, a_, b_ in items:
        sec = ref[part['page']]['sections'][i]
        want_secs.append({'title': sec['title'], 'lines': sec['lines'][a_:b_], 'first': a_ == 0})
    f = ROOT / 'src' / book / part['page'] / part['file']
    errs = []
    if not f.exists():
        print(pid, '缺文件', f)
        bad_all = True
        continue
    secs = build.parse_poems([f])
    if [s['title'] for s in secs] != [s['title'] for s in want_secs]:
        errs.append('节标题与快照不一致：' + str([s['title'] for s in secs])[:120])
    nnotes = 0
    for s, w in zip(secs, want_secs):
        if w.get('first', True) and [x for x in s['intro'] if '待写' in x]:
            errs.append(f'节“{s["title"]}”题解还是占位符“（待写）”')
        if w.get('first', True) and not [x for x in s['intro'] if x.strip()]:
            errs.append(f'节“{s["title"]}”缺题解')
        got = []
        for c in s['chunks']:
            if 'o' not in c:
                errs.append(f'节“{s["title"]}”出现非原文块')
                continue
            o = c['o']
            got.append(o)
            t = c.get('t')
            sents = build.split_sents(o)
            if not t:
                errs.append(f'缺白话：{o[:14]}')
                continue
            parts_t = t.split('¦')
            if len(parts_t) != len(sents) or not all(x.strip() for x in parts_t):
                errs.append(f'句数不符（原文 {len(sents)} 句，白话 {len(parts_t)} 句）：{o[:14]}')
            elif [x for x, _t in build.split_pairs(o, t)] != sents and not any(re.fullmatch(r'[□〈〉〔〕《》\s。！？；，、：“”‘’「」『』（）()]*', x) for x in sents):
                errs.append(f'会退回整段悬浮：{o[:14]}')      # 只含“□”的残句会被并回上一句，这种情况放过
            for n in c['notes']:
                nnotes += 1
                wd = n.split('：', 1)[0].strip() if '：' in n else ''
                if not wd or wd not in o:
                    errs.append(f'注的词语不在本段原文：{n[:16]}')
        if got != w['lines']:
            errs.append(f'节“{s["title"]}”原文与快照不一致（成品 {len(got)} 段，快照 {len(w["lines"])} 段）')
            for a, b in zip(got, w['lines']):
                if a != b:
                    errs.append(f'  首个不同：成品“{a[:30]}” 快照“{b[:30]}”')
                    break
    chars = part['chars']
    if nnotes * PER < chars:
        errs.append(f'注太少：{chars} 字仅 {nnotes} 条（约每 {PER} 字至少 1 条）')
    if errs:
        print(pid, '有问题')
        print('\n'.join('  - ' + e for e in errs[:25]))
        bad_all = True
    else:
        print(pid, 'OK', f'（{len(secs)} 节，{nnotes} 条注）')
sys.exit(1 if bad_all else 0)
