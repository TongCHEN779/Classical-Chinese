#!/usr/bin/env python3
"""六祖坛经（宗宝本，维基文库《六祖壇經》各子页）→ sources/liuzutanjing/chapters.json。

  python3 tools/fetch_liuzu.py [--dump]      --dump：只列出各页的段落序号与开头，用来定分节点

页面：法海《略序》、德异《序》、十品、附录、跋。每品按 SPLITS 里的“起始段序号 + 节名”分节（节名为编者所拟）；
每页开头与页名重复的标题行不收；<pre> 里的偈颂不过维基的简繁转换，逐行交给维基 zh-hans 转换器，每行一段。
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
from fetch_orig import clean
from fetch_new_works import to_hans

PAGES = [
    ("xu1", "六祖法宝坛经略序", "六祖大師法寶壇經略序"), ("xu2", "坛经序", "壇經序"),
    ("p01", "行由品第一", "六祖壇經/行由品"), ("p02", "般若品第二", "六祖壇經/般若品"),
    ("p03", "疑问品第三", "六祖壇經/疑問品"), ("p04", "定慧品第四", "六祖壇經/定慧品"),
    ("p05", "坐禅品第五", "六祖壇經/坐禪品"), ("p06", "忏悔品第六", "六祖壇經/懺悔品"),
    ("p07", "机缘品第七", "六祖壇經/機緣品"), ("p08", "顿渐品第八", "六祖壇經/頓漸品"),
    ("p09", "护法品第九", "六祖壇經/護法品"), ("p10", "付嘱品第十", "六祖壇經/付囑品"),
    ("p11", "附录", "六祖壇經/附錄"), ("p12", "跋", "六祖壇經/跋"),
]
VERSE = json.loads(Path(__file__).with_name("liuzu_verse.json").read_text("utf8")) if Path(__file__).with_name("liuzu_verse.json").exists() else {}
SPLITS = json.loads((Path(__file__).with_name("liuzu_splits.json")).read_text("utf8")) if Path(__file__).with_name("liuzu_splits.json").exists() else {}


def paragraphs(wiki):
    page = fetch(wiki, retries=8)
    root = BeautifulSoup(page["text"], "html.parser").select_one(".mw-parser-output")
    for x in root.select("table, .licenseContainer, style, meta, link, #headerContainer, .hatnote, ul#toc, .ws-header, sup.reference"):
        x.decompose()
    box = root.select_one("div.text") or root
    out = []          # (文本, 是否偈颂行)
    for el in box.find_all(["p", "pre", "dl"]):
        if el.name == "pre":
            lines = [re.sub(r"\s+", "", l) for l in el.get_text().split("\n")]
            out.extend((t, True) for t in to_hans([l for l in lines if l]))
        elif el.name == "dl":
            dds = [d.get_text().replace("\u3000", " ").split() for d in el.find_all("dd")]
            dds = [d for d in dds if d]
            ls = [t for t in (re.sub(r"\s+", "", d.get_text()) for d in el.find_all("dd")) if t]
            if dds and not any(c in "".join(ls) for c in "，。！？；"):      # 原页无标点的偈：每个字段（空格或换行隔开）一句，两句一对，加“，”“。”
                if all(len(d) > 1 for d in dds):          # 一行含几句：每行一段
                    ls = []
                    for d in dds:
                        d = d + [""] * (len(d) % 2)
                        ls.append("".join(a + "，" + b + "。" if b else a + "。" for a, b in zip(d[0::2], d[1::2])))
                else:                                      # 一行一句：整首作一段
                    flat = [t for d in dds for t in d]
                    flat += [""] * (len(flat) % 2)
                    ls = ["".join(a + "，" + b + "。" if b else a + "。" for a, b in zip(flat[0::2], flat[1::2]))]
            buf, merged = "", []
            for t in ls:          # 以“，”结尾的残行并入下一行，直到句末
                buf += t
                if buf[-1] not in "，、：":
                    merged.append(buf)
                    buf = ""
            if buf:
                merged.append(buf)
            out.extend((t, True) for t in merged)
        elif not el.find_parent("dl"):
            t = clean(el).replace("〈无相颂〉", "无相颂")      # 此处〈〉是题名标记，不是底本小注
            if t:
                out.append((t, False))
    return page, out


def main():
    dump = "--dump" in sys.argv
    out = []
    for slug, title, wiki in PAGES:
        page, paras = paragraphs(wiki)
        # 去掉页眉杂项与重复的标题行
        paras = [(p, v) for p, v in paras if not p.startswith("姊妹计划") and p != title]
        if slug == "xu2":
            paras = paras[1:]          # 首行“坛经序 古筠比丘德异撰。”是题名与作者，不收
        if dump:
            print("##", slug, title, len(paras))
            for i, (p, v) in enumerate(paras):
                print(f"{i:3d}{'诗' if v else '  '} {p[:24]}")
            continue
        cuts = SPLITS.get(slug) or [[0, title]]
        secs = []
        for k, (start, name) in enumerate(cuts):
            end = cuts[k + 1][0] if k + 1 < len(cuts) else len(paras)
            seg = paras[start:end]
            sec = {"title": name, "level": 3, "path": [], "author": "", "paragraphs": [p for p, _v in seg]}
            vs = [j for j in range(len(seg)) if any(a <= start + j <= b for a, b in VERSE.get(slug, []))]
            if vs:
                sec["verse_paras"] = vs
            secs.append(sec)
        assert sum(len(s["paragraphs"]) for s in secs) == len(paras)
        out.append({"slug": slug, "title": title, "head": "", "url": "https://zh.wikisource.org/zh-hans/" + quote(wiki),
                    "revision": str(page["revid"]), "heads": [], "sections": secs})
    if not dump:
        d = ROOT / "sources" / "liuzutanjing"
        d.mkdir(parents=True, exist_ok=True)
        (d / "chapters.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        for c in out:
            print(c["slug"], c["title"], len(c["sections"]), sum(len(p) for s in c["sections"] for p in s["paragraphs"]), "字")


if __name__ == "__main__":
    main()
