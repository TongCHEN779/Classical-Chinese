#!/usr/bin/env python3
"""核验《尔雅》成品页 src/erya/pNN/01.txt：python3 tools/check_erya.py p01 [p02 ...]  → 逐页输出 OK
对照 sources/erya/wikisource/erya.json：原文逐条不得改动；每条原文有逐句白话且句数对应；注的词语必须在所属原文条里；每节有题解；注释密度。"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

ref = json.loads((ROOT / 'sources/erya/wikisource/erya.json').read_text(encoding='utf8'))['pages']
bad_all = False
for pg in sys.argv[1:]:
    i = int(pg[1:]) - 1
    want = [(s['title'], l) for s in ref[i]['sections'] for l in s['lines']]
    f = ROOT / 'src/erya' / pg / '01.txt'
    errs = []
    if not f.exists():
        print(pg, '缺文件'); bad_all = True; continue
    secs = build.parse_poems([f])
    got, nnotes = [], 0
    if [s['title'] for s in secs] != [s['title'] for s in ref[i]['sections']]:
        errs.append('节标题与原页不一致：' + str([s['title'] for s in secs])[:80])
    for s in secs:
        if not [x for x in s['intro'] if x.strip()]:
            errs.append(f'节“{s["title"]}”缺题解')
        for c in s['chunks']:
            if 'o' not in c:
                errs.append('出现非原文块'); continue
            o = c['o']; got.append((s['title'], o)); t = c.get('t')
            sents = build.split_sents(o)
            if not t:
                errs.append(f'缺白话：{o[:14]}'); continue
            parts = t.split('¦')
            if len(parts) != len(sents) or not all(x.strip() for x in parts):
                errs.append(f'句数不符（原文 {len(sents)} 句，白话 {len(parts)} 句）：{o[:14]}')
            elif [x for x, _t in build.split_pairs(o, t)] != sents:
                errs.append(f'会退回整段悬浮：{o[:14]}')
            for n in c['notes']:
                nnotes += 1
                w = n.split('：', 1)[0].strip() if '：' in n else ''
                if not w or w not in o:
                    errs.append(f'注的词语不在本条原文：{n[:16]}')
    if got != want:
        errs.append(f'原文与维基文库快照不一致（成品 {len(got)} 条，快照 {len(want)} 条）')
        for a, b in zip(got, want):
            if a != b:
                errs.append(f'首个不同：成品“{a[1][:30]}” 快照“{b[1][:30]}”'); break
    chars = sum(len(l) for _t, l in want)
    if nnotes * 150 < chars:
        errs.append(f'注太少：{chars} 字仅 {nnotes} 条（约每 150 字至少 1 条）')
    if errs:
        print(pg, '有问题'); print('\n'.join('  - ' + e for e in errs[:25])); bad_all = True
    else:
        print(pg, 'OK', f'（{len(got)} 条原文，{nnotes} 条注）')
sys.exit(1 if bad_all else 0)
