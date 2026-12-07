#!/usr/bin/env python3
"""列出某书（POETRY 里的书）生成网页时挂不上的注释：注释词语在所属段原文里找不到，记号只能排到段末。

  python3 tools/list_unplaced_notes.py BOOK [页 …]      逐条列出：页、注释原文、所属段原文（截取）；页可写成区间“j001..j025”（按页名字典序，含两端）
  python3 tools/list_unplaced_notes.py BOOK --count     只输出条数

按生成网页的同一套流程（parse_poems → overlay_notes → relocate_notes → anchor_notes）判断，网页输出写到临时目录，不动 books/。
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

args = sys.argv[1:]
book = args[0]
count_only = "--count" in args
pages = [a for a in args[1:] if not a.startswith("--")]


def wanted(page):
    if not pages:
        return True
    return any((page >= a.split("..")[0] and page <= a.split("..")[1]) if ".." in a else page == a for a in pages)

build.BOOKS_OUT = Path(tempfile.mkdtemp(prefix="unplaced_"))

cur = {"page": "", "titles": []}
_parse, _anchor = build.parse_poems, build.anchor_notes


def parse(paths):
    paths = list(paths)
    if paths:
        cur["page"] = Path(paths[0]).parent.name
    secs = _parse(paths)
    cur["titles"] = [s["title"] for s in secs]
    return secs


fails = []


def anchor(texts, notes, raw=None):
    a, n = _anchor(texts, notes, raw)
    for x, y in zip(a, n):
        in_title = any(t in title for t in build._note_terms(y) for title in cur["titles"][1:])      # 网页上记号标在节标题后，不算挂不上
        if x is None and wanted(cur["page"]) and not in_title:
            fails.append((cur["page"], y, (raw or texts)[0]))
    return a, n


build.parse_poems, build.anchor_notes = parse, anchor
build.build_poetry(book, build.POETRY[book])
if count_only:
    print(len(fails))
else:
    for page, note, para in fails:
        print(f"【页 {page}】注：{note}\n    段：{para[:300]}{'……' if len(para) > 300 else ''}\n")
    print(f"共 {len(fails)} 条", file=sys.stderr)
