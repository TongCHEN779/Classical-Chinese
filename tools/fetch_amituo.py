#!/usr/bin/env python3
"""佛说阿弥陀经（姚秦鸠摩罗什译），取自维基文库，写入 sources/amituojing/chapters.json。

  python3 tools/fetch_amituo.py
只收经文（“如是我闻”到“欢喜信受，作礼而去”）；页内的经题、“无量寿佛说往生净土咒”及其后的传记说明不是译经本文，不收。
分节按义理，节名自拟（SECTIONS，数字为段落序号区间，含头不含尾）。
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fetch_wenxuan import fetch
from fetch_wuliangshou import line_text

WIKI = "佛說阿彌陀經"
SECTIONS = [("序分：法会圣众", 0, 2), ("极乐世界与阿弥陀佛", 2, 4), ("极乐国土的庄严", 4, 7),
            ("阿弥陀佛名义与往生者", 7, 9), ("执持名号，一心不乱", 9, 10), ("六方诸佛同赞", 10, 16),
            ("一切诸佛所护念", 16, 19), ("流通分", 19, 20)]


def main():
    page = fetch(WIKI, retries=8)
    root = BeautifulSoup(page["text"], "html.parser").select_one(".mw-parser-output")
    paras = []
    for el in root.find_all("p", recursive=False):
        t = re.sub(r"\s+", "", line_text(el))
        if t.startswith("佛说阿弥陀经") or t.startswith("无量寿佛说往生净土咒"):
            break
        if t:
            paras.append(t)
    assert len(paras) == SECTIONS[-1][2], len(paras)
    secs = [{"title": n, "level": 3, "path": [], "author": "", "paragraphs": paras[a:b]} for n, a, b in SECTIONS]
    out = [{"slug": "p01", "title": "佛说阿弥陀经", "head": "", "url": "https://zh.wikisource.org/zh-hans/" + quote(WIKI),
            "revision": str(page["revid"]), "heads": [], "sections": secs}]
    d = ROOT / "sources" / "amituojing"
    d.mkdir(parents=True, exist_ok=True)
    (d / "chapters.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(len(secs), "节", sum(map(len, paras)), "字")


if __name__ == "__main__":
    main()
