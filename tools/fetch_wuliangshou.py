#!/usr/bin/env python3
"""佛说无量寿经（曹魏康僧铠译），取自维基文库，写入 sources/wuliangshoujing/chapters.json。

  python3 tools/fetch_wuliangshou.py
两页：卷上、卷下（维基文库同页，按“佛说无量寿经卷上/下”标题分开）。
  - 四十八愿每条是 <dl><dt>“某某愿　设我得佛……”，其中“某某愿”是后人所加愿名，不属译文，去掉，只留“设我得佛……”；
  - 卷下末尾的“网路藏经阁”“大正新修大藏经”页尾说明不收；
  - 校勘小注（“一作…”“一无此字”）不要；
  - 分节按义理段落，节名为自拟的小标题（见 SECTIONS，数字为该卷段落序号区间，含头不含尾）。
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
from fetch_texts import clean

WIKI = "佛說無量壽經"

# (节名, 起, 止)：段落序号（该卷内，从 0 起）
SECTIONS = {
    "j1": [("序分：法会圣众", 0, 3), ("阿难请问，世尊说法缘起", 3, 7), ("法藏因缘：世自在王佛与法藏比丘", 7, 9),
           ("法藏赞佛偈", 9, 29), ("法藏请佛广说诸佛国土", 29, 38),
           ("四十八愿（一至六）", 38, 44), ("四十八愿（七至十二）", 44, 50), ("四十八愿（十三至十八）", 50, 56),
           ("四十八愿（十九至二十四）", 56, 62), ("四十八愿（二十五至三十）", 62, 68), ("四十八愿（三十一至三十六）", 68, 74),
           ("四十八愿（三十七至四十二）", 74, 80), ("四十八愿（四十三至四十八）", 80, 86),
           ("重颂誓愿", 86, 109), ("法藏成佛，大地震动", 109, 111), ("阿难问佛国所在与成佛已来的时间", 111, 120),
           ("无量寿佛的光明", 120, 121), ("无量寿佛的寿命与会众", 121, 125), ("七宝诸树与道场树", 125, 127),
           ("音乐、讲堂与浴池", 127, 129), ("往生者的身相与受用", 129, 134)],
    "j2": [("三辈往生", 0, 4), ("十方菩萨来供，佛笑授记", 4, 45), ("劝信偈", 45, 65),
           ("观音、势至二菩萨", 65, 68), ("往生者的相好与智慧", 68, 71), ("诸菩萨的功德", 71, 73),
           ("劝善：莫著世事", 73, 78), ("五恶（一至五）", 78, 83), ("五痛五烧，劝人精进", 83, 88),
           ("见彼国净土，疑惑与胎生", 88, 94), ("此界不退菩萨与他方往生", 94, 99), ("流通分", 99, 100)],
}


VAR = re.compile(r"一(?:作|无此字|无|有)[“‘][^”’]*[”’]|一无此字")


def line_text(x):
    for y in x.select("span.variant-tooltip, sup.reference, style, link"):
        y.decompose()
    return VAR.sub("", x.get_text("", strip=False)).strip()


def items(root):
    """依次产出 (类型, 文本)：h=标题（级别,文本）、p=散文段、v=偈颂一行、w=愿（已去愿名）。"""
    for el in root.find_all(["div", "p", "dl"], recursive=False):
        cls = el.get("class") or []
        if "mw-heading" in cls:
            h = el.find(re.compile("h[1-6]"))
            yield "h", h.get_text().strip()
        elif el.name == "p":
            t = re.sub(r"\s+", "", line_text(el))
            if t:
                yield "p", t
        elif el.name == "dl":
            for x in el.find_all(["dt", "dd"]):
                t = line_text(x)
                if x.name == "dt":                      # 愿：“某某愿　设我得佛……”
                    yield "w", re.sub(r"\s+", "", t.split("\u3000", 1)[1])
                else:                                   # 偈：半句以全角空格相隔
                    halves = [h.strip() for h in t.split("\u3000") if h.strip()]
                    if len(halves) < 2:
                        yield "p", re.sub(r"\s+", "", t)   # 页尾说明
                    else:
                        yield "v", halves


def main():
    page = fetch(WIKI, retries=8)
    root = BeautifulSoup(page["text"], "html.parser").select_one(".mw-parser-output")
    vols, cur = {}, None
    for kind, t in items(root):
        if kind == "h":
            cur = vols.setdefault("j1" if t.endswith("卷上") else "j2", []) if t in ("佛说无量寿经卷上", "佛说无量寿经卷下") else None
        elif cur is not None:
            cur.append((kind, t))
    for k in vols:                                      # 页尾说明（“网路藏经阁…”“大正新修大藏经…”）
        while vols[k] and vols[k][-1][0] == "p" and re.match(r"(网路藏经阁|大正新修大藏经)", vols[k][-1][1]):
            vols[k].pop()
    out = []
    for k, title in (("j1", "佛说无量寿经卷上"), ("j2", "佛说无量寿经卷下")):
        seq = vols[k]
        secs = []
        for name, lo, hi in SECTIONS[k]:
            paras, vp, vi = [], [], 0
            for kind, t in seq[lo:hi]:
                if kind == "v":                         # 偈：每行 前半，后半（偶数行以逗号收，奇数行以句号收；四节行则以句号收）
                    sep = "，".join(t)
                    t = sep + ("。" if len(t) == 4 or vi % 2 else "，")
                    vp.append(len(paras))
                    vi += 1
                paras.append(t)
            sec = {"title": name, "level": 3, "path": [title], "author": "", "paragraphs": paras}
            if vp:
                sec["verse_paras"] = vp
            secs.append(sec)
        assert sum(hi - lo for _, lo, hi in SECTIONS[k]) == len(seq), (k, len(seq))
        out.append({"slug": k, "title": title, "head": "", "url": "https://zh.wikisource.org/zh-hans/" + quote(WIKI),
                    "revision": str(page["revid"]), "heads": [], "sections": secs})
        print(k, len(secs), "节", sum(len(p) for s in secs for p in s["paragraphs"]), "字")
    d = ROOT / "sources" / "wuliangshoujing"
    d.mkdir(parents=True, exist_ok=True)
    (d / "chapters.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf8")


def dump():
    page = fetch(WIKI, retries=8)
    root = BeautifulSoup(page["text"], "html.parser").select_one(".mw-parser-output")
    cur, n = None, {}
    for kind, t in items(root):
        if kind == "h":
            cur = "j1" if t.endswith("卷上") else "j2" if t.endswith("卷下") else None
            n[cur] = 0
        elif cur:
            print(cur, n[cur], kind, len("".join(t)), ("".join(t))[:16])
            n[cur] += 1


if __name__ == "__main__":
    dump() if "--dump" in sys.argv else main()
