#!/usr/bin/env python3
"""把各书的标注文本（sources/<书>/srctxt/ 或由 sources/ 生成的 .cache/src/）生成静态网页。用法：python3 build.py [--fast]
--fast：跳过生成 .cache/src/（已生成过且 sources/ 没变时用，调 build.py 时省时间）。"""
import bisect
import collections
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
GEN = ROOT / ".cache" / "src"      # tools/regen_src.py 由 sources/ 生成的逐页文本（脚本生成的那部分书）；不进 git


def _src(slug):
    """一本书的逐页文本目录：手工整理的书直接读 sources/<书>/srctxt/，其余读生成的 .cache/src/<书>/。"""
    d = ROOT / "sources" / slug / "srctxt"
    return d if d.exists() else GEN / slug


if __name__ == "__main__" and "--fast" not in sys.argv:     # 先生成 .cache/src/：下面一些书的目录页在加载模块时就要读它
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "tools" / "regen_src.py")], check=True)
BOOKS_OUT = ROOT / "books"  # 生成的各书页面统一放在 books/<slug>/ 下

NUM = "零一二三四五六七八九十"



def _catalog_json(path):
    """读 sources/<书>/chapters.json；正文已与手工整理的逐页文本重复而去掉的书，只留 sections.json（节标题表），读它。"""
    path = Path(path)
    if path.exists():
        return json.loads(path.read_text(encoding="utf8"))
    return json.loads(path.with_name("sections.json").read_text(encoding="utf8"))

def cn(n):
    if n >= 100:
        h, r = divmod(n, 100)
        if r == 0:
            return NUM[h] + "百"
        if r < 10:
            return NUM[h] + "百零" + NUM[r]
        t, u = divmod(r, 10)
        return NUM[h] + "百" + NUM[t] + "十" + (NUM[u] if u else "")
    if n <= 10:
        return NUM[n]
    if n < 20:
        return "十" + NUM[n - 10]
    t, u = divmod(n, 10)
    return NUM[t] + "十" + (NUM[u] if u else "")


BOOKS = [
    {
        "slug": "rongzhai",
        "title": "容斋随笔",
        "author": "［宋］洪迈",
        "intro": "",
        "parts": [
            ("xu", "容斋随笔序", "洪迈《随笔》刻本序", 1, "序"),
            ("bi1", "容斋随笔", "第一笔", 16),
            ("bi2", "容斋续笔", "第二笔", 16),
            ("bi3", "容斋三笔", "第三笔", 16),
            ("bi4", "容斋四笔", "第四笔", 16),
            ("bi5", "容斋五笔", "第五笔", 10),
        ],
    }
]

import hashlib as _hl
_CSS_V = _hl.md5((Path(__file__).resolve().parent / "assets" / "style.css").read_bytes()).hexdigest()[:8]      # 样式改了就换链接，避免浏览器沿用旧缓存
CSS_LINK = '<link rel="stylesheet" href="{r}assets/style.css?v=' + _CSS_V + '">'
_READER_V = _hl.md5((Path(__file__).resolve().parent / "assets" / "reader.js").read_bytes()).hexdigest()[:8]      # 脚本改了也换链接


def esc(s):
    return html.escape(s, quote=True)


GLOSS = re.compile(r"(（[^（）]*）|\([^()]*\))")

SENT = re.compile(r"[^。！？；\u2063]*[。！？；\u2063]+(?:[”’」』）]*[。！？；]+)*[”’」』）]*|[^。！？；\u2063]+$")      # \u2063（不可见分隔符，不显示）可加在逗号后，让该处也断成一个悬浮句


_NOTE_SPAN = re.compile(r"【[^】]*】")
_MASK = {"。": "\ue000", "！": "\ue001", "？": "\ue002", "；": "\ue003"}


_SPLIT_CFG = {"mask_notes": False}


def split_sents(s):
    if "【" in s and _SPLIT_CFG["mask_notes"]:      # 【…】批语里的句末标点不分句（批语随它所批的句子一起走）
        masked = _NOTE_SPAN.sub(lambda m: "".join(_MASK.get(c, c) for c in m.group()), s)
        unmask = {v: k for k, v in _MASK.items()}
        return ["".join(unmask.get(c, c) for c in x) for x in split_sents(masked)] if masked != s else _split_sents(s)
    return _split_sents(s)


def _split_sents(s):
    parts = [x for x in SENT.findall(s) if x.strip()]
    # A trailing editorial bracket closes the preceding sentence.
    if len(parts) > 1 and parts[-1].strip() == "〉":
        closing = parts.pop()
        parts[-1] += closing
    return parts


NOTE_HEAD = re.compile(r'[^。！？；：:\n]{1,64}：')
NOTE_QUOTED_HEAD = re.compile(r'“[^”\n]{1,32}”(?:即|指|为|是|同|通|见|出自)')
NOTE_CONTINUATION = re.compile(
    r'(?:的意思是|的看法是|的观点|的立意|'
    r'来对比|借此议论|用几个例子说明|指出.*|最意外的是.*|典出.*|见《.*)$'
)


def split_notes(text):
    """拆开合写的独立词条；引文、括注和同一词条的后续解释保持完整。"""
    stack = []
    opening = {'“': '”', '‘': '’', '「': '」', '『': '』',
               '（': '）', '(': ')', '《': '》', '〈': '〉'}
    starts = [0]
    for i, char in enumerate(text):
        if not stack and i:
            # 允许句末引号后的新词条，但不在尚未结束的引用中拆分。
            before = text[:i].rstrip('”’」』）)》〉 ')
            if before and before[-1] in '。！？；':
                head = NOTE_HEAD.match(text, i)
                quoted = NOTE_QUOTED_HEAD.match(text, i)
                citation = (head and head[0][:-1].endswith(('曰', '云', '载', '爻辞', '象辞'))
                            and text[head.end():].startswith(('“', '‘', '「', '『')))
                if ((head and all(head[0].count(a) == head[0].count(b)
                                  for a, b in opening.items())
                     and not citation
                     and not NOTE_CONTINUATION.search(head[0][:-1])) or quoted):
                    starts.append(i)
        if char in opening:
            stack.append(opening[char])
        elif stack and char == stack[-1]:
            stack.pop()
    starts.append(len(text))
    return [text[a:b].strip() for a, b in zip(starts, starts[1:]) if text[a:b].strip()]


# ---- 注释位置：正文中以上标标出，注释按上标序号排列 ----
ANCHOR_STATS = collections.Counter()
NOTE_MARK = "\x02"                      # 渲染前临时插在正文里的注释位置记号，输出时换成 <sup class="n">
_PAREN = re.compile(r"（[^（）]*）|\([^()]*\)")
_QUOTES = str.maketrans("", "", "“”‘’「」『』")


def _note_terms(note):
    """从注释“词语：解释”里取出可在正文定位的词语候选（由长到短）。取不到词语返回空。"""
    m = re.match(r"([^：:\n]{1,40})[：:]", note)
    if not m:
        m = re.match(r"([^，。；：\n]{1,8})[，,]", note)      # “绠，汲水的井绳；㳅，流传。”一类
    head = m.group(1).strip() if m else ""
    cands = []
    # “某某”即……、校：“某某”他本作……：词语在引号里
    quoted = [q for q in re.findall(r"[“「‘『]([^”」’』]{1,10})[”」’』]", note[:80]) if q][:3]
    if not head or head in ("校", "按", "校勘", "案", "注") or note[:1] in "“「‘『":
        cands.extend(quoted)
    if not head:
        return cands
    for c in (head, _PAREN.sub("", head)):
        for d in (c, c.translate(_QUOTES)):
            d = d.strip()
            if d and d not in cands:
                cands.append(d)
    for piece in re.split(r"[、，,/／或]", _PAREN.sub("", head)):
        for d in (piece.strip(), piece.translate(_QUOTES).strip()):
            if d and d not in cands:
                cands.append(d)
    for q in quoted:
        if q not in cands:
            cands.append(q)
    return cands


_ZGC_NOTE = re.compile(r"底本[原夹]注\d+（主文第(\d+)字后）：〈(.*)〉")


def _locate_zgc(texts, note):
    """《战国策》“底本原注NNN（主文第N字后）”自带位置：N 与本站正文有几字的偏差，故在 N 附近找注中引用的字词来校准。"""
    m = _ZGC_NOTE.match(note)
    if not m:
        return None
    n = int(m.group(1))
    text = texts[0]
    best = None
    for tok in re.findall(r"[‘“]([^’”]{1,8})[’”]", m.group(2)):
        for k in range(max(0, n - 24), min(len(text), n + 8)):
            if text.startswith(tok, k):
                end = k + len(tok)
                if best is None or abs(end - n) < abs(best - n):
                    best = end
        if best is not None:
            break
    return 0, (best if best is not None else min(n, len(text)))


def _locate_note(texts, note, p0, pos0):
    """在 texts（正文各段）里找注释词语：先从上一条注释之后找，找不到再从头找。返回 (段号, 词语末尾位置) 或 None。"""
    zgc = _locate_zgc(texts, note)
    if zgc:
        return zgc
    for cand in _note_terms(note):
        for start_p, start_pos in ((p0, pos0), (0, 0)):
            for p in range(start_p, len(texts)):
                k = texts[p].find(cand, start_pos if p == start_p else 0)
                if k >= 0:
                    return p, k + len(cand)
    # 词语中间夹了行内校记/批语（【…】，红楼梦里已遮成 \x00）时，跳过这些插入再找；记号落在词语末字之后
    for cand in _note_terms(note):
        for start_p, start_pos in ((p0, pos0), (0, 0)):
            for p in range(start_p, len(texts)):
                end = _find_skipping(texts[p], cand, start_pos if p == start_p else 0)
                if end is not None:
                    return p, end
    return None


_INSERTED = re.compile(r"【[^】]*】|\x00+")


def _find_skipping(text, cand, start):
    """在去掉行内插入（【…】）后的文字里找 cand，返回其末字在原文中的下一位置；找不到返回 None。"""
    if "【" not in text and "\x00" not in text:
        return None
    keep, last = [], 0
    for m in _INSERTED.finditer(text):
        keep.extend(range(last, m.start()))
        last = m.end()
    keep.extend(range(last, len(text)))
    compact = "".join(text[i] for i in keep)
    k = compact.find(cand, bisect.bisect_left(keep, start))
    return None if k < 0 else keep[k + len(cand) - 1] + 1


def anchor_notes(texts, notes, raw=None):
    """返回 (锚点列表, 按正文位置排序后的注释)。锚点 = (段号, 词语末尾位置)；找不到词语的注释锚点为 None，排在最后。
    raw：未遮掉行内批语的原段（红楼梦）；词语只出现在行内批语里时，注释记号落在该批语之前。"""
    if not notes or not texts:
        return [], list(notes)
    found, cur = [], (0, 0)
    ANCHOR_STATS["notes"] += len(notes)
    for i, note in enumerate(notes):
        hit = _locate_note(texts, note, *cur)
        if not hit and raw:
            h2 = _locate_note(raw, note, 0, 0)
            if h2:
                st = raw[h2[0]].rfind("【", 0, h2[1])
                if st >= 0:
                    hit = (h2[0], st)
        if hit:
            cur = hit
        found.append((hit, i))
        ANCHOR_STATS["unplaced"] += hit is None
    order = sorted(found, key=lambda a: (a[0] is None, a[0] or (0, 0), a[1]))
    return [a[0] for a in order], [notes[a[1]] for a in order]


def mark_text(text, positions):
    """在 text 的各位置（可重复）插入注释记号。"""
    for q in sorted(positions, reverse=True):
        text = text[:q] + NOTE_MARK + text[q:]
    return text


def marked_pairs(o, t, positions):
    """split_pairs 的结果里，把注释记号插进各句相应位置；对不齐时返回 None。"""
    pairs = split_pairs(o, t)
    if not positions:
        return pairs
    if "".join(x for x, _ in pairs) != o:
        return None
    ends, pos = [], 0
    for x, _ in pairs:
        pos += len(x)
        ends.append(pos)
    ins = [[] for _ in pairs]
    for q in positions:
        k = next(k for k, e in enumerate(ends) if q <= e)
        ins[k].append(max(q - (ends[k] - len(pairs[k][0])), 0))
    return [(mark_text(x, ins[k]), y) for k, (x, y) in enumerate(pairs)]


_MARKS = re.compile(NOTE_MARK + "+")


def number_marks(html_str, start=1):
    """把输出里的记号换成上标序号（同一处多条注释合并成“1,2”）；返回 (html, 下一个序号)。"""
    n = [start]

    def sub(m):
        k = len(m.group(0))
        nums = list(range(n[0], n[0] + k))
        n[0] += k
        label = f"{nums[0]}" if k == 1 else f"{nums[0]}–{nums[-1]}" if k > 2 else f"{nums[0]},{nums[1]}"
        return f'<sup class="n" data-n="{label}"></sup>'
    return _MARKS.sub(sub, html_str), n[0]


def _frag_groups(raw):
    """把只剩标点、或以逗号等起首的碎句并回上一句（如夹注括号后单独的“。”）。"""
    groups = []
    for k, x in enumerate(raw):
        if groups and (not re.search(r"[\u4e00-\u9fff]", x) or x.lstrip()[:1] in "，；：、）〉"):
            groups[-1].append(k)
        else:
            groups.append([k])
    return groups


def split_pairs(o, t):
    """按句号/叹号/问号/分号把一段原文拆成句，并与译文逐句对应。
    译文里可用「¦」显式分句；句数对不上时整段不拆；碎句并回上一句。"""
    raw = split_sents(o)
    if len(raw) > 1:
        st = t.split("¦") if "¦" in t else split_sents(t)
        if "¦" in t:         # 白话按 sent_units 的句数给（碎句已并入上一句）：原文按同一规则并句
            units = sent_units(o)
            if len(st) == len(units) != len(raw):
                return list(zip(units, st))
        groups = _frag_groups(raw)
        if len(st) == len(raw):
            if "¦" in t:
                # 显式配译保留有正文的句子，即使底本在句首多了逗号。
                # 只有纯标点碎片仍需并回上一句。
                groups = []
                for k, x in enumerate(raw):
                    # 扩展区汉字也有正文意义，不能把单字句当作纯标点。
                    if groups and not any(char.isalnum() for char in x) and _ORPHAN.fullmatch(x):
                        groups[-1].append(k)
                    else:
                        groups.append([k])
            return [("".join(raw[k] for k in g), "".join(st[k] for k in g)) for g in groups]
        if len(st) == len(groups):
            return [("".join(raw[k] for k in g), x) for g, x in zip(groups, st)]
    return [(o, t.replace("¦", ""))]


def has_sentence_pairs(chunk):
    """Recognize explicit, nonempty glosses aligned with each original sentence."""
    original = split_sents(chunk["o"])
    modern = chunk["t"].split("¦")
    return (len(original) == len(modern) and all(t.strip() for t in modern)
            and [o for o, _ in split_pairs(chunk["o"], chunk["t"])] == original)


def orig_html(text):
    """原文中编者加的括注（年份、人名、注音）用淡色显示。"""
    parts = GLOSS.split(esc(text))
    return "".join(
        f'<span class="gl">{p}</span>' if i % 2 else p for i, p in enumerate(parts)
    )


def parse_juan(path):
    lines = path.read_text(encoding="utf8").splitlines()
    heading = lines[0].strip()
    entries = []
    cur = None
    for ln in lines[1:]:
        ln = ln.rstrip()
        if ln.startswith("# "):
            cur = {"title": ln[2:].strip(), "paras": [[]], "notes": []}
            entries.append(cur)
        elif not ln.strip():
            if cur and cur["paras"][-1]:
                cur["paras"].append([])
        elif ln.startswith("注："):
            cur["notes"].extend(split_notes(ln[2:].strip()))
        elif "||" in ln:
            o, t = (x.strip() for x in ln.split("||", 1))
            cur["paras"][-1].append((o, t))
        else:
            raise ValueError(f"{path}: 无法解析：{ln}")
    for e in entries:
        e["paras"] = [p for p in e["paras"] if p]
    return heading, entries


def is_wiki_source(url):
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    return any(host == domain or host.endswith("." + domain)
               for domain in ("wikisource.org", "wikipedia.org"))


def page(title, body, r, extra_js=False):
    js = f'<script src="{r}assets/reader.js?v={_READER_V}" defer></script>' if extra_js else ""
    return f"""<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
{CSS_LINK.format(r=r)}
<script src="{r}assets/theme.js"></script>
{js}
</head>
<body>
{body}
</body>
</html>
"""


def crumbs(items):
    return '<nav class="crumbs">' + " › ".join(
        f'<a href="{h}">{esc(t)}</a>' if h else f"<span>{esc(t)}</span>" for t, h in items
    ) + "</nav>"


def render_entry(i, e):
    out = [f'<section class="entry" id="e{i}">', f'<h3><span class="no">{cn(i)}</span>{esc(e["title"])}</h3>']
    flat = [o for para in e["paras"] for o, _t in para]
    anchors, notes = anchor_notes(flat, e["notes"])
    where = [[] for _ in flat]
    tail = 0
    for a in anchors:
        if a is None:
            tail += 1
        else:
            where[a[0]].append(a[1])
    num, fi = 1, 0
    for pi, para in enumerate(e["paras"]):
        spans = ""
        for o, t in para:
            pairs = marked_pairs(o, t, where[fi])
            if pairs is None:        # 极少数对不齐：该处注释记到全篇末尾
                tail += len(where[fi])
                pairs = split_pairs(o, t)
            fi += 1
            spans += "".join(f'<span class="s" tabindex="0" data-t="{esc(t2)}">{orig_html(o2)}</span>' for o2, t2 in pairs)
        if pi == len(e["paras"]) - 1:
            spans += NOTE_MARK * tail
        spans, num = number_marks(spans, num)
        out.append(f"<p>{spans}</p>")
    if notes:
        items = "".join(f"<li>{esc(n)}</li>" for n in notes)
        out.append(
            f'<button class="note-btn" type="button" aria-expanded="false" aria-controls="n{i}">'
            f'<span class="caret">▸</span> 注释（{len(notes)}）</button>'
            f'<ol class="notes" id="n{i}" hidden>{items}</ol>'
        )
    out.append("</section>")
    return "\n".join(out)


def build_juan(book, part, vol, src_path, avail):
    pslug, ptitle, pord, nvol = part[:4]
    is_xu = len(part) > 4
    heading, entries = parse_juan(src_path)
    r = "../../../"
    toc = "".join(f'<li><a href="#e{i}">{esc(e["title"])}</a></li>' for i, e in enumerate(entries, 1))
    prev_html = (f'<a href="juan{vol-1:02d}.html">← 卷{cn(vol-1)}</a>' if (vol - 1) in avail
                 else '<span class="off">&nbsp;</span>')
    next_html = (f'<a href="juan{vol+1:02d}.html">卷{cn(vol+1)} →</a>' if (vol + 1) in avail
                 else '<span class="off">下一卷：待整理</span>')
    if is_xu:
        prev_html = next_html = '<span class="off">&nbsp;</span>'
    body = f"""<header class="top">
{crumbs([("古典文库", r + "index.html"), (book["title"], "../index.html"), (ptitle, None)])}
<h1>{esc(ptitle)}<small>{esc(pord)}</small></h1>
<h2>{esc(heading)}</h2>
</header>
<main class="reading-layout">
<details class="toc" open><summary>本卷目录</summary><ol>{toc}</ol></details>
<div class="reading-content">
{chr(10).join(render_entry(i, e) for i, e in enumerate(entries, 1))}
<nav class="pager">{prev_html}<a href="../index.html">目录</a>{next_html}</nav>
</div>
</main>
<div id="tip" role="tooltip" hidden></div>
<footer>白话译文为辅助阅读的意译，如有出入，以原文为准。</footer>"""
    out = BOOKS_OUT / book["slug"] / pslug / f"juan{vol:02d}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(f"{ptitle}·{heading.split('（')[0]}", body, r, True), encoding="utf8")
    return len(entries)


def build_book(book):
    done = {}
    for part in book["parts"]:
        d = _src(book["slug"]) / part[0]
        files = sorted(d.glob("juan*.txt")) if d.exists() else []
        avail = {int(f.stem[4:]) for f in files}
        for f in files:
            vol = int(f.stem[4:])
            done[(part[0], vol)] = build_juan(book, part, vol, f, avail)
    sections = []
    for part in book["parts"]:
        pslug, ptitle, pord, nvol = part[:4]
        cells = []
        for v in range(1, nvol + 1):
            label = part[4] if len(part) > 4 else f"卷{cn(v)}"
            if (pslug, v) in done:
                count = "" if len(part) > 4 else f"<small>{done[(pslug, v)]}则</small>"
                cells.append(f'<li class="ok"><a href="{pslug}/juan{v:02d}.html">{label}{count}</a></li>')
            else:
                cells.append(f'<li class="todo"><span>{label}<small>待整理</small></span></li>')
        sections.append(f'<section class="part"><h2>{esc(ptitle)}<small>{esc(pord)}{'' if len(part) > 4 else f' · 共{nvol}卷'}</small></h2><ul class="vols">{"".join(cells)}</ul></section>')
    body = f"""<header class="top">
{crumbs([("古典文库", "../../index.html"), (book["title"], None)])}
<h1>{esc(book["title"])}<small>{esc(book["author"])}</small></h1>
{intro_html(book["slug"])}
</header>
<main>{"".join(sections)}</main>
<footer>已整理 {sum(n for (p, _), n in done.items() if p != "xu")} 则。</footer>"""
    out = BOOKS_OUT / book["slug"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(book["title"], body, "../../"), encoding="utf8")


# ---------- 楚辞：按篇目成页，原文分节、逐节译文与注释 ----------
CHUCI_PAGES = [
    ("lisao", "离骚"), ("jiuge", "九歌"), ("tianwen", "天问"), ("jiuzhang", "九章"),
    ("yuanyou", "远游"), ("buju", "卜居"), ("yufu", "渔父"), ("jiubian", "九辩"),
    ("zhaohun", "招魂"), ("dazhao", "大招"), ("xishi", "惜誓"), ("zhaoyinshi", "招隐士"),
    ("qijian", "七谏"), ("aishiming", "哀时命"), ("jiuhuai", "九怀"), ("jiutan", "九叹"),
    ("jiusi", "九思"),
]
SHIJING_PAGES = [
    ("xu", "毛诗序"),
    ("zhounan", "周南"), ("shaonan", "召南"), ("beifeng", "邶风"), ("yongfeng", "鄘风"),
    ("weifeng", "卫风"), ("wangfeng", "王风"), ("zhengfeng", "郑风"), ("qifeng", "齐风"),
    ("weifeng2", "魏风"), ("tangfeng", "唐风"), ("qinfeng", "秦风"), ("chenfeng", "陈风"),
    ("guifeng", "桧风"), ("caofeng", "曹风"), ("binfeng", "豳风"),
    ("xiaoya", "小雅"), ("daya", "大雅"), ("songzhou", "周颂"), ("lusong", "鲁颂"), ("shangsong", "商颂"),
]
GUWEN_PAGES = [
    ("xu", "序一、序二、例言"), ("juan01", "卷一·周文"), ("juan02", "卷二·周文"), ("juan03", "卷三·周文"), ("juan04", "卷四·战国文"),
    ("juan05", "卷五·秦汉文"), ("juan06", "卷六·汉文"), ("juan07", "卷七·六朝唐文"), ("juan08", "卷八·唐文"),
    ("juan09", "卷九·唐宋文"), ("juan10", "卷十·宋文"), ("juan11", "卷十一·宋文"), ("juan12", "卷十二·明文"),
]
SHISHUO_PAGES = [
    ("xu", "序"),
    ("dexing", "德行第一"), ("yanyu", "言语第二"), ("zhengshi", "政事第三"), ("wenxue", "文学第四"),
    ("fangzheng", "方正第五"), ("yaliang", "雅量第六"), ("shijian", "识鉴第七"), ("shangyu", "赏誉第八"),
    ("pinzao", "品藻第九"), ("guizhen", "规箴第十"), ("jiewu", "捷悟第十一"), ("suhui", "夙惠第十二"),
    ("haoshuang", "豪爽第十三"), ("rongzhi", "容止第十四"), ("zixin", "自新第十五"), ("qixian", "企羡第十六"),
    ("shangshi", "伤逝第十七"), ("qiyi", "栖逸第十八"), ("xianyuan", "贤媛第十九"), ("shujie", "术解第二十"),
    ("qiaoyi", "巧艺第二十一"), ("chongli", "宠礼第二十二"), ("rendan", "任诞第二十三"), ("jianao", "简傲第二十四"),
    ("paidiao", "排调第二十五"), ("qingdi", "轻诋第二十六"), ("jiajue", "假谲第二十七"), ("chumian", "黜免第二十八"),
    ("jinse", "俭啬第二十九"), ("taichi", "汰侈第三十"), ("fenjuan", "忿狷第三十一"), ("chanxian", "谗险第三十二"),
    ("youhui", "尤悔第三十三"), ("pilou", "纰漏第三十四"), ("huoni", "惑溺第三十五"), ("chouxi", "仇隙第三十六"),
]
def _shiji_pages():
    import json
    d = json.loads((ROOT / "shiji_pages.json").read_text(encoding="utf8"))
    out = []
    for grp, items in d:
        out.append((None, grp))
        out += [(f"juan{n:03d}", t) for n, t in items]
    return out


def _liaozhai_spec():
    import json
    progress = json.loads((ROOT / "sources/liaozhai/progress.json").read_text(encoding="utf8"))
    volumes = progress["volumes"]
    complete = sum(e["status"] == "complete" and e.get("kind") != "group"
                   for v in volumes for e in v.get("entries", []))
    drafts = sum(e["status"] == "draft" for v in volumes for e in v.get("entries", []))
    all_done = (all(v["status"] == "complete" for v in volumes)
                and progress["preface_status"] == "complete")
    status = (f"十二卷{complete}篇正文及《聊斋自志》全部整理完成；另保留卷十二附录分组说明。"
              if all_done else f"目前已整理{complete}篇，全文仍在整理中。")
    if drafts:
        status += f"另有{drafts}篇注译初稿待扩写复核，不计入完成篇数。"
    page_sources = {}
    if progress.get("preface_review", {}).get("source") == "wikisource":
        page_sources["zizhi"] = progress["preface_review"]
    for volume in volumes:
        entries = volume.get("entries", [])
        wiki_entries = [e for e in entries if e.get("review", {}).get("source") == "wikisource"]
        if wiki_entries:
            source = dict(wiki_entries[0]["review"])
            if len(wiki_entries) != len(entries):
                source["prefix"] = f"本卷第{int(wiki_entries[0]['id'])}—{int(wiki_entries[-1]['id'])}篇原文据"
                source["after"] = "此前各篇保留原扫描底本校录；"
            if any(e["status"] == "draft" for e in entries):
                source["after"] = source.get("after", "") + "本卷白话仍有速记式初稿，待逐句扩写复核，不代表整理完成；"
            page_sources[f"juan{volume['volume']:02d}"] = source
    return {"title": "聊斋志异", "author": "［清］蒲松龄", "unit": "篇",
            "count_entries": True, "summary_unit": "篇",
            "count": lambda secs: (sum(bool(s["chunks"]) for s in secs), "篇"),
            "index_footer": status,
            "page_sources": page_sources,
            "intro": "",
            "pages": [("zizhi", "聊斋自志")] + [
                (f"juan{v['volume']:02d}", f"卷{cn(v['volume'])}" +
                 ("（整理中）" if v["status"] == "in_progress" else "")) for v in volumes
            ]}


def _huainanzi_spec():
    import json
    progress = json.loads((ROOT / "sources/huainanzi/progress.json").read_text(encoding="utf8"))
    complete = sum(e["status"] == "complete" for v in progress["volumes"] for e in v.get("entries", []))
    completed_volumes = [f"卷{cn(v['volume'])}" for v in progress["volumes"] if v["status"] == "complete"]
    status = ("二十一卷全部整理完成。" if len(completed_volumes) == 21 else
              ("已完成" + "、".join(completed_volumes) + "，其余正文待整理。" if completed_volumes else "全文仍在整理中。"))
    return {"title": "淮南子", "author": "［西汉］刘安及其门客", "unit": "节",
            "page_sources": {"xu": _xu_source("huainanzi"), **{f"juan{v['volume']:02d}": next(e["review"] for e in v["entries"] if e.get("review", {}).get("source") == "wikisource")
                             for v in progress["volumes"] if any(e.get("review", {}).get("source") == "wikisource" for e in v.get("entries", []))}},
            "intro": "",
            "pages": [("xu", "叙（高诱）")] + [(f"juan{v['volume']:02d}", f"卷{cn(v['volume'])}·{v['title']}" +
                       ("（整理中）" if v["status"] == "in_progress" else "")) for v in progress["volumes"]]}


def _songlun_spec():
    import json
    progress = json.loads((ROOT / "sources/songlun/progress.json").read_text(encoding="utf8"))
    complete = sum(e["status"] == "complete" for v in progress["volumes"] for e in v.get("entries", []))
    completed = [f"卷{cn(v['volume'])}" for v in progress["volumes"] if v["status"] == "complete"]
    status = ("十五卷全部整理完成。" if len(completed) == 15 else
              ("已完成" + "、".join(completed) + "，其余正文待整理。" if completed else "全文仍在整理中。"))
    return {"title": "宋论", "author": "［清］王夫之", "unit": "篇",
            "count_entries": True, "summary_unit": "篇",
            "page_sources": {f"juan{v['volume']:02d}": next(e["review"] for e in v["entries"] if e.get("review", {}).get("source") == "wikisource")
                             for v in progress["volumes"] if any(e.get("review", {}).get("source") == "wikisource" for e in v.get("entries", []))},
            "intro": "",
            "pages": [(f"juan{v['volume']:02d}", f"卷{cn(v['volume'])}·{v['title']}" +
                       ("（整理中）" if v["status"] == "in_progress" else "")) for v in progress["volumes"]]}


def _yantielun_spec():
    import json
    progress = json.loads((ROOT / "sources/yantielun/progress.json").read_text(encoding="utf8"))
    complete = sum(e["status"] == "complete" for v in progress["volumes"] for e in v["entries"])
    completed = [f"卷{cn(v['volume'])}" for v in progress["volumes"] if v["status"] == "complete"]
    status = ("十卷六十篇全部整理完成。" if complete == 60 else
              ("已完成" + "、".join(completed) + "，其余正文待整理。" if completed else "全文仍在整理中。"))
    return {"title": "盐铁论", "author": "［西汉］桓宽", "unit": "篇",
            "count_entries": True, "summary_unit": "篇",
            "page_sources": {f"juan{v['volume']:02d}": next(e["review"] for e in v["entries"] if e.get("review", {}).get("source") == "wikisource")
                             for v in progress["volumes"] if any(e.get("review", {}).get("source") == "wikisource" for e in v["entries"])},
            "intro": "",
            "pages": [(f"juan{v['volume']:02d}", f"卷{cn(v['volume'])}" +
                       ("（整理中）" if v["status"] == "in_progress" else "")) for v in progress["volumes"]]}


def _yuewei_spec():
    import json
    progress = json.loads((ROOT / "sources/yuewei/progress.json").read_text(encoding="utf8"))
    stories = sum(e.get("kind") == "story" and e["status"] == "complete"
                  for v in progress["volumes"] for e in v.get("entries", []))
    completed = [f"卷{cn(v['volume'])}" for v in progress["volumes"] if v["status"] == "complete"]
    status = ("二十四卷全部整理完成。" if len(completed) == 24 else
              ("已完成" + "、".join(completed) + "，其余正文待整理。" if completed else "全文仍在整理中。"))
    return {"title": "阅微草堂笔记", "author": "［清］纪昀", "unit": "项",
            "count_entries": True, "summary_unit": "项",
            "page_sources": {f"juan{v['volume']:02d}": next(e["review"] for e in v["entries"] if e.get("review", {}).get("source") == "wikisource")
                             for v in progress["volumes"] if any(e.get("review", {}).get("source") == "wikisource" for e in v.get("entries", []))},
            "intro": "",
            "pages": [(f["slug"], f["title"]) for f in progress["front_matter"]] + [
                (f"juan{v['volume']:02d}", f"卷{cn(v['volume'])}·{v['title']}" +
                 ("（整理中）" if v["status"] == "in_progress" else "")) for v in progress["volumes"]]}


def _mudanting_spec():
    pages = []
    for d in sorted((_src("mudanting")).glob("[0-9][0-9]")):
        head = (d / "01.txt").read_text(encoding="utf8").splitlines()[0][2:].strip()
        no, _, name = head.partition(" ")
        pages.append((d.name, f"{no}·{name}"))
    if (_src("mudanting") / "fu" / "01.txt").exists():
        pages.append(("fu", "附·杜丽娘慕色还魂话本"))
    return {"title": "牡丹亭", "author": "［明］汤显祖", "unit": "出", "no_tip": True, "side_toc": True,
            "intro": "",
            "pages": pages}


def _jinpingmei_spec():
    catalog = _catalog_json((ROOT / "sources/jinpingmei/chapters.json"))
    pages = []
    for entry in catalog:
        slug = entry["slug"]
        if slug != "xu" and (int(slug) - 1) % 10 == 0:
            n = int(slug)
            pages.append((None, f"第{cn(n)}回至第{cn(n + 9)}回"))
        pages.append((slug, entry["title"]))
    return {
        "title": "金瓶梅（崇祯本）", "author": "［明］兰陵笑笑生", "unit": "回",
        "prose": True, "no_tip": True, "side_toc": True, "home_intro_own": True,
        "reading_hint": "", "no_count": True, "pages": pages,
        "index_footer": "崇祯本，收序及一百回。",
        "page_options": {e["slug"]: {"footer": "崇祯本正文。"} for e in catalog},
        "page_sources": {e["slug"]: {"url": e["url"], "revision": e["revision"]} for e in catalog},
    }


def _plain_novel_spec(slug, title, author, unit, count):
    catalog = _catalog_json((ROOT / "sources" / slug / "chapters.json"))
    pages = []
    for entry in catalog:
        key = entry["slug"]
        if key.isdigit() and (int(key) - 1) % 10 == 0:
            n = int(key)
            pages.append((None, f"第{cn(n)}{unit}至第{cn(min(n + 9, count))}{unit}"))
        pages.append((key, entry["title"]))
    return {
        "title": title, "author": author, "unit": unit, "pages": pages,
        "prose": True, "no_tip": True, "side_toc": True, "home_intro_own": True,
        "reading_hint": "", "no_count": True, "omit_source_credit": True,
        "index_footer": f"全书{cn(count)}{unit}。" if slug != "erke" else "收序及四十卷。",
        "page_options": {e["slug"]: {"footer": ""} for e in catalog},
    }


def _rulinwaishi_spec():
    catalog = _catalog_json((ROOT / "sources/rulinwaishi/chapters.json"))
    pages = []
    for entry in catalog:
        slug = entry["slug"]
        if (int(slug) - 1) % 10 == 0:
            n = int(slug)
            pages.append((None, f"第{cn(n)}回至第{cn(min(n + 9, len(catalog)))}回"))
        pages.append((slug, entry["title"]))
    return {
        "title": "儒林外史", "author": "［清］吴敬梓", "unit": "回",
        "prose": True, "no_tip": True, "side_toc": True, "home_intro_own": True,
        "reading_hint": "", "no_count": True, "pages": pages,
        "index_footer": "全书五十六回。", "omit_source_credit": True,
        "page_options": {e["slug"]: {"footer": ""} for e in catalog},
        "page_sources": {e["slug"]: {"url": e["url"], "revision": e["revision"]} for e in catalog},
    }


def _sanyan_spec(slug, title):
    entries = _catalog_json((ROOT / "sources" / slug / "chapters.json"))
    pages = [(p["slug"], p["title"]) for p in entries]
    return {"title": title, "author": "［明］冯梦龙辑", "unit": "卷",
            "prose": True, "no_tip": True, "side_toc": True, "no_count": True,
            "wide_index": True, "home_intro_own": True, "pages": pages,
            "reading_hint": "", "index_footer": "",
            "page_options": {key: {"footer": ""} for key, _ in pages}}


def _laocanyoujixuji_spec():
    base = ROOT / "sources/laocanyoujixuji"
    catalog = json.loads((base / "catalog.json").read_text(encoding="utf8"))
    pages = [(p["slug"], p["title"]) for p in catalog]
    return {"title": "老残游记续集", "author": "［清］刘鹗", "unit": "回",
            "prose": True, "no_tip": True, "side_toc": True, "no_count": True,
            "wide_index": True, "home_intro_own": True, "pages": pages,
            "reading_hint": "", "index_footer": "",
            "page_options": {slug: {"footer": ""} for slug, _ in pages}}


def _laocanyouji_spec():
    base = ROOT / "sources/laocanyouji"
    catalog = json.loads((base / "catalog.json").read_text(encoding="utf8"))
    pages = [(p["slug"], p["title"]) for p in catalog]
    return {"title": "老残游记", "author": "［清］刘鹗", "unit": "回",
            "prose": True, "no_tip": True, "side_toc": True, "no_count": True,
            "wide_index": True, "home_intro_own": True,
            "pages": pages, "reading_hint": "", "index_footer": "",
            "page_options": {slug: {"footer": ""} for slug, _ in pages}}


def _hongloumeng_spec():
    pages = []
    front = [(slug, (_src("hongloumeng") / slug / "01.txt").read_text(encoding="utf8").splitlines()[0][2:].strip())
             for slug in ("xuyan", "bianyan", "fanli", "shuoming", "qixu") if (_src("hongloumeng") / slug / "01.txt").exists()]
    if front:      # 俞平伯评点本的书前各篇
        pages.append((None, "序与凡例"))
        pages.extend(front)
    for d in sorted((_src("hongloumeng")).glob("[0-9][0-9][0-9]")):
        n = int(d.name)
        if (n - 1) % 10 == 0:
            pages.append((None, f"第{cn(n)}回至第{cn(n + 9)}回"))
        head = (d / "01.txt").read_text(encoding="utf8").splitlines()[0][2:].strip()
        no, _, name = head.partition(" ")
        pages.append((d.name, f"{no}·{name}"))
    return {"title": "红楼梦（俞平伯评点）", "author": "［清］曹雪芹、高鹗", "unit": "回", "prose": True, "no_tip": True, "side_toc": True, "center_poems": True, "reading_hint": "", "omit_source_credit": True,
            "intro": "",
            "pages": pages}


def _shitouji_spec():
    """维基文库《脂硯齋重評石頭記》汇本：正文与脂批（小字灰色）、页面脚注（①②…）照录，不作白话。"""
    pages = [(None, "序与凡例"), ("qixu", "戚蓼生序"), ("fanli", "凡例")]
    for d in sorted((_src("shitouji")).glob("[0-9][0-9][0-9]")):
        n = int(d.name)
        if (n - 1) % 10 == 0:
            pages.append((None, f"第{cn(n)}回至第{cn(n + 9)}回"))
        head = (d / "01.txt").read_text(encoding="utf8").splitlines()[0][2:].strip()
        no, _, name = head.partition(" ")
        pages.append((d.name, f"{no}·{name}"))
    return {"title": "脂砚斋重评石头记", "author": "［清］曹雪芹（著）、脂砚斋（评）", "unit": "回", "prose": True, "no_tip": True, "side_toc": True,
            "side_toc_always": True, "no_count": True, "wide_index": True, "source_markers": True, "ed_notes": True,
            "omit_source_credit": True, "reading_hint": "", "pages": pages}


def _xianqing_spec():
    import json
    progress = json.loads((ROOT / "sources/xianqing/progress.json").read_text(encoding="utf8"))
    return {"title": "闲情偶寄", "author": "［清］李渔", "unit": "项",
            "count_entries": True, "summary_unit": "项",
            "intro": "",
            "pages": [(f["slug"], f["title"]) for f in progress["front_matter"]] + [
                (f"juan{v['volume']:02d}", f"卷{cn(v['volume'])}·{v['title']}") for v in progress["volumes"]]}


def _xiaochuang_spec():
    import json
    progress = json.loads((ROOT / "sources/xiaochuang/progress.json").read_text(encoding="utf8"))
    translated = sum(p.get("translated_paragraphs", 0) for p in progress["pages"])
    notes = sum(p.get("editor_notes", 0) for p in progress["pages"])
    return {"title": "小窗幽记", "author": "［明］陆绍珩 选，陆绍琏 阅", "unit": "项",
            "count": lambda secs: (sum(1 for s in secs if s["title"].isdigit()), "则"),
            "no_tip": True, "side_toc": True, "count_entries": True, "summary_unit": "项",
            "original_only": True,
            "intro": "",
            "index_footer": f"原文收录1547段；已配白话与编者注释{translated}段。原站校勘记另列，不计作编者注释。",
            "pages": [(p["slug"], p["title"]) for p in progress["pages"]],
            "page_options": {p["slug"]: {"no_tip": False,
                  "reading_hint": "本卷已配逐句白话与独立注释。卷末另附原站校勘记。",
                  "footer": "白话、题解与独立注释为编者自撰；疑字保留并注出暂解。卷末校勘记为原站文字，未据影印本逐字校勘。"}
                             for p in progress["pages"] if p["status"] == "annotated"},
            "page_sources": {p["slug"]: p["source"] for p in progress["pages"]}}


def _canying_spec():
    import json
    progress = json.loads((ROOT / "sources/canying/progress.json").read_text(encoding="utf8"))
    completed = progress.get("annotated_paragraphs", [])
    status = ((f"已完成全部{len(completed)}段的逐句白话、题解与分条注释。" if len(completed) == 390
               else f"已完成第1—{len(completed)}段的逐句白话、题解与分条注释，其余段落保留原文阅读版。")
              if completed else "白话与编者释义待整理。")
    return {"title": "餐樱庑随笔", "author": "［清］况周颐", "unit": "段",
            "prose": True, "no_tip": True, "original_only": True,
            "count_entries": True, "summary_unit": "段",
            "reading_hint": "原文阅读版；白话译文与编者释义尚待整理。括号内为底本夹注，〔缺字〕标记原站未能显示的旧字库字形。左侧编号沿用原站段号。",
            "original_footer": "底本夹注保留在正文括号中；未据影印本逐字校勘。分页与目录摘句为整理者所加，不代表原书卷目。",
            "intro": "",
            "index_footer": f"原文收录390段；已配白话、题解与编者注释{len(completed)}段。",
            "pages": [(p["slug"], p["title"]) for p in progress["pages"]],
            "page_options": {p["slug"]: {"no_tip": False,
                  "reading_hint": "括号内仍保留底本夹注，疑字、缺字的辨读见注释。",
                  "footer": "白话、题解与词条注释为编者自撰；原站夹注保留在正文括号中。疑字另注，原文尚未据影印本逐字校定。"}
                             for p in progress["pages"] if p.get("annotation_status") == "complete"},
            "page_sources": {p["slug"]: p["source"] for p in progress["pages"]}}


def _four_classics_spec(slug):
    import json
    import sys
    # Editorial metadata is shared with the reproducible source preparation tool.
    sys.path.insert(0, str(ROOT / "tools"))
    from four_classics_notes import META
    meta = META[slug]
    progress = json.loads((ROOT / "sources" / slug / "progress.json").read_text(encoding="utf8"))
    return {"title": meta["title"], "author": meta["author"], "unit": meta["unit"],
            "prose": meta["prose"], "no_tip": True, "side_toc": True,
            "center_poems": slug in ("xiyouji", "shuihuzhuan", "sanguoyanyi", "roupotuan"),
            "count_entries": False,
            **({"count": lambda secs: (sum(1 for s in secs if s["title"].endswith("折")), "折")}
               if slug == "xixiangji" else {"no_count": True}),
            "index_footer": f"正文 {progress['chapter_count']} {meta['unit']}；另收全书题解及所选版本附文。",
            "reading_hint": "",
            "intro": "",
            "pages": [(p["slug"], p["title"]) for p in progress["pages"] if p["slug"] != "tijie"],
            "page_sources": {p["slug"]: p["source"] for p in progress["pages"] if "source" in p}}


def _shangjunshu_spec():
    import json
    progress = json.loads((ROOT / "sources/shangjunshu/progress.json").read_text(encoding="utf8"))
    return {"title": "商君书", "author": "［战国］商鞅及后学（旧题商鞅）", "unit": "目",
            "count_entries": True, "summary_unit": "目",
            "intro": "",
            "index_footer": "五卷26目：24篇现存正文，另2目正文亡佚。",
            "pages": [(f"juan{v['volume']:02d}", f"卷{cn(v['volume'])}") for v in progress["volumes"]],
            "page_sources": {f"juan{v['volume']:02d}": v["source"] for v in progress["volumes"]}}


def _zuozhuan_spec():
    import json
    progress = json.loads((ROOT / "sources/zuozhuan/progress.json").read_text(encoding="utf8"))
    return {"title": "春秋左传", "author": "［春秋］左丘明（相传）", "unit": "年",
            "count_entries": False,
            "count": lambda secs: (len({s["title"].split("·")[0] for s in secs}), "年"),
            "intro": "",
            "pages": [(p["slug"], p["title"]) for p in progress["pages"]],
            "page_sources": {p["slug"]: p["source"] for p in progress["pages"]}}


def _zhenglun_changyan_spec():
    import json
    progress = json.loads((ROOT / "sources/zhenglun-changyan/progress.json").read_text(encoding="utf8"))
    pages = progress["pages"]
    body = next(p for p in pages if p["slug"] == "zhenglun")
    done = sum(u["status"] == "complete" for u in body["units"])
    changyan = [u for p in pages if p["slug"].startswith("changyan") for u in p["units"]]
    changyan_done = sum(u["status"] == "complete" for u in changyan)
    status = (f"《政论》正文{done}/{len(body['units'])}段、《昌言》含资料附录{changyan_done}/{len(changyan)}段已注译。"
              + ("所据辑本整理完成。" if progress["status"] == "complete" else "合目尚未完成。"))
    return {"title": "政论·昌言", "author": "［东汉］崔寔／仲长统", "unit": "项",
            "count_entries": True, "summary_unit": "项", "index_footer": status,
            "intro": "",
            "pages": [(p["slug"], p["title"]) for p in pages if p["slug"] != "tijie"],     # 不设“全书题解与版本范围”页
            "page_sources": {p["slug"]: dict(p["source"], after="底本〈夹注〉原样分条移入注释，原位映射保存在来源进度中；")
                             for p in pages if "source" in p},
            "page_options": {p["slug"]: {"footer": "白话、题解及释词为编者自撰；标作底本夹注的异文、引书说明沿用维基辑本，分别保留，不混署古作者。"}
                             for p in pages}}


def _mengxi_spec():
    import json
    progress = json.loads((ROOT / "sources/mengxi/progress.json").read_text(encoding="utf8"))
    pages = progress["pages"]
    total = sum(len(p["units"]) for p in pages)
    done = sum(u["status"] == "complete" for p in pages for u in p["units"])
    status = f"已注译{done}/{total}个原文段落单元；段落不等同原书条数。全书整理中。"
    return {"title": "梦溪笔谈", "author": "［北宋］沈括", "unit": "段",
            "count_entries": True, "summary_unit": "段", "index_footer": status,
            "intro": "",
            "pages": [(p["slug"], p["title"] + (f"（已译{sum(u['status'] == 'complete' for u in p['units'])}/{len(p['units'])}段）"
                       if p.get("annotation_status") == "in_progress" else "")) for p in pages
                      if p["slug"] not in ("tijie", "tiyao")],     # 从沈括自序开始，不设“全书题解”“四库提要”页
            "page_sources": {p["slug"]: p["source"] for p in pages if "source" in p}}


def _zhanguoce_spec():
    progress = json.loads((ROOT / "sources/zhanguoce/progress.json").read_text(encoding="utf8"))
    body_pages = [p for p in progress["pages"] if p["slug"] not in [f"{prefix}{i:02}" for prefix in ("xu", "fu") for i in range(1, 7)]]
    done = sum(u["status"] == "complete" and u.get("kind") != "source_note_appendix" for p in body_pages for u in p["units"])
    finished = len(body_pages) == 33 and all(u["status"] == "complete" for p in progress["pages"] for u in p["units"])
    status = (f"所据士礼居本三十三卷{done}篇策文、六篇序、六篇附文及底本附引1项均已注译。" if finished else f"已注译{done}篇策文，全书整理中。") + "六篇序与六篇附文各合为一个阅读条目，每篇只列一个目录标题。"
    return {"title": "战国策（士礼居丛书本）", "author": "［汉］刘向编｜［清］黄丕烈札记",
            "unit": "项", "summary_unit": "项", "count_entries": True, "strict_pairs": True, "side_toc": True,
            "index_footer": status,
            "intro": "",
            "pages": [(p["slug"], p["title"]) for p in progress["pages"]],
            "page_sources": {p["slug"]: dict(p["source"], after="底本夹注分条移入注释；卷首注附于首篇，原位映射另存。题解、白话与编者释词为自撰。") for p in progress["pages"]},
            "page_options": {p["slug"]: {"footer": "本页原作／材料署名：" + p.get("author", "刘向编，士礼居本所录诸家校注") + "。原注与编者自撰题解、白话、释词分别标明；疑文照录，未补造佚文。"} for p in progress["pages"]}}


def _zhanguoce_grouped_spec():
    spec = _zhanguoce_spec()
    config = json.loads((ROOT / "sources/zhanguoce/reading-groups.json").read_text(encoding="utf8"))
    groups = config["groups"]
    members = {old: g for g in groups for old in g["members"]}
    pages = []
    for slug, title in spec["pages"]:
        if slug not in members:
            pages.append((slug, title))
        elif slug == members[slug]["members"][0]:
            pages.append((members[slug]["slug"], members[slug]["title"]))
    spec["pages"] = pages
    spec["page_redirects"] = {old: f'{g["slug"]}.html#e{i}' for g in groups for i, old in enumerate(g["members"], 1)}
    spec["section_sources"] = {g["slug"]: {e["title"]: dict(e["source"], author=e["author"]) for e in g["entries"]} for g in groups}
    for g in groups:
        spec["page_sources"][g["slug"]] = dict(url="https://zh.wikisource.org/wiki/戰國策_(士禮居叢書本)", label="维基文库士礼居本目录", after="每篇的原署、来源和修订号分别列于篇首；完整段落合属一篇，不列分段目录。")
        spec["page_options"][g["slug"]] = {"footer": "每篇保留原文段落、逐句白话、独立分行原注及编者注；原始分段稿和原位映射另存供核验。"}
    return spec


def _annotated_selection(slug, title, footer):
    progress = json.loads((ROOT / "sources" / slug / "progress.json").read_text(encoding="utf8"))
    pages = [p for p in progress["pages"] if p["status"] == "complete"]
    catalog = progress.get("catalog")
    order = (json.loads((ROOT / "sources" / slug / catalog).read_text(encoding="utf8"))["pages"]
             if catalog else pages)
    display = [(p["slug"], p["title"]) for p in order]
    if slug == "shangshu":
        witness = json.loads((ROOT / "sources/shangshu/catalog.json").read_text(encoding="utf8"))
        titles = {p["slug"]: p["title"] for p in pages}
        display = [(None, "卷首"), ("shuxu", "书序")]
        group = None
        for p in witness:
            if p["group"] != group:
                group = p["group"]
                display.append((None, group))
            display.append((p["slug"], titles.get(p["slug"], p["title"].split("，原文见", 1)[0])))
        completed = sum(p["slug"] != "shuxu" for p in pages)
        preface = "书序另列，已注译" if "shuxu" in titles else "书序另列"
        footer = f"传世正文{len(witness)}篇，已完成{completed}篇逐句注译；{preface}。清华简不计入传世篇数。"
    if catalog:
        footer = f"全书{len(order)}篇，已完成{len(pages)}篇逐句注译。"
    return {"title": title, "author": "［西汉］戴圣辑" if slug == "liji" else "［先秦］佚名", "unit": "节", "intro": "",
            "count_entries": True, "strict_pairs": True, "side_toc": True,
            "index_footer": footer, "visible_intro_credit": slug == "shangshu",
            "pages": display,
            "page_sources": {p["slug"]: dict(p["source"], label="维基文库",
                            after="原文据所列修订；分节标题、题解、白话与释词为本库整理。") for p in pages}}


def _xunzi_spec():
    spec = _annotated_selection("xunzi", "荀子", "")
    root = ROOT / "sources/xunzi"
    catalog = json.loads((root / "catalog.json").read_text(encoding="utf8"))
    pages, volume = [], None
    for entry in catalog["pages"]:
        if entry["volume"] != volume:
            volume = entry["volume"]
            pages.append((None, f"第{cn(volume)}卷" if volume else "卷首"))
        pages.append((entry["slug"], entry["title"]))
    done = spec["page_sources"]
    count = sum(slug != "xu" for slug in done)
    spec.update(author="［战国］荀况", unit="节", pages=pages, visible_intro_credit=True,
                index_footer=f"全书二十卷三十二篇，已完成{count}篇逐句注译；《荀子序》另列。")
    return spec


def _jiayou_spec():
    spec = _annotated_selection("jiayou", "嘉祐集", "")
    progress = json.loads((ROOT / "sources/jiayou/progress.json").read_text(encoding="utf8"))
    finished = sum(p["status"] == "complete" for p in progress["pages"])
    spec.update(author="［北宋］苏洵", unit="篇",
                index_footer=f"卷一至卷十六及补遗，共17项；已完成{finished}项逐句注译。")
    return spec


def _classics_spec():
    entries = json.loads((ROOT / "sources" / "classic_list" / "entries.json").read_text(encoding="utf8"))
    return {"title": "经典名篇", "author": "个人选藏", "unit": "篇",
            "count_entries": True, "strict_pairs": True, "side_toc": True, "wide_index": True, "entry_search": True,
            "intro": "",
            "pages": [(e["slug"], e["title"] + "｜" + e["author"]) for e in entries],
            "section_sources": {e["slug"]: {sec["title"]: dict(sec["source"], author=sec.get("author", e["author"]))
                                           for sec in e["sections"]} for e in entries if "sections" in e},
            "page_redirects": {old: target for e in entries for old, target in e.get("redirects", {}).items()},
            "page_options": {e["slug"]: {"footer": e["footer"]} for e in entries if "footer" in e},
            "page_tails": {e["slug"]: e["tail"] for e in entries if "tail" in e},
            "page_sources": {e["slug"]: e["source"] for e in entries if "source" in e},
            "index_footer": f"已整理{len(entries)}项（《过秦论》上中下合列一项，《永州八记》随柳宗元选文列出，同一作者的多篇合为“某某选文”一项，三苏《六国论》合列一项）。底本疑误保留加注；赵秉忠策文所据电子本尚待影像校勘。"}


def _zengguofan_spec():
    progress = json.loads((ROOT / "sources/zengguofan/progress.json").read_text(encoding="utf8"))
    done, total = progress["annotated_letters"], progress["letters"]
    return {"title": "曾国藩家书", "author": "［清］曾国藩", "unit": "篇",
            "prose": True, "count_entries": True, "strict_pairs": True,
            "intro": "",
            "index_footer": f"三章{done}/{total}封家信及9项附文全部完成注译，共{progress['annotated_sentences']}句白话、{progress['notes']}条注。维基文库目录所列第四章无正文。",
            "reading_hint": "",
            "pages": [(p["slug"], p["title"]) for p in progress["pages"]],
            "page_sources": {p["slug"]: {**p["source"], "after": "整理夹注内句末标点，并删除段末孤立的残引号、间隔点；疑字照录，原站标题与日期不合处另注。"}
                             for p in progress["pages"]}}


def _zizhitongjian_spec():
    cat = json.loads((ROOT / "sources/zizhitongjian/catalog.json").read_text(encoding="utf8"))

    def year(y):
        return f"前{-y}" if y < 0 else str(y)
    pages = []
    for ji in cat["ji"]:
        pages.append((None, f"{ji['name']}（卷{cn(ji['first'])}至卷{cn(ji['last'])}，共{ji['volumes']}卷）"))
        for v in cat["volumes"]:
            if v["ji"] == ji["name"]:
                span = year(v["start_year"]) if v["start_year"] == v["end_year"] else f"{year(v['start_year'])}—{year(v['end_year'])}"
                pages.append((v["slug"], f"卷{cn(v['n'])}·{v['name']}｜{span}"))
    fulu = json.loads((ROOT / "sources/zizhitongjian/progress.json").read_text(encoding="utf8"))["pages"]
    pages.append((None, f"附录（{len(fulu)}篇）"))
    pages.extend((p["slug"], p["title"]) for p in fulu)
    jp = ROOT / "sources/zizhitongjian/progress_juan.json"
    juan = json.loads(jp.read_text(encoding="utf8"))["pages"] if jp.exists() else []
    return {"title": "资治通鉴", "author": "［宋］司马光 撰，［元］胡三省 音注", "unit": "卷", "summary_unit": "卷", "wide_index": True, "no_count": True,
            "intro": "",
            "index_footer": "周纪至五代各纪（卷一至卷二百九十四）已整理：按年分节，配逐句白话、题解与注释，点校者的校刊记另列于卷末。"
                            "附录含新注序、宋神宗序、进书表、奖谕诏书、校勘人姓名、释例，以及刘恕《资治通鉴外纪》序和卷四至卷十（外纪卷一至卷三在维基文库仅见四库全书本，未收）。"
                            "纪年起止据各卷卷首“起…尽…凡…年”换算，个别卷首缺载者据正文年份标目推得，详见 sources/zizhitongjian/README.md。",
            "page_sources": {p["slug"]: {**p["source"], "after": "原站点校者以〔　〕补入、以（　）删去的字，已按校改后的定本录入，段首校记序号去掉；"} for p in juan},
            "pages": pages}


def _prose_pages_spec(slug, title, author, footer, groups):
    """《东京梦华录》《传习录》：页表读自 sources/<slug>/progress.json；groups 把页按卷分组。"""
    progress = json.loads((ROOT / f"sources/{slug}/progress.json").read_text(encoding="utf8"))
    pages = []
    for name, prefixes in groups:
        members = [p for p in progress["pages"] if p["slug"].startswith(prefixes)]
        if members:
            pages.append((None, name))
            pages.extend((p["slug"], p["title"]) for p in members)
    return {"title": title, "author": author, "unit": "节", "summary_unit": "节", "wide_index": True,
            "index_footer": footer, "reading_hint": "",
            "pages": pages,
            "page_sources": {p["slug"]: {**p["source"], "after": "原站标点保持不变；"} for p in progress["pages"]}}


def _donglinghualu_spec():
    return _prose_pages_spec(
        "donglinghualu", "东京梦华录", "［宋］孟元老",
        "序及卷一至卷十全部整理完成；原站标点与文字保持不变，疑误字只在注中说明。", [("序", ("xu",)), ("正文", ("juan",))])


def _chuanxilu_spec():
    return _prose_pages_spec(
        "chuanxilu", "传习录", "［明］王守仁 撰，门人徐爱等 录",
        "卷上、中、下及序跋全部整理完成；条目编号为维基文库本所标，原站标点与文字保持不变，疑误字只在注中说明。",
        [("卷上", ("shang",)), ("卷中", ("zhong",)), ("卷下", ("xia",))])


def _xu_source(slug):
    """维基文库序页的出处信息，供序页页脚使用。"""
    d = json.loads((ROOT / f"sources/{slug}/wikisource/xu.json").read_text(encoding="utf8"))
    return {"title": d["title"], "url": d["url"], "revision": d["revision"], "after": "原站标点保持不变；疑误字只在注中说明。"}


def _works_spec(slug, title, author, unit, tijie=True, gloss=False, count=None, footer=None, groups=None):
    """关汉卿杂剧、赵氏孤儿等：页表读自 sources/<slug>/progress.json（页下按折/回分节）。"""
    progress = json.loads((ROOT / f"sources/{slug}/progress.json").read_text(encoding="utf8"))
    pages = [(p["slug"], p["title"]) for p in progress["pages"]]
    if groups:    # [(组名, 页数)]：在目录页按组加标题行
        grouped, i = [], 0
        for name, n in groups:
            grouped.append((None, name))
            grouped.extend(pages[i:i + n])
            i += n
        assert i == len(pages), (slug, i, len(pages))
        pages = grouped
    spec = {"title": title, "author": author, "unit": unit, "summary_unit": unit, "wide_index": True,
            "prose": not gloss, "no_tip": not gloss, "side_toc": True, "count_entries": False, "no_count": True,
            "intro": "", "pages": pages,
            "page_sources": {p["slug"]: p["source"] for p in progress["pages"]}}
    if not gloss:
        spec["reading_hint"] = ""
    if footer:
        spec["index_footer"] = footer
    spec["single_page"] = sum(1 for p in pages if p[0]) == 1
    return spec


def _dengxizi_spec():
    base = ROOT / "sources/dengxizi"
    pages = [("p01", "无厚"), ("p02", "转辞")]
    sources = {}
    for slug, _ in pages:
        witness = json.loads((base / f"{slug}.json").read_text(encoding="utf8"))
        sources[slug] = {k: witness[k] for k in ("url", "revision")}
    return {"title": "邓析子", "author": "［春秋］邓析（旧题）", "prose": True,
            "strict_pairs": True, "side_toc": True, "no_count": True, "pages": pages,
            "home_intro_own": True, "visible_intro_credit": True,
            "page_sources": sources, "reading_hint": "", "index_footer": "",
            "page_options": {slug: {"footer": ""} for slug, _ in pages}}


def _xuanzhenzi_spec():
    witness = json.loads((ROOT / "sources/xuanzhenzi/wikisource.json").read_text(encoding="utf8"))
    pages = [("p01", "卷上·碧虚"), ("p02", "卷中·惊驽"), ("p03", "卷下·涛之灵")]
    return {"title": "玄真子", "author": "［唐］张志和", "prose": True,
            "strict_pairs": True, "side_toc": True, "no_count": True, "pages": pages,
            "page_sources": {slug: {k: witness[k] for k in ("url", "revision")} for slug, _ in pages},
            "reading_hint": "", "index_footer": "",
            "page_options": {slug: {"footer": ""} for slug, _ in pages}}


def _dadailiji_spec():
    base = ROOT / "sources/dadailiji"
    catalog = json.loads((base / "index.json").read_text(encoding="utf8"))
    pages = [(p["slug"], p["title"]) for p in catalog["pages"]]
    sources = {}
    for slug, _ in pages:
        witness = json.loads((base / f"{slug}.json").read_text(encoding="utf8"))
        sources[slug] = {k: witness[k] for k in ("url", "revision")}
    return {"title": "大戴礼记", "author": "［西汉］戴德辑", "prose": True,
            "strict_pairs": True, "side_toc": True, "home_intro_own": True,
            "visible_intro_credit": True, "no_count": True, "pages": pages,
            "page_sources": sources, "reading_hint": "", "index_footer": "",
            "page_options": {slug: {"footer": ""} for slug, _ in pages}}


def _luoyangjialanji_spec():
    base = ROOT / "sources/luoyangjialanji"
    catalog = _catalog_json((base / "chapters.json"))
    return {
        "title": "洛阳伽蓝记", "author": "［北魏］杨衒之", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "pages": [(page["slug"], page["title"]) for page in catalog],
        "index_footer": "",
    }


def _fangyan_spec():
    catalog = _catalog_json((ROOT / "sources/fangyan/chapters.json"))
    return {
        "title": "方言", "author": "［西汉］扬雄", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "pages": [(page["slug"], page["title"]) for page in catalog],
        "index_footer": "",
    }


def _wenxuan_spec():
    def page_title(ch):
        if ch["slug"] == "xu":
            return "序"
        seen = []
        for sec in ch["sections"]:
            label = sec["path"][:2][-1] if sec["path"] else sec["title"]
            if label not in seen:
                seen.append(label)
        return f'{ch["title"]}·{"、".join(seen[:2])}' + ("等" if len(seen) > 2 else "")

    catalog = _catalog_json((ROOT / "sources/wenxuan/chapters.json"))
    authors_path = ROOT / "sources/wenxuan/authors.json"
    authors = json.loads(authors_path.read_text(encoding="utf8")) if authors_path.exists() else {}
    names = {"古诗一十九首": "古诗十九首"}
    sub_labels = {}
    for ch in catalog:
        titles = {sec["title"] for sec in ch["sections"]}
        page_authors = {a for a in (authors.get(ch["slug"]) or []) if a}
        same_author = len(page_authors) <= 1          # 全卷同一作者时，目录里不必重复
        labels = []
        for k, sec in enumerate(ch["sections"]):
            label = re.sub(r"\s*\(([^)]*)\)", r"（\1）", sec["title"])   # 标题里的半角“ (作者)”统一为全角
            parent = sec["path"][2] if len(sec["path"]) >= 3 else ""
            if parent and parent not in titles:        # 只有目录作用的上级（如《古诗十九首》）才并入标题
                label = f'{names.get(parent, parent)}·{label}'
            who = (authors.get(ch["slug"]) or [])[k:k + 1]
            if who and who[0] and who[0] != "无名氏" and who[0] not in label and not same_author:
                label += f"（{who[0]}）"
            labels.append(label)
        sub_labels[ch["slug"]] = labels
    return {
        "sub_labels": sub_labels,
        "title": "昭明文选", "author": "［南朝梁］萧统编", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "pages": [(ch["slug"], page_title(ch)) for ch in catalog],
        "index_footer": "",
    }


def _dongpozhilin_spec():
    catalog = _catalog_json((ROOT / "sources/dongpozhilin/chapters.json"))

    def page_title(ch):
        if ch["slug"] == "xu":
            return "序"
        seen = []
        for sec in ch["sections"]:
            if sec["path"][0] not in seen:
                seen.append(sec["path"][0])
        return f'{ch["title"]}·{"、".join(seen[:2])}' + ("等" if len(seen) > 2 else "")

    return {
        "title": "东坡志林", "author": "［北宋］苏轼", "prose": True, "home_intro_own": True,
        "strict_pairs": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "sub_labels": {ch["slug"]: [sec["title"] for sec in ch["sections"]] for ch in catalog},
        "pages": [(ch["slug"], page_title(ch)) for ch in catalog],
        "index_footer": "",
    }


def _changliwenchao_spec():
    catalog = _catalog_json((ROOT / "sources/changliwenchao/chapters.json"))
    return {
        "title": "昌黎文钞", "author": "［唐］韩愈著，［明］茅坤编", "prose": True,
        "strict_pairs": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "sub_labels": {ch["slug"]: [sec["title"] for sec in ch["sections"]] for ch in catalog},
        "pages": [(ch["slug"], ch["title"]) for ch in catalog],
        "index_footer": "",
    }


def _grouped_pages(slug, catalog):
    """页表按 sources/<slug>/pages.json 里的分组插入组名行（组名取自维基文库目录页）。"""
    grp = {sl: g for sl, _t, g in json.loads((ROOT / f"sources/{slug}/pages.json").read_text(encoding="utf8"))}
    pages, last = [], None
    for ch in catalog:
        g = grp.get(ch["slug"])
        if g and g != last:
            pages.append((None, g))
        last = g
        pages.append((ch["slug"], ch["title"]))
    return pages


def _texts_spec(slug, title, author, wiki_intro=False, lost=(), groups=False):
    """tools/fetch_texts.py 抓取的各书：页表读自 sources/<slug>/chapters.json，节名作页内小目录。"""
    catalog = _catalog_json((ROOT / f"sources/{slug}/chapters.json"))
    return {
        "title": title, "author": author, "prose": True, "home_intro_own": True,
        "strict_pairs": True, "side_toc": True, "skip_lead_toc": groups,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "sub_labels": {ch["slug"]: [sec["title"] for sec in ch["sections"]] for ch in catalog},
        "pages": _grouped_pages(slug, catalog) if groups else (sorted([(ch["slug"], ch["title"]) for ch in catalog] + list(lost), key=lambda x: x[0]) if lost else [(ch["slug"], ch["title"]) for ch in catalog]),
        "lost_slugs": [sl for sl, _t in lost],
        "index_footer": "",
        "single_page": len(catalog) == 1,
    }


def _orig_spec(slug, title, author):
    """tools/prepare_orig.py 生成的只录原文的大书：页表与分组读自 sources/<slug>/pages.json，节名作页内小目录。"""
    pages_ = json.loads((ROOT / f"sources/{slug}/pages.json").read_text(encoding="utf8"))
    catalog = _catalog_json((ROOT / f"sources/{slug}/chapters.json"))
    pages, last = [], None
    for sl, tt, grp in pages_:
        if grp and grp != last:
            pages.append((None, grp))
        last = grp
        pages.append((sl, tt))
    return {
        "title": title, "author": author, "prose": True, "home_intro_own": True,
        "no_tip": True, "original_only": True, "ed_notes": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "", "original_footer": "未据影印本逐字校勘。",
        "sub_labels": {ch["slug"]: [sec["title"] for sec in ch["sections"]] for ch in catalog},
        "pages": pages, "index_footer": "", "single_page": sum(1 for p in pages if p[0]) == 1,
    }


def _notes_spec(slug, title, author):
    """只配题解与注释、不设白话的书：页表与分组读自 sources/<slug>/pages.json（同 _orig_spec），原文里的〈…〉小注仍以小字灰色显示。"""
    spec = _texts_spec(slug, title, author, groups=True)
    spec["ed_notes"] = True
    if slug == "huayuehen":
        spec["center_poems"] = True       # 书中诗词单独成行居中
    if slug == "guwangyan":
        spec["ping_paras"] = json.loads((ROOT / "sources/guwangyan/ping.json").read_text(encoding="utf8"))      # 各回开头的卷评段数
    return spec


def _wudaishipinghua_spec():
    """新编五代史平话：梁史、汉史的下卷已佚，目录里保留条目（标“亡”）。"""
    spec = _notes_spec("wudaishipinghua", "新编五代史平话", "［宋］佚名")
    pages = []
    for sl, tt in spec["pages"]:
        pages.append((sl, tt))
        if tt == "梁史平话卷上":
            pages.append(("lost1", "梁史平话卷下"))
        elif tt == "汉史平话卷上":
            pages.append(("lost2", "汉史平话卷下"))
    spec["pages"] = pages
    spec["lost_slugs"] = ["lost1", "lost2"]
    return spec


def _liushizhongqu_spec():
    """六十种曲：每剧一页，页内以出（折）为节；缺原文的剧目保留目录条目（标“阙”）。"""
    spec = _orig_spec("liushizhongqu", "六十种曲", "［明］毛晋 辑")
    spec["original_only"] = False      # 已配题解与注释（不设白话）
    spec["no_tip"] = True
    spec["strict_pairs"] = True
    # 《紫钗记》（p17）的汤显祖序文言较深，另配逐句白话（悬浮显示）；其余各剧只配题解与注释
    spec["page_options"] = {"p17": {"no_tip": False, "footer": "序的白话译文、全页的注释与题解为编者自撰，仅供辅助阅读，以原文为准。"}}
    missing = json.loads((ROOT / "sources/liushizhongqu/missing.json").read_text(encoding="utf8"))
    total = len(spec["pages"]) - len({g for g in (p[1] for p in spec["pages"] if p[0] is None)})
    spec["missing_slugs"] = missing
    spec["index_footer"] = f"目录据维基文库，共{total}种，已收{total - len(missing)}种原文；其余{len(missing)}种，维基文库无页面，ctext 上的版本是无法辨读的机器识别乱码，故不收，仅保留目录条目。"
    return spec


def _lunheng_spec():
    catalog = _catalog_json((ROOT / "sources/lunheng/chapters.json"))

    def page_title(ch):
        names = [re.sub(r"篇第.+$", "", sec["title"]) for sec in ch["sections"]]
        return f'{ch["title"]}·{"、".join(names)}'

    return {
        "title": "论衡", "author": "［东汉］王充", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "pages": [(ch["slug"], page_title(ch)) for ch in catalog],
        "index_footer": "",
    }


def _yutai_spec():
    catalog = _catalog_json((ROOT / "sources/yutai/chapters.json"))

    def page_title(ch):
        if ch["slug"] == "xu":
            return "序"
        names = []
        for sec in ch["sections"]:
            if sec["author"] != "无名氏" and sec["author"] not in names:
                names.append(sec["author"])
            if len(names) >= 3:
                break
        return ch["title"] + ("·" + "、".join(names) + "等" if names else "")

    sub_labels = {}
    for ch in catalog:
        authors = {sec["author"] for sec in ch["sections"]}
        labels = []
        for sec in ch["sections"]:
            label = sec["title"]
            if len(authors) > 1 and sec["author"] and sec["author"] != "无名氏" and sec["author"] not in label:
                label += f"（{sec['author']}）"
            labels.append(label)
        sub_labels[ch["slug"]] = labels
    return {
        "sub_labels": sub_labels,
        "title": "玉台新咏", "author": "［陈］徐陵编", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "pages": [(ch["slug"], page_title(ch)) for ch in catalog],
        "index_footer": "原文取自维基文库各诗单页；底本中不带标点的诗，标点（“，。”）为整理者按联所加，文字未改。",
    }


def _yuefu_spec():
    base = ROOT / "sources/yuefu"
    catalog = _catalog_json((base / "chapters.json"))
    progress_path = base / "progress.json"
    done = set(json.loads(progress_path.read_text(encoding="utf8"))["complete"]) if progress_path.exists() else set()
    sub_labels, pages, last_cat = {}, [], None
    for ch in catalog:
        if ch["slug"] not in done:
            continue
        if ch["name"][:4] != last_cat:     # 十二大类各加一行标题
            last_cat = ch["name"][:4]
            pages.append((None, last_cat))
        pages.append((ch["slug"], f'{ch["title"]}·{ch["name"]}'))
        labels, base_title = [], ""
        for sec in ch["sections"]:
            t = re.sub(r"\s*\(([^)]*)\)", r"（\1）", sec["title"])
            if t.startswith("同前"):
                t = base_title + t[2:]
            else:
                base_title = re.sub(r"[一二三四五六七八九十百]+首$", "", re.sub(r"[（〈(].*$", "", t)) or t
            if sec["parent"]:
                t = f'{re.sub(r"[一二三四五六七八九十百]+首$", "", sec["parent"])}·{t}'
            labels.append(t)
        sub_labels[ch["slug"]] = labels
    return {
        "sub_labels": sub_labels,
        "title": "乐府诗集", "author": "［北宋］郭茂倩编", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "pages": pages,
        "index_footer": ("全书一百卷全部整理" if len(done) == 100 else f"全书一百卷，已整理 {len(done)} 卷") + "：每节配题解，正文逐句白话与注释。原文取自维基文库；“〈…〉”为底本自带的小注（如“一解”），诗题后的作者署名保持底本原样。",
    }


def _renjiancihua_spec():
    data = _catalog_json((ROOT / "sources/renjiancihua/chapters.json"))
    pages = [(p["slug"], p["title"]) for p in data["pages"]]
    footer = "原文与注释均取自维基文库《人间词话》汇本：注释即原页面所附的①②…条目（引词、人名等），整理者未作增补。"
    return {
        "title": "人间词话", "author": "［近代］王国维", "unit": "则", "prose": True, "no_tip": True, "source_markers": True,
        "side_toc": True, "side_toc_always": True, "no_count": True, "wide_index": True,
        "home_intro_own": True, "omit_source_credit": True,
        "reading_hint": "",
        "pages": pages,
        "page_options": {slug: {"footer": footer} for slug, _ in pages},
        "index_footer": f"共 {sum(len(p['sections']) for p in data['pages'])} 则：卷上已刊部分、卷下未刊部分及删稿、附录补遗。正文与注释均取自维基文库汇本，注释照录原页面，不另编撰。",
    }


def _lvshichunqiu_spec():
    base = ROOT / "sources/lvshichunqiu"
    catalog = _catalog_json((base / "chapters.json"))
    pages = [(p["slug"], p["title"]) for p in catalog]
    return {
        "title": "吕氏春秋", "author": "［战国］吕不韦门客编撰", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True,
        "omit_source_credit": True, "reading_hint": "",
        "pages": [(None, "十二纪"), *pages[:12], (None, "八览"), *pages[12:20], (None, "六论"), *pages[20:]],
        "index_footer": "",
    }


def _yili_spec():
    catalog = _catalog_json((ROOT / "sources/yili/chapters.json"))
    progress_path = ROOT / "sources/yili/progress.json"
    progress = json.loads(progress_path.read_text(encoding="utf8")) if progress_path.exists() else []
    complete = len(progress) == len(catalog) and all(p["annotated"] == p["paragraphs"] for p in progress)
    return {
        "title": "仪礼", "author": "［先秦］佚名", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "side_toc": True,
        "side_toc_always": True, "no_count": True, "wide_index": True, "unit": "篇",
        "pages": [(p["slug"], p["title"]) for p in catalog],
        "page_sources": {p["slug"]: {"url": p["url"], "revision": p["revision"]} for p in catalog},
        "index_footer": "十七篇全部注译完成。" if complete else "底本十七篇；白话与注释陆续整理。",
    }


def _xinlun_spec():
    catalog = json.loads((ROOT / "sources/xinlun/catalog.json").read_text(encoding="utf8"))
    pages = [("xu", "自序"), *((p["slug"], p["title"]) for p in catalog), ("appendix", "附录")]
    return {"title": "新论", "author": "［东汉］桓谭", "prose": True,
            "strict_pairs": True, "side_toc": True, "home_intro_own": True,
            "no_count": True, "wide_index": True, "pages": pages,
            "page_sources": {p["slug"]: {k: p[k] for k in ("url", "revision")} for p in catalog},
            "reading_hint": "", "index_footer": "", "omit_source_credit": True,
            "page_options": {slug: {"footer": ""} for slug, _ in pages}}


def _guoyu_spec():
    catalog = json.loads((ROOT / "sources/guoyu/catalog.json").read_text(encoding="utf8"))
    pages = [(p["slug"], p["title"]) for p in catalog]
    return {"title": "国语", "author": "［先秦］旧题左丘明", "prose": True,
            "strict_pairs": True, "side_toc": True, "home_intro_own": True,
            "no_count": True, "wide_index": True, "pages": pages,
            "page_sources": {p["slug"]: {k: p[k] for k in ("url", "revision")} for p in catalog},
            "reading_hint": "", "index_footer": "",
            "page_options": {slug: {"footer": ""} for slug, _ in pages}}


def _zhouli_spec():
    catalog = json.loads((ROOT / "sources/zhouli/catalog.json").read_text(encoding="utf8"))
    return {
        "title": "周礼", "author": "［古籍］撰人未详", "prose": True,
        "strict_pairs": True, "home_intro_own": True, "visible_intro_credit": True,
        "no_count": True, "wide_index": True, "unit": "篇",
        "pages": [(p["slug"], p["title"]) for p in catalog],
        "page_sources": {p["slug"]: {"url": p["url"], "revision": p["revision"]} for p in catalog},
        "reading_hint": "", "index_footer": "",
        "page_options": {p["slug"]: {"footer": "底本字形与阙文标记照录。"} for p in catalog},
    }


def _mozi_spec():
    witness = json.loads((ROOT / "sources/mozi/wikisource.json").read_text(encoding="utf8"))
    pages, page_options, page_sources = [], {}, {}
    missing = set()
    volume = 0
    annotated = available = 0
    for p in witness["pages"]:
        slug = p["slug"]
        if p["volume"] != volume:
            volume = p["volume"]
            pages.append((None, "卷" + cn(volume)))
        pages.append((slug, p["title"]))
        if p["missing"]:
            missing.add(slug)
            continue
        files = sorted((_src("mozi") / slug).glob("*.txt"))
        originals = [line for f in files for line in f.read_text(encoding="utf8").splitlines()
                     if line.startswith("原：")]
        available += bool(originals)
        translated = bool(originals) and all("||" in line for line in originals)
        annotated += translated
        page_options[slug] = {"no_tip": not translated}
        if not translated:
            page_options[slug].update(
                reading_hint="本篇可读原文，逐句白话与注释待整理。",
                footer="保留电子底本字形及缺字标记；尚未据影印本逐字校勘。")
        page_sources[slug] = {"url": witness["url"] + "#" + p["anchor"],
                              "revision": witness["revision"]}
    return {"title": "墨子", "author": "［先秦］墨翟及墨家后学",
            "unit": "篇", "prose": True, "strict_pairs": True, "side_toc": True,
            "home_intro_own": True, "visible_intro_credit": True, "missing_slugs": missing,
            "pages": pages, "page_options": page_options, "page_sources": page_sources,
            "index_footer": f"现存53篇，已收原文 {available}/53 篇，已完成逐句注译 {annotated}/53 篇；维基文库目录所标阙篇单列。"}


def _hanfeizi_spec():
    catalog = json.loads((ROOT / "sources/hanfeizi/catalog.json").read_text(encoding="utf8"))
    pages, sources, options = [], {}, {}
    translated = 0
    volume = 0
    for chapter in catalog:
        if chapter["volume"] != volume:
            volume = chapter["volume"]
            pages.append((None, "卷" + cn(volume)))
        slug = chapter["slug"]
        pages.append((slug, chapter["title"]))
        files = sorted((_src("hanfeizi") / slug).glob("*.txt"))
        chunks = [line for f in files for line in f.read_text(encoding="utf8").splitlines()
                  if line.startswith("原：")]
        count = sum(bool(line.partition("||")[2].strip()) for line in chunks)
        if chunks and count == len(chunks):
            translated += 1
        if count:
            options[slug] = {
                "no_tip": False,
                "reading_hint": "",
                "footer": "白话译文为编者自撰，仅供辅助阅读。",
            }
        sources[slug] = {"url": "https://www.gutenberg.org/ebooks/24049", "label": "古登堡计划"}
    return {"title": "韩非子", "author": "［战国］韩非（旧题）",
            "prose": True, "no_tip": True, "original_only": True, "home_intro_own": True,
            "no_count": True, "side_toc": True, "strict_pairs": True, "page_options": options, "pages": pages, "page_sources": sources,
            "reading_hint": "",
            "original_footer": "未据影印本逐字校勘。",
            "index_footer": f"全书二十卷、五十五篇，均可阅读原文；已完成白话 {translated}/55 篇。"}


# 目录里每一页本身就是一篇独立作品（选集）：页条目是作品名，不加圆圈；其下的小目录才分一级（实心圆）、二级（空心圆）
BOOK_PAGES = {"classic_list"}

POETRY = {
    "hanfeizi": _hanfeizi_spec(),
    "mozi": _mozi_spec(),
    "zhouli": _zhouli_spec(),
    "guoyu": _guoyu_spec(),
    "xinlun": _xinlun_spec(),
    "yili": _yili_spec(),
    "luoyangjialanji": _luoyangjialanji_spec(),
    "lvshichunqiu": _lvshichunqiu_spec(),
    "fangyan": _fangyan_spec(),
    "wenxuan": _wenxuan_spec(),
    "lunheng": _lunheng_spec(),
    "yutai": _yutai_spec(),
    "yuefu": _yuefu_spec(),
    "dongpozhilin": _dongpozhilin_spec(),
    "changliwenchao": _changliwenchao_spec(),
    "shipin": _texts_spec("shipin", "诗品", "［南朝梁］钟嵘"),
    "dabanruojing": _orig_spec("dabanruojing", "大般若波罗蜜多经", "［唐］玄奘译"),
    "jingangjing": _texts_spec("jingangjing", "金刚般若波罗蜜经", "［姚秦］鸠摩罗什译"),
    "xinjing": _texts_spec("xinjing", "般若波罗蜜多心经", "［唐］玄奘译"),
    "liuzutanjing": _texts_spec("liuzutanjing", "六祖坛经", "［唐］惠能说，法海等集；［元］宗宝编"),
    "zhaozhouyulu": _texts_spec("zhaozhouyulu", "赵州和尚语录", "［唐］从谂说，文远记录"),
    "wuliangshoujing": _texts_spec("wuliangshoujing", "佛说无量寿经", "［曹魏］康僧铠译"),
    "amituojing": _texts_spec("amituojing", "佛说阿弥陀经", "［后秦］鸠摩罗什译"),
    "ershisishipin": _texts_spec("ershisishipin", "二十四诗品", "［唐］司空图"),
    "baixiangcipu": _texts_spec("baixiangcipu", "白香词谱", "［清］舒梦兰选"),
    "gongsunlongzi": _texts_spec("gongsunlongzi", "公孙龙子", "［战国］公孙龙"),
    "liaofansixun": {**_texts_spec("liaofansixun", "了凡四训", "［明］袁了凡"), "skip_lead_toc": True},     # 篇首一节与篇名同名，不在子目录里重复
    "qijing": _texts_spec("qijing", "棋经十三篇", "［宋］佚名"),
    "zhuzijiaxun": _texts_spec("zhuzijiaxun", "朱子家训", "［清］朱柏庐"),
    "weilu": _texts_spec("weilu", "围炉夜话", "［清］王永彬"),
    "caigentan": _texts_spec("caigentan", "菜根谭", "［明］洪应明"),
    "fusheng": _texts_spec("fusheng", "浮生六记", "［清］沈复"),
    "zengguang": _texts_spec("zengguang", "增广贤文", "佚名"),
    "yanshi": _texts_spec("yanshi", "颜氏家训", "［北齐］颜之推"),
    "sunzi": _texts_spec("sunzi", "孙子兵法", "［春秋］孙武"),
    "sunbin": _texts_spec("sunbin", "孙膑兵法", "［战国］孙膑"),
    "fansheng": _texts_spec("fansheng", "西湖老人繁胜录", "［南宋］西湖老人"),
    "yinwenzi": _texts_spec("yinwenzi", "尹文子", "［战国］尹文"),
    "shenbuhai": _texts_spec("shenbuhai", "申子", "［战国］申不害"),
    "shendao": _texts_spec("shendao", "慎子", "［战国］慎到"),
    "huafanglu": _texts_spec("huafanglu", "扬州画舫录", "［清］李斗"),
    "taoan": _texts_spec("taoan", "陶庵梦忆", "［明］张岱"),
    "dijing": _texts_spec("dijing", "帝京景物略", "［明］刘侗、于奕正"),
    "ducheng": _texts_spec("ducheng", "都城纪胜", "［南宋］耐得翁"),
    "mengliang": _texts_spec("mengliang", "梦粱录", "［南宋］吴自牧"),
    "xuxiake": _texts_spec("xuxiake", "徐霞客游记", "［明］徐弘祖"),
    "shanhaijing": _texts_spec("shanhaijing", "山海经", "佚名"),
    "jinbenzhushu": _texts_spec("jinbenzhushu", "今本竹书纪年", "佚名"),
    "mutianzi": _texts_spec("mutianzi", "穆天子传", "佚名"),
    "yandanzi": _texts_spec("yandanzi", "燕丹子", "佚名"),
    "diwangshiji": _texts_spec("diwangshiji", "帝王世纪", "［西晋］皇甫谧"),
    "wenxindiaolong": _texts_spec("wenxindiaolong", "文心雕龙", "［南朝梁］刘勰"),
    "guanzi": _texts_spec("guanzi", "管子", "［春秋］管仲（旧题）", lost=[('p21', '王言第二十一'), ('p25', '谋失第二十五'), ('p34', '正言第三十四'), ('p60', '言昭第六十'), ('p61', '修身第六十一'), ('p62', '问霸第六十二'), ('p63', '牧民解第六十三'), ('p70', '问乘马第七十'), ('p82', '轻重丙第八十二'), ('p86', '轻重庚第八十六')]),
    "liexianzhuan": _texts_spec("liexianzhuan", "列仙传", "［汉］刘向（旧题）"),
    "xijingzaji": _texts_spec("xijingzaji", "西京杂记", "［东晋］葛洪（旧题）"),
    "soushenji": _texts_spec("soushenji", "搜神记", "［东晋］干宝"),
    "xuanguailu": _texts_spec("xuanguailu", "玄怪录", "［唐］牛僧孺"),
    "xuxuanguailu": _texts_spec("xuxuanguailu", "续玄怪录", "［唐］李复言"),
    "yeyuqiudenglu": _texts_spec("yeyuqiudenglu", "夜雨秋灯录", "［清］宣鼎"),
    "lihongzhangzhuan": _texts_spec("lihongzhangzhuan", "李鸿章传", "［清］梁启超"),
    "taoyuanmingji": _texts_spec("taoyuanmingji", "陶渊明集", "［东晋］陶渊明"),
    "xibaoxuan": _texts_spec("xibaoxuan", "惜抱轩文集", "［清］姚鼐"),
    "guwenciliezuan": dict(_texts_spec("guwenciliezuan", "古文辞类纂", "［清］姚鼐"), sub_single=True,
                           index_footer="原文以维基文库为主，维基文库尚缺的篇目取自中国哲学书电子化计划（字符识别本，未校对）；各篇节名后括号注明作者。"),
    "liuchaowenjie": dict(_texts_spec("liuchaowenjie", "六朝文絜", "［清］许梿"), sub_single=True),
    "suiyuanshihua": _texts_spec("suiyuanshihua", "随园诗话", "［清］袁枚"),
    "oubeishihua": _texts_spec("oubeishihua", "瓯北诗话", "［清］赵翼"),
    "yinshuici": _notes_spec("yinshuici", "饮水词", "［清］纳兰性德"),
    "bowuzhi": _texts_spec("bowuzhi", "博物志", "［晋］张华（旧题）"),
    "shenxianzhuan": _texts_spec("shenxianzhuan", "神仙传", "［晋］葛洪"),
    "soushenhouji": _texts_spec("soushenhouji", "搜神后记", "［东晋］陶潜（旧题）"),
    "yulizi": _texts_spec("yulizi", "郁离子", "［明］刘基"),
    "xiaolinguangji": _texts_spec("xiaolinguangji", "笑林广记", "［清］游戏主人"),
    "yunlinyishi": _texts_spec("yunlinyishi", "云林遗事", "［明］顾元庆"),
    "wutongyu": _texts_spec("wutongyu", "梧桐雨", "［元］白朴"),
    "hangongqiu": _texts_spec("hangongqiu", "汉宫秋", "［元］马致远"),
    "jianfubei": _texts_spec("jianfubei", "荐福碑", "［元］马致远"),
    "qingshanlei": _texts_spec("qingshanlei", "青衫泪", "［元］马致远"),
    "wangcandenglou": _texts_spec("wangcandenglou", "王粲登楼", "［元］郑光祖"),
    "likuifujing": _texts_spec("likuifujing", "李逵负荆", "［元］康进之"),
    "kanqiannu": _texts_spec("kanqiannu", "看钱奴", "［元］郑廷玉"),
    "qiuhuxiqi": _texts_spec("qiuhuxiqi", "秋胡戏妻", "［元］石君宝"),
    "chenzhoudimi": _texts_spec("chenzhoudimi", "陈州粜米", "佚名"),
    "fengshenyanyi": _notes_spec("fengshenyanyi", "封神演义", "［明］许仲琳（旧题）"),
    "dongzhoulieguozhi": _notes_spec("dongzhoulieguozhi", "东周列国志", "［明］冯梦龙 原著，［清］蔡元放 改撰"),
    "suitangyanyi": _orig_spec("suitangyanyi", "隋唐演义", "［清］褚人获"),
    "yingliezhuan": _orig_spec("yingliezhuan", "英烈传", "［明］佚名"),
    "yangjiafu": _orig_spec("yangjiafu", "杨家府演义", "［明］佚名"),
    "xiyangji": _orig_spec("xiyangji", "三宝太监西洋记通俗演义", "［明］罗懋登"),
    "beisongzhizhuan": {**_orig_spec("beisongzhizhuan", "北宋志传", "［明］熊大木（旧题）"), "original_footer": "原文取自中国哲学书电子化计划，为未经校对的电子本，偶有错字，未据影印本逐字校勘。"},
    "canxuanwudaishi": _orig_spec("canxuanwudaishi", "残唐五代史演义传", "［明］罗贯中（旧题）"),
    "chanzhenyishi": {**_orig_spec("chanzhenyishi", "禅真逸史", "［明］清溪道人"), "center_poems": True},
    "jiandengxinhua": _notes_spec("jiandengxinhua", "剪灯新话", "［明］瞿佑"),
    "jiandengyuhua": _notes_spec("jiandengyuhua", "剪灯余话", "［明］李昌祺"),
    "qingpingshantang": dict(_orig_spec("qingpingshantang", "清平山堂话本", "［明］洪楩 辑"), original_only=False),
    "guosetianxiang": dict(_orig_spec("guosetianxiang", "国色天香", "［明］吴敬所编"), original_only=False, no_tip=False, strict_pairs=True),
    "youxianku": dict(_orig_spec("youxianku", "游仙窟", "［唐］张鷟"), original_only=False, no_tip=False, strict_pairs=True),      # 原文页 + 叠加逐句白话（sources/youxianku/gloss/）与注释
    "huanxiyuanjia": dict(_orig_spec("huanxiyuanjia", "欢喜冤家", "［明］西湖渔隐主人"), original_only=False),
    "dongyouji": dict(_orig_spec("dongyouji", "东游记", "［明］吴元泰"), original_only=False),
    "taowuxianping": dict(_orig_spec("taowuxianping", "梼杌闲评", "［明］佚名"), original_only=False),
    "dongduji": dict(_orig_spec("dongduji", "东度记", "［明］方汝浩"), original_only=False, strict_pairs=True,
                     page_options={f: {"no_tip": False, "footer": "白话译文为编者自撰，仅供辅助阅读，以原文为准。"} for f in ("f01", "f02", "f03")}),
    "xiaodehao1": dict(_orig_spec("xiaodehao1", "笑得好初集", "［清］石成金"), original_only=False),
    "xiaodehao2": dict(_orig_spec("xiaodehao2", "笑得好二集", "［清］石成金"), original_only=False),
    "xiaodehao1w": dict(_orig_spec("xiaodehao1w", "笑得好初集·网传版本", "［清］石成金（网传本）"), original_only=False),
    "xiaodehao2w": dict(_orig_spec("xiaodehao2w", "笑得好二集·网传版本", "［清］石成金（网传本）"), original_only=False),
    "xiaozan": dict(_orig_spec("xiaozan", "笑赞", "［明］赵南星"), original_only=False),      # 原文页 + 叠加题解与注释（sources/<书>/notes/）
    "shidiantou": _orig_spec("shidiantou", "石点头", "［明］天然痴叟"),
    "gelianhuaying": _orig_spec("gelianhuaying", "隔帘花影", "［清］佚名"),
    "yanyibian": _orig_spec("yanyibian", "艳异编", "［明］息庵居士（旧题王世贞）"),
    "yanyibianxuji": _orig_spec("yanyibianxuji", "艳异编续集", "［明］息庵居士（旧题王世贞）"),
    "yulouchun": _orig_spec("yulouchun", "玉楼春", "［清］白云道人"),
    "huifanglu": _orig_spec("huifanglu", "绘芳录", "［清］西泠野樵"),
    "xindang": {**_orig_spec("xindang", "新党升官发财记", "［清］佚名"), "omit_source_credit": True, "original_footer": "原文据《中国近代谴责小说文库》（中国文史出版社，2001）扫描识别，未逐字校勘。"},
    "wuchinu": _orig_spec("wuchinu", "无耻奴", "［清］苏同"),
    "buhongloumeng": _orig_spec("buhongloumeng", "补红楼梦", "［清］嫏嬛山樵"),
    "qilouchongmeng": {**_orig_spec("qilouchongmeng", "绮楼重梦", "［清］兰皋居士"), "original_footer": "原文取自开放文学网站，未据影印本逐字校勘。"},
    "xihuerji": _orig_spec("xihuerji", "西湖二集", "［明］周楫"),
    "xingshiyan": {**_orig_spec("xingshiyan", "型世言", "［明］陆人龙"), "original_footer": "原文取自中国哲学书电子化计划，为未经校对的电子本，偶有错字，未据影印本逐字校勘。"},
    "qingshi": _notes_spec("qingshi", "情史", "［明］冯梦龙"),
    "gujintangai": dict(_notes_spec("gujintangai", "古今笑", "［明］冯梦龙"),
                        index_footer="正文取自维基文库《古今谭槩》各部；序文取自维基文库《古今笑》，维基文库对两者是否为不同版本尚存疑。"),
    "jiaohongji": _notes_spec("jiaohongji", "娇红记", "［明］孟称舜"),
    "yujiaoli": _notes_spec("yujiaoli", "玉娇梨", "［清］荻岸散人"),
    "pingshanlengyan": _notes_spec("pingshanlengyan", "平山冷燕", "［清］荻岸山人"),
    "haoqiuzhuan": _notes_spec("haoqiuzhuan", "好逑传", "［清］名教中人"),
    "shenghuameng": _notes_spec("shenghuameng", "生花梦", "［清］娥川主人"),
    "wenmingxiaoshi": _notes_spec("wenmingxiaoshi", "文明小史", "［清］李宝嘉"),
    "huodiyu": _notes_spec("huodiyu", "活地狱", "［清］李宝嘉"),
    "zhongguoxianzaiji": _notes_spec("zhongguoxianzaiji", "中国现在记", "［清］李宝嘉"),
    "jinshinianguaixianzhuang": _notes_spec("jinshinianguaixianzhuang", "近十年之怪现状", "［清］吴趼人"),
    "huanhai": _notes_spec("huanhai", "宦海", "［清］张春帆"),
    "yunyuyuan": _notes_spec("yunyuyuan", "陨玉怨", "［民国］李定夷"),
    "xuehongleishi": _notes_spec("xuehongleishi", "雪鸿泪史", "［民国］徐枕亚"),
    "leizhuyuan": _notes_spec("leizhuyuan", "泪珠缘", "［清］陈蝶仙"),
    "xujiuweigui": _notes_spec("xujiuweigui", "九尾龟续集", "［民国］张春帆"),
    "yulihun": _notes_spec("yulihun", "玉梨魂", "［民国］徐枕亚"),
    "hutushijie": _notes_spec("hutushijie", "糊涂世界", "［清］茧叟"),
    "zhandiyinghualu": _notes_spec("zhandiyinghualu", "战地莺花录", "［民国］李涵秋"),
    "xuhaishangfanhuameng": _notes_spec("xuhaishangfanhuameng", "续海上繁华梦", "［清］孙家振"),
    "haishangfanhuameng": _notes_spec("haishangfanhuameng", "海上繁华梦", "［清］孙家振"),
    "shiweigui": _notes_spec("shiweigui", "十尾龟", "［清］陆士谔"),
    "nieyuanjing": _notes_spec("nieyuanjing", "孽冤镜", "［民国］吴双热"),
    "xinshitouji": _notes_spec("xinshitouji", "新石头记", "［清］吴趼人"),
    "zhenzhubo": _notes_spec("zhenzhubo", "珍珠舶", "［清］鸳湖烟水散人"),
    "huanhaishengchenlu": _notes_spec("huanhaishengchenlu", "宦海升沉录", "［清］黄世仲"),
    "damabian": _notes_spec("damabian", "大马扁", "［清］黄世仲"),
    "taixianmangao": _notes_spec("taixianmangao", "太仙漫稿", "［清］韩邦庆"),
    "wudaishipinghua": _wudaishipinghua_spec(),
    "xingshiyinyuan": _notes_spec("xingshiyinyuan", "醒世姻缘传", "［清］西周生"),
    "qiludeng": _texts_spec("qiludeng", "歧路灯", "［清］李绿园", groups=True),
    "lvyexianzong": _orig_spec("lvyexianzong", "绿野仙踪", "［清］李百川"),
    "guwangyan": _notes_spec("guwangyan", "姑妄言", "［清］曹去晶"),
    "zibuyu": dict(_orig_spec("zibuyu", "子不语", "［清］袁枚"), original_only=False, no_tip=False, strict_pairs=True),      # 原文页 + 叠加逐句白话（sources/zibuyu/gloss/）
    "xuzibuyu": dict(_orig_spec("xuzibuyu", "续子不语", "［清］袁枚"), original_only=False, no_tip=False, strict_pairs=True),      # 同上（sources/xuzibuyu/gloss/）
    "sanxiawuyi": _notes_spec("sanxiawuyi", "三侠五义", "［清］石玉昆"),
    "xiaowuyi": _orig_spec("xiaowuyi", "小五义", "［清］石玉昆"),
    "shigongan": _orig_spec("shigongan", "施公案", "［清］佚名"),
    "ernvyingxiongzhuan": _orig_spec("ernvyingxiongzhuan", "儿女英雄传", "［清］文康"),
    "pinhuabaojian": _orig_spec("pinhuabaojian", "品花宝鉴", "［清］陈森"),
    "huayuehen": _notes_spec("huayuehen", "花月痕", "［清］魏秀仁"),
    "haishanghualiezhuan": _texts_spec("haishanghualiezhuan", "海上花列传", "［清］韩邦庆", groups=True),
    "liushizhongqu": _liushizhongqu_spec(),
    "xingmingguizhi": _texts_spec("xingmingguizhi", "性命圭旨", "［明］尹真人（旧题）"),
    "canglangshihua": _texts_spec("canglangshihua", "沧浪诗话", "［南宋］严羽"),
    "baiyuzhaicihua": _texts_spec("baiyuzhaicihua", "白雨斋词话", "［清］陈廷焯"),
    "qiminyaoshu": _texts_spec("qiminyaoshu", "齐民要术", "［北魏］贾思勰"),
    "wulinjiushi": _texts_spec("wulinjiushi", "武林旧事", "［南宋］周密"),
    "wenshitongyi": _texts_spec("wenshitongyi", "文史通义", "［清］章学诚"),
    "kunxuejiwen": _texts_spec("kunxuejiwen", "困学纪闻", "［南宋］王应麟"),
    "yingzaofashi": _orig_spec("yingzaofashi", "营造法式", "［宋］李诫"),
    "wulixiaoshi": _texts_spec("wulixiaoshi", "物理小识", "［明］方以智"),
    "changwuzhi": _texts_spec("changwuzhi", "长物志", "［明］文震亨"),
    "yuanye": _texts_spec("yuanye", "园冶", "［明］计成"),
    "zhenguanzhengyao": _texts_spec("zhenguanzhengyao", "贞观政要", "［唐］吴兢"),
    "tiangongkaiwu": {**_texts_spec("tiangongkaiwu", "天工开物", "［明］宋应星"), "skip_lead_toc": True},     # 篇首引言不在子目录里重复篇名
    "shuijingzhu": _orig_spec("shuijingzhu", "水经注", "［北魏］郦道元"),
    "taipingguangji": _orig_spec("taipingguangji", "太平广记", "［北宋］李昉等"),
    "houhanshu": _texts_spec("houhanshu", "后汉书", "［南朝宋］范晔", groups=True),
    "hanshu": _texts_spec("hanshu", "汉书", "［东汉］班固", groups=True),
    "sanguozhi": _texts_spec("sanguozhi", "三国志", "［西晋］陈寿", groups=True),
    "jinshu": _texts_spec("jinshu", "晋书", "［唐］房玄龄等", groups=True),
    "shiliuguochunqiu": _texts_spec("shiliuguochunqiu", "十六国春秋", "［北魏］崔鸿（旧题）"),
    "nanshi": _texts_spec("nanshi", "南史", "［唐］李延寿", groups=True),
    "beishi": _texts_spec("beishi", "北史", "［唐］李延寿", groups=True),
    "suishu": _orig_spec("suishu", "隋书", "［唐］魏徵等"),
    "songshu": _orig_spec("songshu", "宋书", "［南朝梁］沈约"),
    "nanqishu": _orig_spec("nanqishu", "南齐书", "［南朝梁］萧子显"),
    "liangshu": _orig_spec("liangshu", "梁书", "［唐］姚思廉"),
    "chenshu": _orig_spec("chenshu", "陈书", "［唐］姚思廉"),
    "weishu": _orig_spec("weishu", "魏书", "［北齐］魏收"),
    "beiqishu": _orig_spec("beiqishu", "北齐书", "［唐］李百药"),
    "zhoushu": _orig_spec("zhoushu", "周书", "［唐］令狐德棻等"),
    "jiutangshu": _orig_spec("jiutangshu", "旧唐书", "［后晋］刘昫等"),
    "xintangshu": _orig_spec("xintangshu", "新唐书", "［北宋］欧阳修、宋祁等"),
    "jiuwudaishi": _orig_spec("jiuwudaishi", "旧五代史", "［北宋］薛居正等"),
    "xinwudaishi": _orig_spec("xinwudaishi", "新五代史", "［北宋］欧阳修"),
    "liaoshi": _orig_spec("liaoshi", "辽史", "［元］脱脱等"),
    "songshi": _orig_spec("songshi", "宋史", "［元］脱脱等"),
    "jinshi": _orig_spec("jinshi", "金史", "［元］脱脱等"),
    "yuanshi": _orig_spec("yuanshi", "元史", "［明］宋濂等"),
    "mingshi": _orig_spec("mingshi", "明史", "［清］张廷玉等"),
    "quantangwen": _orig_spec("quantangwen", "全唐文", "［清］董诰等"),
    "tongdian": _orig_spec("tongdian", "通典", "［唐］杜佑"),
    "wenxiantongkao": _orig_spec("wenxiantongkao", "文献通考", "［元］马端临"),
    "ershierzhaji": _texts_spec("ershierzhaji", "廿二史劄记", "［清］赵翼"),
    "dutongjianlun": _texts_spec("dutongjianlun", "读通鉴论", "［明］王夫之", groups=True),
    "rizhilu": _texts_spec("rizhilu", "日知录", "［明］顾炎武", groups=True),
    "yuejueshu": _texts_spec("yuejueshu", "越绝书", "［东汉］袁康、吴平（旧题）"),
    "chunqiufanlu": _texts_spec("chunqiufanlu", "春秋繁露", "［西汉］董仲舒"),
    "wuyuechunqiu": _texts_spec("wuyuechunqiu", "吴越春秋", "［东汉］赵晔"),
    "youyangzazu": _texts_spec("youyangzazu", "酉阳杂俎", "［唐］段成式"),
    "renjiancihua": _renjiancihua_spec(),
    "dadailiji": _dadailiji_spec(),
    "xuanzhenzi": _xuanzhenzi_spec(),
    "dengxizi": _dengxizi_spec(),
    "zhanguoce": _zhanguoce_grouped_spec(),
    "zengguofan": _zengguofan_spec(),
    "classic_list": _classics_spec(),
    "jiayou": _jiayou_spec(),
    "mengxi": _mengxi_spec(),
    "zhenglun-changyan": _zhenglun_changyan_spec(),
    **{slug: _four_classics_spec(slug) for slug in ("xixiangji", "xiyouji", "shuihuzhuan", "sanguoyanyi", "roupotuan")},
    "zuozhuan": _zuozhuan_spec(),
    "zizhitongjian": _zizhitongjian_spec(),
    "guanhanqing": _works_spec("guanhanqing", "关汉卿杂剧", "［元］关汉卿", "折"),
    "zhaoshigu": _works_spec("zhaoshigu", "赵氏孤儿", "［元］纪君祥", "折"),
    "qiannulihun": _works_spec("qiannulihun", "倩女离魂", "［元］郑光祖", "折"),
    "qiangtoumashang": _works_spec("qiangtoumashang", "墙头马上", "［元］白朴", "折"),
    "linlanxiang": {**_works_spec("linlanxiang", "林兰香", "［清］随缘下士", "回"), "center_poems": True, "reading_hint": ""},
    "jinghuayuan": {**_works_spec("jinghuayuan", "镜花缘", "［清］李汝珍", "回"), "center_poems": True, "reading_hint": ""},
    "shenglvqimeng": _works_spec("shenglvqimeng", "声律启蒙", "［清］车万育", "韵", tijie=False, gloss=True),
    "yanzi": _works_spec("yanzi", "晏子春秋", "［春秋］晏婴（后人辑录）", "章", gloss=True, groups=[("内篇（卷一至卷六）", 6), ("外篇（卷七、卷八）", 2)],
                         footer="全书八卷（内篇六卷、外篇两卷）已整理：每章配逐句白话、题解与注释。"),
    "xunzi": _xunzi_spec(),
    "liji": _annotated_selection("liji", "礼记", ""),
    "shangshu": _annotated_selection("shangshu", "尚书",
                                     "整理中。目录底本为维基文库《尚书》；目前仅列已完成注译的篇目。"),
    "zhouyi": _works_spec("zhouyi", "周易", "［先秦］佚名", "节", gloss=True, groups=[("上经（乾至离，三十卦）", 30), ("下经（咸至未济，三十四卦）", 34), ("易传（系辞、说卦、序卦、杂卦）", 5)],
                          footer="六十四卦每卦一页：卦辞、爻辞与彖传、象传（乾坤另有文言传）合在一页，各节逐句白话、题解与注释；易传另列系辞上下、说卦、序卦、杂卦。彖传、象传、文言传已分别入各卦页，故不另设“彖”“大象”“小象”“文言”页。《周易》异说甚多，白话与注释据传统通行解释，分歧处注明“一说”。"),
    "lunyu": _works_spec("lunyu", "论语", "［春秋］孔子弟子及再传弟子", "章", gloss=True,
                         footer="二十篇、五百馀章全部整理：每章配逐句白话、题解与注释。"),
    "mengzi": _works_spec("mengzi", "孟子", "［战国］孟子及其弟子", "章", gloss=True,
                          footer="七篇十四卷、二百六十章全部整理：每章配逐句白话、题解与注释。"),
    "zhuangzi": _works_spec("zhuangzi", "庄子", "［战国］庄周及其后学", "段", gloss=True, groups=[("内篇（七篇）", 7), ("外篇（十五篇）", 15), ("杂篇（十一篇）", 11)],
                            footer="三十三篇全部整理：篇内按维基文库的自然段分节，每段配逐句白话、题解与注释。"),
    "yuchuxinzhi": dict(_works_spec("yuchuxinzhi", "虞初新志", "［清］张潮 辑", "篇", gloss=True,
                               footer="二十卷全部整理：序跋凡例与卷一至卷二十，每篇配逐句白话、题解与注释。原文取自维基文库；原书的张潮、友人评语随各篇保留。文中维基文库标为无法识别的字，写作“□”。"), byline_heading=True),
    "fenshu": _works_spec("fenshu", "焚书", "［明］李贽", "篇", gloss=True,
                          footer="序、卷一至卷六与增补全部整理，每篇配逐句白话、题解与注释。原文取自维基文库；文中维基文库标为无法识别的字，写作“□”。"),
    "changduanjing": _works_spec("changduanjing", "长短经", "［唐］赵蕤", "篇", gloss=True,
                                 footer="序与九卷六十四篇全部整理，每篇配逐句白话、题解与注释；原文中作者自注（〈……〉“议曰”〔……〕）一并保留并译出。原文取自维基文库。"),
    "mingrenyishi": _works_spec("mingrenyishi", "名人轶事", "［清］佚名", "则", gloss=True,
                                footer="四卷一百余则全部整理，每则配逐句白话、题解与注释。原文取自维基文库；原文中的小注（〈……〉）一并保留并译出。"),
    "datangxiyuji": _works_spec("datangxiyuji", "大唐西域记", "［唐］玄奘 译，辩机 撰", "节", gloss=True,
                                footer="序二篇与十二卷全部整理，每节配逐句白话、题解与注释；原文中的原注（〈唐言某某〉等）一并保留并译出。各节标题为维基文库整理者所加。原文取自维基文库。"),
    "sanzangzhuan": _works_spec("sanzangzhuan", "大唐大慈恩寺三藏法师传", "［唐］慧立 本，彦悰 笺", "卷", gloss=True,
                                footer="序与十卷全部整理，每卷配逐句白话、题解与注释。原文取自维基文库。"),
    "erya": _works_spec("erya", "尔雅", "［先秦］佚名", "条", gloss=True,
                        footer="十九篇全部整理：每条配逐句白话，每节有题解，并附词条注释。原文取自维基文库；郭璞注、邢昺疏等不收。"),
    "daodejing": _works_spec("daodejing", "道德经", "［春秋］老子（王弼本）", "章", gloss=True,
                             footer="依王弼本，八十一章经文全部整理，每章配逐句白话、题解与注释；王弼注与陆德明《音义》不收。"),
    "donglinghualu": _donglinghualu_spec(),
    "chuanxilu": _chuanxilu_spec(),
    "canying": _canying_spec(),
    "xiaochuang": _xiaochuang_spec(),
    "xianqing": _xianqing_spec(),
    "yuewei": _yuewei_spec(),
    "yantielun": _yantielun_spec(),
    "songlun": _songlun_spec(),
    "huainanzi": _huainanzi_spec(),
    "shangjunshu": _shangjunshu_spec(),
    "liaozhai": _liaozhai_spec(),
    "changshengdian": _works_spec("changshengdian", "长生殿", "［清］洪昇", "出"),
    "taohuashan": _plain_novel_spec("taohuashan", "桃花扇", "［清］孔尚任", "出", 44)
        | {"prose": False, "index_footer": ""},
    "mudanting": _mudanting_spec(),
    "hongloumeng": _hongloumeng_spec(),
    "shitouji": _shitouji_spec(),
    "wushishitouji": _notes_spec("wushishitouji", "吴氏石头记增删试评本", "［清］曹雪芹"),
    "lengyanguan": _plain_novel_spec("lengyanguan", "冷眼观", "［清］王浚卿", "回", 30),
    "jieyuhui": _plain_novel_spec("jieyuhui", "劫余灰", "［清］吴趼人", "回", 16),
    "houguanchang": _plain_novel_spec("houguanchang", "后官场现形记", "［清］许优民", "回", 8),
    "zuijinguanchang": _plain_novel_spec("zuijinguanchang", "最近官场秘密史", "［清］陆士谔", "卷", 32),
    "jinshehui": _plain_novel_spec("jinshehui", "近世社会龌龊史", "［清］吴趼人", "回", 20),
    "ershinian": _sanyan_spec("ershinian", "二十年目睹之怪现状") | {"author": "［清］吴趼人", "unit": "回"},
    "yushimingyan": _sanyan_spec("yushimingyan", "喻世明言"),
    "jingshitongyan": _sanyan_spec("jingshitongyan", "警世通言"),
    "xingshihengyan": _sanyan_spec("xingshihengyan", "醒世恒言"),
    "laocanyouji": _laocanyouji_spec(),
    "laocanyoujixuji": _laocanyoujixuji_spec(),
    "jinpingmei": _jinpingmei_spec(),
    "rulinwaishi": _rulinwaishi_spec(),
    "niehaihua": _plain_novel_spec("niehaihua", "孽海花", "金松岑、曾朴", "回", 35),
    "shangjie": _plain_novel_spec("shangjie", "商界现形记", "［清］云间天赘生", "回", 16),
    "nianzaifanhuameng": {**_plain_novel_spec("nianzaifanhuameng", "廿载繁华梦", "［清］黄世仲", "回", 40),
                          "index_footer": "收序及四十回。"},
    "facaimijue": _plain_novel_spec("facaimijue", "发财秘诀", "［清］吴趼人", "回", 10),
    "fupuxiantan": {**_plain_novel_spec("fupuxiantan", "负曝闲谈", "［清］欧阳巨源", "回", 30),
                   "index_footer": "传世三十回，原书未完。"},
    "jiuweigui": _plain_novel_spec("jiuweigui", "九尾龟", "［清］张春帆", "回", 192),
    "guanchang": _plain_novel_spec("guanchang", "官场现形记", "［清］李宝嘉、欧阳巨源", "回", 60),
    "chuke": _plain_novel_spec("chuke", "初刻拍案惊奇", "［明］凌濛初", "卷", 40),
    "erke": _plain_novel_spec("erke", "二刻拍案惊奇", "［明］凌濛初", "卷", 40),
    "shiji": {"title": "史记", "author": "［西汉］司马迁", "unit": "节",
              "intro": "",
              "pages": _shiji_pages()},
    "shishuo": {"title": "世说新语", "author": "［南朝宋］刘义庆", "unit": "则",
                "intro": "",
                "pages": SHISHUO_PAGES, "page_sources": {"xu": _xu_source("shishuo")}},
    "guwenguanzhi": {"title": "古文观止", "author": "［清］吴楚材、吴调侯 选编", "unit": "篇",
                     "intro": "",
                     "pages": GUWEN_PAGES,
                     "page_sources": {"xu": _xu_source("guwenguanzhi")}},
    "chuci": {"title": "楚辞", "author": "［战国］屈原等", "intro": "", "pages": CHUCI_PAGES},
    "shijing": {"title": "诗经", "author": "［先秦］佚名",
                "intro": "",
                "pages": SHIJING_PAGES, "page_sources": {"xu": _xu_source("shijing")}},
}
# 首页卡片上的书籍简介：只写书本身。各书目录页的简介若维基文库书名页标题下有介绍，则用 sources/wiki_intros.json 里的原文（已转简体）。
BOOK_INTRO = {
    "hanfeizi": "战国法家著作，共五十五篇，以政论、辩难和寓言讨论法令、用人、赏罚与君主权力。",
    "dengxizi": "旧题春秋郑人邓析所撰，今本有《无厚》《转辞》两篇，讨论名实、法令、用人和辩说。",
    "xuanzhenzi": "唐代张志和的道家著作。今存《外篇》三卷，以寓言和问答探讨天地造化、有无与万物变化。",
    "dadailiji": "西汉戴德传辑的礼学文献，兼收孔门问答、曾子论孝、诸侯礼仪及记述物候农事的《夏小正》。",
    "lvshichunqiu": "战国末年吕不韦组织门客编撰的著作，分十二纪、八览、六论，汇集诸家关于治国、修身、农事和礼乐的论说。",
    "renjiancihua": "近代王国维的词学评论，以“境界”说论词，分卷上（已刊 64 则）、卷下（未刊稿与删稿 59 则）与附录补遗（25 则）；本站据维基文库汇本，正文之外只录该页面自带的注释。",
    "huafanglu": "清代李斗记扬州城市、园林、寺观、桥梁、工艺、戏曲与人物的笔记，十八卷，以画舫游览的次序记述乾隆年间的扬州。",
    "taoan": "明末清初张岱追忆明代江南风俗、园林、节庆、戏曲与工艺的小品文集，八卷，写于明亡之后。",
    "dijing": "明代刘侗、于奕正合著的北京风物志，八卷，分城内、城外、西山等区域记述寺观、园林、古迹，每篇附诗文。",
    "ducheng": "南宋耐得翁所记临安城市生活的笔记，分市井、诸行、酒肆、食店、社会等十四门，是了解南宋杭州风俗的重要材料。",
    "mengliang": "南宋吴自牧记临安风俗的笔记，二十卷，仿《东京梦华录》，写节序、宫殿、官署、市肆、百工与杂戏。",
    "xuxiake": "明代徐霞客的日记体游记，记浙东名山到粤西、黔、滇的山川与地理考察，兼有《溯江纪源》《盘江考》等地理专文。",
    "shanhaijing": "先秦古书，十八篇，分山经、海经与大荒经，记各地山川、物产、神怪、异国与祭祀，是中国古代神话与地理传说的重要文献。",
    "jinbenzhushu": "今本《竹书纪年》，按五帝、夏、殷、周、晋、魏的次序逐年编年，据说是晋代汲冢出土《竹书纪年》的传本，学者多认为经后人编订。",
    "mutianzi": "晋代汲冢出土的竹书之一，六卷，记周穆王驾八骏西巡昆仑、会见西王母的传说，以及盛姬之丧，带有游记与传奇色彩。",
    "yandanzi": "先秦至汉间的小说，三卷，写燕太子丹质秦归国、结交田光荆轲、使荆轲刺秦王而未成的经过，故事性强，多与《史记》互见。",
    "diwangshiji": "西晋皇甫谧的帝王编年著作，原书已佚，今存自三皇至汉魏的辑佚本，按帝王世次记其世系、年岁、都邑与事迹。",
    "wenxindiaolong": "南朝梁刘勰所著，五十篇，上编论文体源流，下编论创作与批评，是中国古代体系最完整的文学理论专著。",
    "guanzi": "托名春秋齐相管仲，实为战国至汉初稷下学者的论文总集，现存七十六篇，兼收道、法、儒、兵、农与经济思想，《轻重》诸篇尤有特色。",
    "taipingguangji": "北宋李昉等奉敕编的大型小说类书，辑录汉至宋初的野史传说、笔记小说，分九十二类，共五百卷。",
    "houhanshu": "南朝宋范晔撰的东汉纪传体史书，含本纪、列传，后人并入晋司马彪《续汉书》八志，共一百二十卷。",
    "hanshu": "东汉班固所撰的西汉断代史，纪、表、志、传四体俱备，共一百卷，是第一部纪传体断代史。",
    "sanguozhi": "西晋陈寿撰的魏、蜀、吴三国纪传体断代史，分魏志、蜀志、吴志，共六十五卷。",
    "jinshu": "唐房玄龄等奉敕撰的晋代正史，含帝纪、志、列传和载记，共一百三十卷。",
    "shiliuguochunqiu": "旧题北魏崔鸿撰，记十六国史事，今存本为明人辑本，共十六卷，各国一录。",
    "nanshi": "唐李延寿撰，合宋、齐、梁、陈四朝为一书的纪传体通史，共八十卷。",
    "beishi": "唐李延寿撰，合北魏、东魏、西魏、北齐、北周、隋六朝为一书的纪传体通史，共一百卷。",
    "suishu": "唐魏徵等奉敕撰的隋代正史，帝纪、列传五十五卷，另附梁陈齐周隋五代史志三十卷，共八十五卷。",
    "songshu": "南朝梁沈约撰的刘宋一代正史，含本纪、志、列传，共一百卷。",
    "nanqishu": "南朝梁萧子显撰的南齐一代正史，今存本纪、志、列传，共五十九卷。",
    "liangshu": "唐姚思廉撰的萧梁一代正史，含本纪、列传，共五十六卷。",
    "chenshu": "唐姚思廉撰的陈代正史，含本纪、列传，共三十六卷。",
    "weishu": "北齐魏收奉敕撰的北魏、东魏正史，含帝纪、列传、志，共一百一十四卷。",
    "beiqishu": "唐李百药撰的北齐一代正史，含帝纪、列传，共五十卷。",
    "zhoushu": "唐令狐德棻等奉敕撰的北周一代正史，含帝纪、列传，共五十卷。",
    "jiutangshu": "后晋刘昫等奉敕撰的唐代正史，含本纪、志、列传，共二百卷。",
    "xintangshu": "北宋欧阳修、宋祁等奉敕重修的唐代正史，含本纪、志、表、列传，共二百二十五卷。",
    "jiuwudaishi": "北宋薛居正等奉敕撰的五代正史，梁、唐、晋、汉、周各为一书，共一百五十卷。",
    "xinwudaishi": "北宋欧阳修私撰的五代史，笔法仿《春秋》，含本纪、列传、考、世家、年谱，共七十四卷。",
    "liaoshi": "元脱脱等奉敕撰的辽代正史，含本纪、志、表、列传和国语解，共一百一十六卷。",
    "songshi": "元脱脱等奉敕撰的宋代正史，含本纪、志、表、列传，共四百九十六卷，是二十四史中篇幅最大的一部。",
    "jinshi": "元脱脱等奉敕撰的金代正史，含本纪、志、表、列传，共一百三十五卷。",
    "yuanshi": "明宋濂等奉敕撰的元代正史，含本纪、志、表、列传，共二百一十卷。",
    "mingshi": "清张廷玉等奉敕撰的明代正史，含本纪、志、表、列传，共三百三十二卷。",
    "quantangwen": "清嘉庆间董诰等奉敕编的唐五代文章总集，一千卷，收诏令、奏议、碑志、序记、书启、赋颂等各体文章三千余位作者的作品。",
    "tongdian": "唐杜佑撰的典章制度通史，分食货、选举、职官、礼、乐、兵刑、州郡、边防八门，共二百卷。",
    "wenxiantongkao": "元马端临撰的典章制度通史，续《通典》而详，分田赋、钱币、户口、职役等二十四考，共三百四十八卷。",
    "ershierzhaji": "清赵翼撰的史学札记，逐史考辨编撰、体例与史实异同，兼论政事、制度与人物，共三十六卷，另有补遗。",
    "shuijingzhu": "北魏郦道元为《水经》作的注，以河流为纲，记各水源流与沿岸地理、城邑、古迹和故事，是中国古代最重要的地理著作之一。",
    "xingmingguizhi": "旧题尹真人撰的明代内丹经典，分元、亨、利、贞四集，以图说与口诀讲性命双修、由炼精化气到炼虚合道的次第。",
    "canglangshihua": "南宋严羽的诗论，分诗辨、诗体、诗法、诗评、考证五章，主张以禅喻诗、推崇盛唐，倡“妙悟”与“兴趣”。",
    "baiyuzhaicihua": "清陈廷焯的词论，八卷，以“沉郁”为宗，评历代词人词作，兼论词的源流与作法，是清代词学的重要著作。",
    "qiminyaoshu": "北魏贾思勰撰，十卷九十二篇，系统记述黄河中下游的农业技术，兼及园艺、畜牧、酿造、烹饪与食品加工，是现存最早最完整的农书。",
    "wulinjiushi": "南宋周密追述都城临安旧事，十卷，记典礼、节令、游观、市肆、技艺与宫廷风物，保存了丰富的城市生活史料。",
    "wenshitongyi": "清章学诚的史学与文章理论著作，内篇论“六经皆史”“史德”“知人论世”，外篇论方志与校雠，是中国史学理论名著。",
    "yingzaofashi": "北宋李诫奉敕编修的官方建筑工程典籍，三十六卷，含总释、总例、壕寨、石作、大木作、小木作、雕作、瓦作、泥作、彩画作、砖作等制度，以及功限、料例与图样。",
    "wulixiaoshi": "明末方以智的百科式笔记，十二卷，分天、历、地、人身、医药、饮食、器用、草木、鸟兽等类，汇通中土旧说与传入的西学，是明清之际的自然知识名著。",
    "changwuzhi": "明文震亨谈文人居室与清玩的专著，十二卷，分室庐、花木、水石、禽鱼、书画、几榻、器具、衣饰、舟车、位置、蔬果、香茗，处处讲“雅”与“俗”之辨。",
    "yuanye": "明计成的造园专著，三卷，论兴造、相地、立基、屋宇、装折、栏杆、门窗、墙垣、铺地、掇山、选石、借景，是中国古代最系统的造园理论。",
    "kunxuejiwen": "南宋王应麟的札记考证之作，二十卷，说经、天道地理诸子、考史、评诗文及杂识，考订精详，引书广博。",
    "zhenguanzhengyao": "唐吴兢编，分类辑录唐太宗与魏徵、房玄龄等君臣的问答与奏议，共十卷四十篇，论君道、纳谏、任贤、教戒太子和政教得失，是研究贞观之治的要籍。",
    "tiangongkaiwu": "明宋应星撰，十八篇，分述谷物、纺织、染色、制盐、制糖、陶瓷、冶铸、舟车、兵器、造纸、五金、珠玉等生产技术与工序，是中国古代工艺技术的百科全书。",
    "dutongjianlun": "明末清初王夫之读《资治通鉴》的史论，三十卷，按秦至五代的朝代次第逐条评说史事得失，兼论治道、人才与制度，是中国古代史论名著。",
    "rizhilu": "明末清初顾炎武的读书札记，三十二卷，分经义、政事、世风、礼制、科举、艺文、名义、史法、地理等类，考辨精审，是清代考据学的开山之作。",
    "liexianzhuan": "旧题西汉刘向撰，记赤松子至玄俗七十位仙人的事迹，每传末附四言赞，是现存最早的神仙传记集。",
    "xijingzaji": "旧题刘歆撰、葛洪辑，六卷，杂记西汉长安宫苑、器物、风俗与人物轶事，是魏晋笔记小说的早期名篇。",
    "soushenji": "东晋干宝所撰志怪小说，今本二十卷，辑录神仙方术、灵异感应、妖祥梦卜、鬼魂精怪与因果报应故事，对后世小说影响深远。",
    "xuanguailu": "唐牛僧孺所撰传奇小说集，今本五卷（末卷为辑佚），每篇一事，多写人神鬼怪相遇与梦幻奇遇，情节完整，是唐代传奇的代表作之一。",
    "lihongzhangzhuan": "梁启超于 1901 年李鸿章去世后在日本写成的传记，又名《中国四十年来大事记》，序例加十二章，兼叙李鸿章的兵事、洋务、外交与末路，夹叙夹议；本站收全书，附注释。",
    "yeyuqiudenglu": "清末宣鼎（字瘦梅）所撰的文言笔记小说集，八卷，每卷十余篇，记仙佛、鬼怪、侠女、孝烈与世情异闻，文笔清峭，是晚清继《聊斋志异》之后的重要志怪小说；本站收正集八卷及蔡尔康序、作者自序，续录另是一书，未收。",
    "taoyuanmingji": "东晋陶渊明（陶潜）的诗文集，七卷，收四言诗、五言诗、赋辞、《桃花源记》《五柳先生传》等记传赞述与疏祭文，诗风平淡自然，多写田园、饮酒、咏怀与出处之志；本站所据为维基文库《陶渊明集》，含萧统序。",
    "guwenciliezuan": "清代姚鼐编选的古文选本，七十四卷，分论辩、序跋、奏议、书说等十三类，上起战国秦汉，下迄清初，是桐城派古文的经典读本。",
    "liuchaowenjie": "清代许梿编选的六朝骈文选本，十二卷，选宋齐梁陈、北魏北周诸家的赋、诏敕、表启、书、移文、论、铭、碑、诔祭文等，以绮丽精工见长，是读骈文的入门之选；本站收原文，各篇节名后以括号注明朝代与作者。",
    "xibaoxuan": "清代桐城派古文大家姚鼐（号惜抱）的文集，十六卷，收论、考、序跋、书、赠序、寿序、策问、传、碑文、墓志铭、记、赋、祭文，文章雅洁，是桐城派“义理、考据、辞章”之说的典范。",
    "suiyuanshihua": "清代袁枚的诗话，十六卷，另有补遗十卷，随笔体，品评古今诗人诗句，标举“性灵”，兼记诗坛掌故与闺秀、方外诗作，是清代影响最大的诗话之一。",
    "oubeishihua": "清代赵翼的诗话，十二卷，专论李白、杜甫、韩愈、白居易、苏轼、陆游、元好问、高启、吴伟业、查慎行等诸家诗，评其才力、境界与源流得失，兼有年谱考订，议论平允。",
    "yinshuici": "清代词人纳兰性德（成德，字容若）的词集，原名《饮水词》，后世通行本多题《纳兰词》；本站所据为维基文库《饮水词》，收词一百三十一首，多写悼亡、边塞扈从与友朋身世之感，以真挚哀婉著称。",
    "bowuzhi": "旧题西晋张华撰的博物类笔记，十卷，分地理、人民、物产、异闻、方术、传说等门类，兼收山川异物与神仙怪事；今本是后人缀辑而成，已非张华原书。",
    "shenxianzhuan": "东晋葛洪撰的神仙传记集，十卷，今存八十四位仙人事迹，自广成子、彭祖至董奉、封君达，补刘向《列仙传》之所未载，是道教神仙传说的重要来源。",
    "soushenhouji": "旧题东晋陶潜撰的志怪小说集，十卷加补遗一卷，记丁令威化鹤、桃花源、剡县赤城等仙异、鬼怪与报应故事，文字简古；署名陶潜实为托名，《四库提要》称其仍是六朝遗书。",
    "yulizi": "元末明初刘基所作的寓言集，借“郁离子”之口谈治国用人、世态人情，多用短小寓言，是明代寓言的代表作；本站所据为明成化六年《诚意伯文集》石刻本，序与一百八十则。",
    "xiaolinguangji": "清代笑话集，署游戏主人编，分古艳、腐流、术业、形体、殊禀、闺风、世讳、僧道、贪吝、贫窭、讥刺、谬误十二部，每则短小，多取材于明清民间笑谈。",
    "yunlinyishi": "明顾元庆辑的元末画家倪瓒（云林）轶事，分高逸、诗画、洁癖、游寓、饮食五篇，记其孤高、洁癖与诗画交游，并附清閟阁饮食方。",
    "xuxuanguailu": "唐李复言所撰传奇小说集，承《玄怪录》而作，今存五卷（末卷为辑佚），记杨敬真、定婚店、薛伟一类人神鬼怪与命定姻缘的奇事，文笔曲折。",
    "wutongyu": "元白朴所作杂剧，一楔子四折，写唐明皇与杨贵妃的爱情及安史之乱后的追思，第四折梧桐夜雨一段最为有名，是元代四大悲剧之一。",
    "hangongqiu": "元马致远所作杂剧，写王昭君出塞和亲的故事，着力渲染汉元帝与昭君的生离死别，是元代四大悲剧之一。",
    "jianfubei": "元马致远所作杂剧，全称《半夜雷轰荐福碑》，写穷书生张镐时运不济、屡遭波折，终于得中的故事。",
    "qingshanlei": "元马致远所作杂剧，取材于白居易《琵琶行》，写白居易与长安名妓裴兴奴的离合故事。",
    "wangcandenglou": "元郑光祖所作杂剧，写汉末王粲怀才不遇、依附荆州而受冷遇，登楼抒怀，终得任用的故事。",
    "likuifujing": "元康进之所作水浒戏，写梁山好汉李逵误信谣言、与宋江争吵，真相大白后背着荆条请罪的故事。",
    "kanqiannu": "元郑廷玉所作杂剧，全称《看钱奴买冤家债主》，借贫富转换的因果故事，讽刺守财奴。",
    "qiuhuxiqi": "元石君宝所作杂剧，写鲁大夫秋胡离家多年后归来，在桑园中调戏已是自己妻子而不相识的罗梅英的故事。",
    "chenzhoudimi": "元代无名氏杂剧，写包拯奉命到陈州查办粜米贪官、为民除害的公案故事。",
    "fengshenyanyi": "明代神魔小说，一百回，以武王伐纣为背景，写姜子牙辅佐周室、阐教截教诸仙参战，最后封神的故事，对民间信仰影响很大。",
    "dongzhoulieguozhi": "清蔡元放据冯梦龙《新列国志》评点改订的历史演义，一百零八回，叙述西周末年到秦统一六国的历史。",
    "suitangyanyi": "清褚人获所撰历史演义，一百回，从隋文帝代周写到唐玄宗与杨贵妃的故事，兼收秦琼、窦建德、罗成等英雄传说。",
    "yingliezhuan": "明代历史演义，八十回，写朱元璋起兵到建立明朝，以及徐达、常遇春、刘基等开国功臣的事迹。",
    "yangjiafu": "明代历史演义，全称《杨家府世代忠勇通俗演义》，写杨业、杨六郎、杨宗保等杨家将几代人抗辽、抗西夏的故事。",
    "xiyangji": "明罗懋登所撰神魔小说，一百回，以郑和下西洋的史实为框架，加入神魔斗法，写三宝太监率船队出使西洋诸国。",
    "beisongzhizhuan": "明代历史演义，五十回，写北宋初年杨业、杨六郎、杨宗保等杨家将的故事，是杨家将故事的早期定本。",
    "canxuanwudaishi": "旧题明罗贯中所撰历史演义，六十回，写唐末黄巢起事到后周世宗禅位宋祖的五代史事。",
    "chanzhenyishi": "明清溪道人所作长篇小说，四十回，写南北朝时林澹然等人的经历，杂糅历史、侠义与神怪情节。",
    "jiandengxinhua": "明初瞿佑所作文言传奇小说集，多写人鬼、仙凡的奇遇，对日本、朝鲜的小说也有影响。",
    "jiandengyuhua": "明李昌祺所作文言传奇小说集，承《剪灯新话》而作，共五卷。",
    "guosetianxiang": "明万历年间书坊所刊的文言传奇小说选集，题吴敬所编、谢友可序，十卷，收《龙会兰池录》《刘生觅莲记》《寻芳雅集》《双卿笔记》《花神三妙传》《天缘奇遇》《钟情丽集》等数十篇，多写才子佳人的婚恋艳遇，是明代中后期传奇小说的重要总集。",
    "youxianku": "唐张鷟所作的骈散相间的传奇小说，写作者奉使河源，投宿神仙窟，与崔十娘、五嫂酬唱戏谑，在中国失传、日本保存，因此后世多据日本传本。",
    "huanxiyuanjia": "明末西湖渔隐主人所作的拟话本小说集，共二十四回，每回一个故事，多写市井男女的婚姻、奸情、讼案与因果报应，又名《贪欢报》。",
    "dongyouji": "明吴元泰所作的神魔小说，全称《上洞八仙传》，又称《八仙出处东游记》，五十六回，叙铁拐李、钟离权、吕洞宾等八仙得道与东游过海大闹龙宫的故事。",
    "taowuxianping": "明末清初的白话历史小说，作者不详，五十回，以魏忠贤（李进忠）的发迹、专权与覆灭为主线，兼写客氏与天启朝的政局，是现存较完整的时事小说。",
    "dongduji": "明方汝浩（清溪道人）所作的神魔小说，全称《扫魅敦伦东度记》，一百回，写佛祖命达摩东度中国，历经转世点化，劝善惩恶，扫除妖魅、敦厚人伦。",
    "xiaodehao1": "清石成金所编笑话集《笑得好》初集，含自叙、题辞及八十则笑话，每则后附评语，借笑讽世，劝人改过。正文中的“〈注：…〉”是维基文库页末所列的校勘脚注（刻本与别本异文、误刻之辨），已就地并入。",
    "xiaodehao2": "清石成金所编笑话集《笑得好》二集，含题辞及三十余则笑话，每则后附评语，借笑讽世，劝人改过。正文中的“〈注：…〉”是维基文库页末所列的校勘脚注（刻本与别本异文），已就地并入。",
    "xiaodehao1w": "《笑得好》初集之后，维基文库另存的一批网传简体字版文字，共三十余则。各底本中并未出现，来历不明，仅供参考，不算作底本正文。",
    "xiaodehao2w": "《笑得好》二集之后，维基文库另存的一批网传简体字版文字，共近五十则。各底本中并未出现，来历不明，仅供参考，不算作底本正文。",
    "xiaozan": "明赵南星所编的笑话集，共七十二则，每则之后缀以“赞曰”，借笑谈讽刺迂腐、贪吝、势利等世相。",
    "qingpingshantang": "明嘉靖年间洪楩（清平山堂主人）刊印的话本小说集，原称《六十家小说》，今仅存残本，收宋元以来的话本，如《快嘴李翠莲记》《西湖三塔记》《简帖和尚》《刎颈鸳鸯会》等，是现存较早的话本集。",
    "shidiantou": "明天然痴叟所作拟话本小说集，十四回，每篇一个故事，以劝善惩恶为旨。",
    "gelianhuaying": "清初无名氏据《续金瓶梅》改写的世情小说，四十八回，借南宫吉一家身后的遭际写因果报应。",
    "yanyibian": "明代文言小说选集，正编四十卷，分类汇录历代传奇、志怪与艳情故事。",
    "yanyibianxuji": "《艳异编》的续编，十九卷，分类续辑传奇、志怪与艳情故事。",
    "yulouchun": "清代才子佳人小说，二十四回，写邵卞嘉一家因得罪卢杞而离散、终得团圆的故事。",
    "huifanglu": "晚清章回小说，八十回，又名《红闺春梦》，以金陵名妓与才子的交游离合为主线。",
    "xindang": "晚清谴责小说，十六回，又名《官场维新记》，写袁伯珍借“维新”之名升官发财的经过。",
    "wuchinu": "晚清谴责小说，四十回分三集，借江念祖等人的行迹，揭露官场与商界中人的奴性与丑态。",
    "buhongloumeng": "清代《红楼梦》续书，四十八回，接一百二十回本写贾府后事与太虚幻境、地府诸人团聚。",
    "qilouchongmeng": "清代《红楼梦》续书，四十八回，写宝玉转生为贾小钰后的富贵与情事。",
    "xihuerji": "明周楫所作拟话本小说集，三十四卷，多写杭州与西湖一带的历史传说与人物故事。",
    "xingshiyan": "明陆人龙所作拟话本小说集，四十回，全称《峥霄馆评定通俗演义型世言》，是“三言二拍”之外重要的明末话本集。",
    "qingshi": "明冯梦龙编的笔记小说集，二十四卷，分类汇录历代男女之情的故事，以“情”立论。",
    "gujintangai": "明冯梦龙编的笑话与谐谑故事集，三十六部，分类汇录古今奇闻轶事与笑谈。原名《古今谭概》，后改题《古今笑》。",
    "jiaohongji": "明孟称舜所作传奇，写申纯与王娇娘的爱情悲剧。",
    "yujiaoli": "清初才子佳人小说，署荻岸散人编次，二十回，又名《双美奇缘》，写苏友白与白红玉、卢梦梨的姻缘波折，是才子佳人小说的代表作之一。",
    "pingshanlengyan": "清初才子佳人小说，署荻岸山人编次，二十回，又名《四才子书》，写山黛、冷绛雪两位才女与平如衡、燕白颔两位才子以诗才相知、终成姻缘的故事。",
    "haoqiuzhuan": "清初才子佳人小说，署名教中人编次，十八回，又名《侠义风月传》，写铁中玉与水冰心患难相助、终成眷属，二人发乎情、止乎礼。",
    "shenghuameng": "清初才子佳人小说，署娥川主人，四卷十二回，写康梦庚、冯玉如、贡鸣岐、马玉等人在水荒、盗寨与官府征剿之间的离合奇遇，诗词书信颇多。",
    "wenmingxiaoshi": "李宝嘉的晚清小说，六十回借庚子前后维新、办学堂、出洋留学与科举改制的种种闹剧，讽刺官绅书生对“文明”的假借与误解。",
    "huodiyu": "李宝嘉的晚清小说，四十三回各写一桩案件或一类衙门弊端，从讼师、书办、差役到典史、管狱，揭露州县官场的敲诈与酷虐。",
    "zhongguoxianzaiji": "李宝嘉的晚清小说，十二回写新政前后各地官员的钻营、捐输、办学堂与练新军，讽刺借新政牟利的官场。",
    "jinshinianguaixianzhuang": "吴趼人的晚清小说，传世二十回，写清末官场、商场与新旧交替中的怪事，是未完之作。",
    "taixianmangao": "韩邦庆的文言短篇与杂文集，含传奇、笔记、寓言等十二篇，原载《海上奇书》，另四篇辑自亚东本《海上花》附录。",
    "damabian": "黄小配的晚清小说，十六回写康有为从科场失意、骗人敛财，到戊戌政变前后的种种行径，立场讥讽。",
    "huanhaishengchenlu": "黄小配的晚清小说，二十二回以袁世凯仕途为线，写从入李鸿章幕府、朝鲜事务、小站练兵、戊戌政变到被迫归隐的经过。",
    "zhenzhubo": "清代世情小说，六卷十八回，写松江赵相结交蒋云、托母妻照看反遭其害，另有金生、谢宾又、东方生等人的奇遇姻缘。",
    "xinshitouji": "吴趼人的晚清科幻与社会政治小说，四十回写贾宝玉出家后重回人间，先逛上海、遇义和团，后入“文明境界”游历。",
    "nieyuanjing": "吴双热的民初骈散相间哀情小说，二十四章写王可青与薛环娘订情，因父命另娶、家庭专制而双双殉情。",
    "shiweigui": "陆士谔的清末民初小说，四十回写永康富户费春泉初到上海，受骗、嫖赌，并及洋场、买办、官场与会党的种种丑态。",
    "haishangfanhuameng": "孙家振的清末小说，初集三十回，写青年杜少牧随友游沪，沉迷花界、赌局，几经骗局与风月纠葛。",
    "xuhaishangfanhuameng": "孙家振续写《海上繁华梦》，写刘药荪、戚祖诒、邢蕙春等人，描写清末民初上海租界的嫖赌、骗局与世相。",
    "zhandiyinghualu": "李涵秋的民初言情小说，二十四回以福建林赛姑为线，写她在南北战事中与方钧、赵珏等人的离合聚散，题“爱国小说”。",
    "hutushijie": "晚清官场谴责小说，十二回写湖南、京城、广东、四川等地候补官员的钻营、行贿与世态。",
    "yulihun": "徐枕亚的骈体哀情小说，写何梦霞与寡妇梨影、筠倩之间的情事。",
    "xujiuweigui": "张春帆续《九尾龟》前书的民国章回小说，一百九十二回，写章秋谷回上海后嫖界、官场之外，兼及辛亥革命前后的各地时局。",
    "leizhuyuan": "天虚我生（陈蝶仙）的清末长篇小说，写杭州秦府公子宝珠与表姊妹婉香等人的情事，及秦、叶、石诸家的盛衰。",
    "xuehongleishi": "徐枕亚据《玉梨魂》同一故事改写的日记体骈文小说，以何梦霞日记写其与梨影、筠倩的情事，每章附作者评语。",
    "yunyuyuan": "李定夷的民初言情小说，三十回写刘绮斋与史霞卿沪上相识订情，遭庶母与父亲阻挠，霞卿殉情，绮斋东渡归葬。",
    "huanhai": "张春帆的晚清小说，二十回写官场中人的谋缺、候补、升沉与官眷生活，借一人一家的遭际铺开宦海百态。",
    "wudaishipinghua": "宋代讲史话本，不著撰人，演说五代梁、唐、晋、汉、周的史事，各代史话分上下两卷，原共十卷，梁史、汉史的下卷已散佚。",
    "xingshiyinyuan": "清西周生所作长篇世情小说，一百回，写两世因果与夫妇家庭的恩怨，使用大量山东方言。",
    "qiludeng": "清李绿园所作长篇小说，一百零八回，写谭绍闻堕落又悔改的家世故事，多用中州方言，是家训小说的代表。",
    "lvyexianzong": "清李百川所作长篇小说，一百回，写冷于冰入山修道的经历，兼有世情与神魔内容。",
    "guwangyan": "清曹去晶所作长篇世情小说，二十四卷，附有批语，内容涉及明末社会百态，多有涉性的露骨描写。",
    "zibuyu": "清袁枚的志怪笔记，二十四卷，记录各类神怪与奇闻，本名《新齐谐》。",
    "xuzibuyu": "清袁枚《子不语》的续编，十卷，仍记神怪与奇闻。",
    "sanxiawuyi": "清石玉昆所演包公故事，一百二十回，写包拯断案与众侠义之士行侠，是公案侠义小说的代表。",
    "xiaowuyi": "《三侠五义》的续书，一百二十四回，接写诸侠义与襄阳王一伙的斗争。",
    "shigongan": "清代公案侠义小说，五百二十八回，写清官施仕伦断案，兼收众侠客相助的故事。",
    "ernvyingxiongzhuan": "清文康所作长篇小说，四十回，写侠女十三妹何玉凤与安骥一家的故事，用北京话写成。",
    "pinhuabaojian": "清陈森所作长篇小说，六十回，写京城名士与优伶（相公）之间的交往，是描写狎优风气的狭邪小说。",
    "huayuehen": "清魏秀仁所作长篇小说，五十二回，写才子与妓女的遇合悲欢，是狭邪小说的名篇。",
    "haishanghualiezhuan": "清韩邦庆所作长篇小说，六十四回，对话用苏州方言，写上海长三妓院中的人事，是近代写实小说的先声。",
    "liushizhongqu": "明末毛晋汲古阁所刻传奇总集，目录六十种，收元明传奇剧本；维基文库与 ctext 均无可用原文的剧目保留目录条目。",
    "yuejueshu": "东汉越地史书，十五卷，以吴越争霸、勾践灭吴为中心，兼记吴越地理、风土与人物，多与《吴越春秋》互见。",
    "chunqiufanlu": "西汉董仲舒的春秋公羊学著作，八十二篇，发挥“大一统”“天人感应”等主张，并以阴阳五行说明政治与人事。",
    "wuyuechunqiu": "东汉赵晔所撰，记吴国自太伯至夫差、越国自无余至勾践的兴衰，以吴越争霸为主线，文笔曲折多演义。",
    "youyangzazu": "唐代段成式的笔记，前集二十卷、续集十卷，博记道释、仙怪、动植物、异域风物与民间传说，是唐代志怪与博物笔记的代表。",
    "shipin": "南朝梁钟嵘的诗歌评论，分上中下三品评论汉至梁的一百二十余位五言诗人，并追溯其风格渊源，是中国最早的诗论专著之一。",
    "dabanruojing": "唐玄奘译，六百卷，分十六会，是汉译佛典中篇幅最大的一部，汇集般若类经典；《金刚般若波罗蜜经》相当于其第九会，《般若理趣分》为第十会。",
    "jingangjing": "大乘般若部的重要经典，姚秦鸠摩罗什译，约六千字，写佛与须菩提问答，讲菩萨如何发心、不住相布施，“应无所住而生其心”“凡所有相皆是虚妄”是其要义；通行本分三十二分。",
    "xinjing": "唐玄奘译，只有二百六十字，是《大般若经》六百卷的精要：观自在菩萨照见五蕴皆空，说“色即是空，空即是色”，并以咒语作结，是汉传佛教最广为诵读的经。",
    "amituojing": "后秦鸠摩罗什译，约二千字，是净土三经中最短、流传最广的一部：佛在祇树给孤独园，不待人问而为舍利弗宣说西方极乐世界的庄严、阿弥陀佛的名义，劝人“执持名号，一心不乱”以求往生，并有东南西北上下六方诸佛共同赞叹、证明此事。",
    "wuliangshoujing": "曹魏康僧铠译，分卷上、卷下，约二万字：佛应阿难之问，讲法藏比丘在世自在王佛座下发四十八愿、修行成佛，建成西方极乐世界，并说往生的三辈、净土的庄严，以及此土的“五恶”“五痛五烧”之诫；是净土宗所依“三经一论”之首，“十念必生”“临终接引”等愿是念佛往生信仰的根据。",
    "zhaozhouyulu": "唐代赵州观音院从谂禅师（778—897）的语录，弟子文远记录，明代云门寺明声重刻，分卷上、卷中、卷下三卷，另附偈颂《十二时歌》等与《赵州真际禅师行状》：以“庭前柏树子”“吃茶去”“平常心是道”“狗子无佛性”等机锋问答著称，是唐代禅宗南泉一系的代表语录。",
    "liuzutanjing": "唐代禅宗六祖惠能的说法记录，弟子法海等集，今通行元代宗宝编订的十品本：自述得法南归的经过，及在大梵寺、曹溪的说法与弟子问答，要旨是“即心是佛”“顿悟见性”“无念为宗，无相为体，无住为本”，是汉传佛教里唯一被尊称为“经”的中土僧人著作。",
    "ershisishipin": "旧题唐代司空图的诗论，用二十四首四言韵语分别描摹雄浑、冲淡、纤秾、沉著、高古、典雅等二十四种诗歌风格，以意象写意境，是中国诗论的名篇。",
    "baixiangcipu": "清代舒梦兰选编的词选，从唐五代到清初选词一百首，每首一调、各不重复，由小令到长调排列，是流传很广的学词入门读本。",
    "gongsunlongzi": "战国名家公孙龙的论著，今存《迹府》《白马论》《指物论》《通变论》《坚白论》《名实论》六篇，以“白马非马”“离坚白”等辩题著称。",
    "liaofansixun": "明代袁了凡写给儿子的家训，分立命之学、改过之法、积善之方、谦德之效四篇，以亲身经历劝人改造命运、行善积德。",
    "qijing": "旧题宋代围棋论著，分论局、得算、权舆、合战、虚实、自知、审局、度情、斜正、洞微、名数、品格、杂说十三篇，借兵法讲棋理。",
    "zhuzijiaxun": "清初朱用纯（号柏庐）所作的治家格言，简称《朱子家训》，四百多字，以对句谈勤俭、持家、待人和修身，流传极广。",
    "weilu": "清代王永彬的格言小品，三百余条，谈读书、修身、治家和待人接物，多用对句，文字平实。",
    "caigentan": "明代洪应明的语录体小品，分前集、后集，以简短隽语谈人生、处世与修养，融合儒释道思想；本站兼收明刻本与清刻本。",
    "fusheng": "清代沈复的自传体散文，原为六记，以与妻子陈芸的生活为中心，写闺房之乐、闲情逸趣、坎坷、游历；后两记通常认为是后人伪续。",
    "zengguang": "明清以来流传的蒙学格言集，用对句和俗语汇集处世、待人、读书与劝世之言，分上集、下集。",
    "yanshi": "北齐颜之推训诫子孙的家训，二十篇，谈教子、治家、勉学、文章、处世及音辞等，是中国古代家训的代表作。",
    "sunzi": "春秋孙武的兵书，十三篇，论计划、作战、谋攻、形势、虚实、地形及火攻用间，是中国古代军事思想的经典。",
    "sunbin": "战国孙膑的兵书，1972年山东银雀山汉墓出土竹简整理而成，记孙膑与齐威王、田忌的问对及用兵原则，原简残缺较多。",
    "fansheng": "南宋无名氏所记临安城节令、行市、社会、仪仗与杂艺，为了解南宋都城生活的笔记，存《永乐大典》本。",
    "yinwenzi": "战国尹文的著作，今存大道上、大道下两篇，主张名、法并用，论名实与治国之道，属名家兼法家一路。",
    "shenbuhai": "战国法家申不害的著作残篇，主张君主以“术”驭臣、循名责实，原书已佚，今存《大体》《君臣》及佚文。",
    "shendao": "战国慎到的著作，今存《威德》《因循》《民杂》《知忠》《德立》《君人》《君臣》七篇及逸文，讲“势”与因循、无为而治。",
    "changliwenchao": "唐代韩愈文章的选本，明茅坤编入《唐宋八大家文钞》，共十六卷，按表状、书启、序、记传、论说、碑志、祭文等文体编排。",
    "dongpozhilin": "北宋苏轼的随笔杂记，五卷，记游、怀古、修养、梦寐、佛道异事、技术人物与论古，多为贬居黄州、惠州、儋州时的随手所记。",
    "yuefu": "北宋郭茂倩编的乐府歌辞总集，一百卷，分郊庙、燕射、鼓吹、横吹、相和、清商、舞曲、琴曲、杂曲、近代曲、杂歌谣、新乐府十二类；每题先列古辞、后列拟作，并有大量解题。",
    "yutai": "南朝陈徐陵编的诗歌总集，十卷，选录汉至梁以闺情、艳体为主的诗作，序文自述为宫中女子消闲而编；卷九为歌行，卷十为五言四句小诗。",
    "lunheng": "东汉王充所作的议论著作，今存八十五篇（招致篇已佚），分三十卷；以“疾虚妄”为宗旨，辨析命运、天人感应、鬼神祭祀、禁忌俗说和儒家经传里的失实之处。",
    "wenxuan": "南朝梁昭明太子萧统主持编选的诗文总集，选录先秦至梁的赋、诗、骚、各体文章，分六十卷；本站所据为李善注本，只录正文。",
    "fangyan": "西汉扬雄所作汉语方言词汇书，十三卷，按词义分条，说明同一事物或概念在各地的不同叫法；旧题晋郭璞注。",
    "luoyangjialanji": "杨衒之追记北魏洛阳佛寺的兴废，按城内及城外四方分卷，也记录都城风物、人物掌故和西域见闻。",
    "yili": "先秦礼仪典籍，共十七篇，详述士大夫的冠婚、相见、乡饮、射礼、朝聘、丧服与祭祀。",
    "xinlun": "桓谭论时政、经学与养生的著作，兼谈文章和琴道；原书已佚，今见各书征引辑成的残篇。",
    "guoyu": "先秦国别史，分记周、鲁、齐、晋、郑、楚、吴、越八国言论和史事，以君臣问答与劝谏见长。",
    "zhouli": "旧称《周官》，按六官编排职官与礼制，涉及赋役、祭祀、军政和刑狱；今本以《考工记》补冬官。",
    "mozi": "先秦墨家著作，主张兼爱、非攻、尚贤、节用，也讨论名辩、认识与守城技术。",
    "rongzhai": "南宋洪迈所著的读书笔记，历时近四十年写成，分“五笔”，共七十四卷。内容涉及经史、诗文、典制、考据、掌故，是宋代笔记中的名著。",
    "zhanguoce": "西汉刘向编订的国别体史书，记载战国时期游说之士的谋略与辞令，涉及西周、东周及秦、齐、楚、赵、魏、韩、燕、宋、卫、中山诸国，共三十三卷。",
    "zengguofan": "清代曾国藩写给父母、兄弟、子侄和妻子的家信，涉及治学、修身与齐家，是了解曾国藩思想与晚清士大夫家教的重要材料。",
    "jiayou": "《嘉祐集》是北宋苏洵的文集。苏洵字明允，眉州眉山人，与苏轼、苏辙并称三苏。书中既有《权书》《衡论》一类讨论用兵与治国的文章，也有经解、史论、书札、族谱、杂文和诗。所选底本分十六卷，另有补遗，可从中看见苏洵怎样以古事论当世，又怎样把家族与交游写入文章。",
    "classic_list": "历代散文、辞赋、诗歌名篇选集，收《报任安书》《出师表》《兰亭集序》《离魂记》《洛神赋》《岳阳楼记》《赤壁赋》《醉翁亭记》《阿房宫赋》《陋室铭》《爱莲说》《永州八记》《湖心亭看雪》《哀江南赋》《与陈伯之书》等六十二项。",
    "guanhanqing": "元代关汉卿所作杂剧合集，收《窦娥冤》《救风尘》《望江亭》《单刀会》《拜月亭》《调风月》等十八种，题材涉及冤狱、婚恋、公案与历史英雄。",
    "zhaoshigu": "元代纪君祥所作杂剧，全称《冤报冤赵氏孤儿》，写程婴、公孙杵臼舍命救护赵氏孤儿、孤儿长大后报仇雪冤的故事。",
    "qiannulihun": "元代郑光祖所作杂剧，全称《迷青琐倩女离魂》，写倩女魂魄离体追随情人王文举、与病中之身终得合一的故事。元代四大爱情剧之一。",
    "qiangtoumashang": "元代白朴所作杂剧，全称《裴少俊墙头马上》，写李千金与裴少俊墙头相见、私奔成婚，历经波折而团圆的故事。元代四大爱情剧之一。",
    "jinghuayuan": "清代李汝珍所作长篇小说，全一百回：前半写唐敖、多九公、林之洋出海游历，历君子国、大人国、女儿国等诸国；后半写武则天开女科、百位才女应试及宴游、论学、斗艺的故事。",
    "linlanxiang": "清代世情小说，全书六十四回，旧本题“随缘下士编辑”，以明代耿朗一家妻妾的悲欢为中心，细写家庭日常与人情世态。",
    "yanzi": "记春秋时齐国名相晏婴言行的书，旧题晏婴撰，一般认为是后人采集编成。全书八卷，以晏子劝谏景公、折冲外交、处世节俭而著称，保存了不少先秦轶事；八卷现已全部整理。",
    "liji": "《礼记》是儒家礼学文献的汇编，记述礼仪制度，也讨论修身、教育与治国。",
    "xunzi": "战国儒家文集，讨论学习、人性和治国，强调通过师法与礼义培养德行、建立秩序。",
    "shangshu": "《尚书》汇集虞、夏、商、周的典谟、训诰和誓命，记录早期中国的政治观念与历史传说。",
    "zhouyi": "儒家群经之首，包括经（六十四卦的卦辞、爻辞）和传（彖、象、系辞、文言、说卦、序卦、杂卦等“十翼”）两部分，借阴阳爻象推演吉凶变化，是中国古代哲学与占筮之书。",
    "lunyu": "记孔子及其弟子言行的语录体著作，儒家最基本的经典之一，今本二十篇、五百馀章，后与《孟子》《大学》《中庸》合称“四书”。",
    "mengzi": "记战国中期孟子言行的著作，以问答与辩论为主，主张性善、仁政与王道，七篇十四卷，列入“四书”。",
    "zhuangzi": "战国庄周及其后学的著作，旧称《南华真经》，分内、外、杂三篇共三十三篇，以寓言说理，想象奇诡，是道家的重要典籍。",
    "yuchuxinzhi": "清张潮（心斋）辑的传奇笔记总集，二十卷，康熙年间成书，收明末清初文人所写的奇人、奇事、奇物传记与笔记，如《大铁椎传》《核舟记》《柳敬亭传》《圆圆传》《板桥杂记》等，多为当时名家之文。",
    "fenshu": "明李贽（卓吾）的书信杂文集，六卷加增补：书答、杂述、读史、诗，直抒“童心”之说，批判假道学，是晚明思想史上的名著，后被列为禁书。",
    "changduanjing": "唐赵蕤所撰的政论兼兵略之书，九卷六十四篇，论君臣之道、识人用人、治乱兴亡与霸业权变，源出纵横家，自注详博。",
    "mingrenyishi": "清人佚名所辑的四卷轶事笔记，一百余则，记清代官员、将帅、学者的言行与掌故，如年羹尧、田文镜、纪晓岚、郑成功、彭玉麟、左宗棠等。",
    "datangxiyuji": "唐玄奘西行求法归来后口述、辩机笔录的西域地理与佛教史地要籍，十二卷，记贞观年间所历一百三十八国的疆域、风俗、物产与佛教遗迹、传说。",
    "sanzangzhuan": "唐释慧立撰、释彦悰笺订的玄奘法师传记，十卷，详叙玄奘出家求学、西行取经、回国译经与圆寂的一生，是研究玄奘与初唐佛教、西域史地的第一手材料。",
    "erya": "我国最早的训诂辞书，十三经之一，十九篇，分释诂、释言、释训、释亲、释宫、释器、释乐、释天、释地、释丘、释山、释水、释草、释木、释虫、释鱼、释鸟、释兽、释畜，成书约在战国至西汉初。",
    "daodejing": "又称《老子》，道家最重要的经典，五千言分《道经》《德经》，通行八十一章；这里依王弼本整理经文。",
    "shenglvqimeng": "清代车万育编的蒙学读物，按平水韵分三十个韵部，以对句训练对仗与声律，涉及天文、地理、人物与典故。",
    "mengxi": "北宋沈括所著笔记，含《笔谈》二十六卷及《补笔谈》《续笔谈》，涉及天文历法、数学、地理、医药、工艺、艺文、官政与朝野轶事。",
    "zhenglun-changyan": "东汉两部政论著作合编，分别为崔寔《政论》与仲长统《昌言》，议论时政得失、田制、刑法与吏治。原书多佚，今存为后人辑本。",
    "xixiangji": "元杂剧，全称《崔莺莺待月西厢记》，通行五本二十一折并楔子，写张生与崔莺莺在红娘帮助下冲破礼教、自主成婚的故事。元代四大爱情剧之一。",
    "xiyouji": "神魔章回小说，全一百回，通行署吴承恩。写孙悟空出世、大闹天宫及唐僧师徒西行取经、历经八十一难的故事。",
    "shuihuzhuan": "写北宋末年梁山好汉聚义、招安与征战的章回小说，通行署施耐庵，全书一百二十回。",
    "sanguoyanyi": "历史演义小说，写东汉末年至西晋统一的兴亡，通行为罗贯中著、毛宗岗父子评改的一百二十回本。",
    "roupotuan": "清初艳情小说，又名《觉后禅》，全二十回。以因果劝惩为框架，写书生未央生纵欲与报应的经过；含露骨的成人内容，历代屡遭禁毁。",
    "zuozhuan": "先秦编年体史书，依《春秋》经文纪年，记鲁隐公元年至哀公二十七年（前722—前468）及附记之事，是春秋历史叙事与辞令的代表。",
    "zizhitongjian": "宋司马光主编的编年体通史，记战国（前403年）至五代后周（959年），共二百九十四卷、十六纪。",
    "donglinghualu": "南宋孟元老追忆北宋徽宗时东京汴梁城坊、官署、节令、风俗、饮食与游乐的笔记，共十卷。",
    "chuanxilu": "王阳明与弟子问答、论学书信的汇编，分上、中、下三卷，集中阐述“心即理”“知行合一”“致良知”等心学要旨。",
    "canying": "清末民初况周颐的笔记，涉及典章、科举、人物、诗词与金石。",
    "xiaochuang": "又名《醉古堂剑扫》，清言小品集，共十二卷：集醒、集情、集峭、集灵、集素、集景、集韵、集奇、集绮、集豪、集法、集倩。",
    "xianqing": "清代李渔所著戏曲与生活艺术论著，分词曲、演习、声容、居室、器玩、饮馔、种植、颐养八部。",
    "yuewei": "清代纪昀所著文言笔记小说，含《滦阳消夏录》《如是我闻》《槐西杂志》《姑妄听之》《滦阳续录》五种，共二十四卷。",
    "yantielun": "记述汉昭帝始元六年盐铁会议的政论著作，共十卷六十篇。",
    "songlun": "明末清初王夫之评论宋代政治得失的史论，共十五卷。",
    "huainanzi": "西汉淮南王刘安及其门客所著的杂家著作，兼取道、儒、法、阴阳诸家，共二十一卷。",
    "shangjunshu": "法家著作，又名《商子》，讨论变法、耕战、赏刑与法令，今存二十四篇。",
    "liaozhai": "清代蒲松龄所著文言短篇小说集，多写狐鬼花妖，反映世态人情。",
    "changshengdian": "洪昇的清代传奇，共五十出，写唐明皇与杨贵妃的长生殿盟誓、马嵬之变及死后在天上团圆的故事。",
    "taohuashan": "孔尚任的清代传奇，借李香君与侯方域的离合，写南明兴亡与秦淮旧事。",
    "mudanting": "明代汤显祖所作传奇，又名《还魂记》，全五十五出，写杜丽娘因梦生情、因情而死、又因情复生的故事。",
    "niehaihua": "金松岑开篇、曾朴续写的晚清小说，借金雯青与傅彩云的经历，写士林交游、出使见闻与政局变迁。",
    "shangjie": "清末章回小说，围绕商号经营、同业往来和市场风波，描写商场中的利害与人情。",
    "nianzaifanhuameng": "黄世仲的章回小说，以周氏一家的发迹和败落为主线，写晚清广东官商往来与富贵人家的冷暖。",
    "facaimijue": "吴趼人的晚清小说，又名《黄奴外史》，从香港开埠后的营生写起，讽刺逐利和投机发财的种种手段。",
    "fupuxiantan": "欧阳巨源的晚清小说，以科场、衙门和市井里的故事揭露钻营与欺诈，现存三十回。",
    "jiuweigui": "晚清张春帆的长篇小说，以章秋谷的交游为线索，写上海及江南的风月场、市井往来和官商百态。",
    "guanchang": "晚清谴责小说，以一桩桩官场见闻串起六十回，写钻营求官、买缺卖官和上下官员之间的倾轧。",
    "chuke": "明代凌濛初的白话短篇小说集，写商旅、婚姻、诉讼与奇遇，从市井故事中见人情世态。",
    "erke": "凌濛初继《初刻拍案惊奇》之后编撰的白话小说集，多写民间婚恋、商贾往来和公案，末卷另收杂剧。",
    "rulinwaishi": "清代吴敬梓的长篇讽刺小说，写范进、匡超人等读书人的遭际，揭示科举功名怎样左右士人的生活与交往。",
    "jinpingmei": "明代长篇世情小说，以西门庆一家的兴衰为主线，描绘市井生意、家庭日常和官场往来。此处收录崇祯本。",
    "laocanyoujixuji": "刘鹗续写老残的游历，由泰山访道写到梦游阴司，借见闻与异境谈修行、因果和人情。",
    "lengyanguan": "王浚卿的晚清小说，从游宦见闻写到地方衙门和上海洋场，讥刺官场积弊与世态人情。",
    "jieyuhui": "吴趼人的晚清小说，写朱婉贞和陈耕伯的离合，也写海外华工的困苦。",
    "houguanchang": "许优民续写《官场现形记》，借捐输、谋缺等官场故事揭露弊端，也议论农工商的兴衰。",
    "zuijinguanchang": "陆士谔的晚清小说，从赴汉口的轮船上说起，写谋差、钻营和衙门里的人情交易。",
    "jinshehui": "吴趼人接续《二十年目睹之怪现状》，写余有声重到上海后遇见的借贷、招股和买卖官缺等骗局。",
    "ershinian": "吴趼人的晚清小说，借九死一生的二十年见闻，写官场、商界与家庭里的荒唐事。",
    "yushimingyan": "冯梦龙编选的四十篇白话短篇小说，写商旅、婚姻、交友与公案，收有《蒋兴哥重会珍珠衫》《金玉奴棒打薄情郎》等篇。",
    "jingshitongyan": "冯梦龙编选的四十篇白话短篇小说，从伯牙知音写到白娘子、杜十娘，兼收市井故事与传奇。",
    "xingshihengyan": "冯梦龙编选的四十篇白话短篇小说，写寻常人家的情义和命运，也收《卖油郎独占花魁》《十五贯戏言成巧祸》等名篇。",
    "laocanyouji": "刘鹗的晚清小说，以游医老残在山东的见闻串起济南风物、黄河水患与官府冤狱。",
    "hongloumeng": "中国古典长篇小说的巅峰，全一百二十回，写贾、史、王、薛四大家族的兴衰与宝黛爱情悲剧；前八十回据陕西师范大学出版社《红楼梦：俞平伯评点》，附俞平伯校勘记与各本脂评。",
    "shitouji": "《红楼梦》的早期脂评抄本，合庚辰、己卯、甲戌诸本，存八十回，并录脂砚斋等人的批语。",
    "wushishitouji": "《红楼梦》的一种旧钞本传本，存第八十一至一百零八回，续接前八十回，写贾府抄家、群芳离散的结局，书末附前八十回异文。",
    "shiji": "西汉司马迁所著的第一部纪传体通史，分本纪、表、书、世家、列传，共一百三十卷。",
    "shishuo": "记述东汉末至东晋名士言行的笔记小说，分德行、言语、政事、文学等三十六门，一千余则，语言隽永，是魏晋风度的代表读物。",
    "guwenguanzhi": "清人选编的古文选本，自先秦至明代共二百二十二篇，分十二卷，为古文入门的经典读本。",
    "chuci": "战国楚人屈原及其后学的辞赋总集，由西汉刘向辑成，东汉王逸作注。",
    "shijing": "中国最早的诗歌总集，分风、雅、颂三部分。国风收十五国风土歌谣一百六十首；小雅、大雅为朝廷宴飨、朝会之乐；颂为宗庙祭祀之乐。",
}
for _slug in ("liji", "shangshu", "xunzi"):
    POETRY[_slug]["home_intro_own"] = True

WIKI_INTRO = json.loads((ROOT / "sources/wiki_intros.json").read_text(encoding="utf8"))
assert set(BOOK_INTRO) == set(POETRY) | {b["slug"] for b in BOOKS}, set(BOOK_INTRO) ^ (set(POETRY) | {b["slug"] for b in BOOKS})
for _b in BOOKS:
    _b["intro"] = BOOK_INTRO[_b["slug"]]
for _k, _v in POETRY.items():
    _v["intro"] = WIKI_INTRO[_k]["text"] if WIKI_INTRO.get(_k, {}).get("verbatim") and not _v.get("home_intro_own") else BOOK_INTRO[_k]


TIJIE_LINKS = {"zhouyi": [("在线占卜", "https://tongchen779.github.io/Yi-Ching/")],
               "hongloumeng": [("早期抄本", "../shitouji/index.html", "脂砚斋重评石头记")],
               "shitouji": [("数字化本", "../hongloumeng/index.html", "红楼梦（俞平伯评点）"), ("续书", "../wushishitouji/index.html", "吴氏石头记增删试评本")],
               "wushishitouji": [("参见", "../shitouji/index.html", "脂砚斋重评石头记")]}
# 前作与续作互相链接：简介最后各加一行
for _a, _an, _b, _bn in [("zibuyu", "子不语", "xuzibuyu", "续子不语"),
                         ("guanchang", "官场现形记", "houguanchang", "后官场现形记"),
                         ("guanchang", "官场现形记", "zuijinguanchang", "最近官场秘密史"),
                         ("ershinian", "二十年目睹之怪现状", "jinshehui", "近世社会龌龊史"),
                         ("sanxiawuyi", "三侠五义", "xiaowuyi", "小五义"),
                         ("laocanyouji", "老残游记", "laocanyoujixuji", "老残游记续集"),
                         ("xuanguailu", "玄怪录", "xuxuanguailu", "续玄怪录"),
                         ("xiaodehao1", "笑得好初集", "xiaodehao2", "笑得好二集"),
                         ("jiuweigui", "九尾龟", "xujiuweigui", "九尾龟续集"),
                         ("haishangfanhuameng", "海上繁华梦", "xuhaishangfanhuameng", "续海上繁华梦"),
                         ("chuke", "初刻拍案惊奇", "erke", "二刻拍案惊奇"),
                         ("yanyibian", "艳异编", "yanyibianxuji", "艳异编续集"),
                         ("hongloumeng", "红楼梦（俞平伯评点）", "buhongloumeng", "补红楼梦"),
                         ("hongloumeng", "红楼梦（俞平伯评点）", "qilouchongmeng", "绮楼重梦")]:
    TIJIE_LINKS.setdefault(_a, []).append(("续作", f"../{_b}/index.html", _bn))
    TIJIE_LINKS.setdefault(_b, []).append(("前作", f"../{_a}/index.html", _an))

# 新石头记借《红楼梦》人物另写新事，非续书，只作“参见”
TIJIE_LINKS.setdefault("xinshitouji", []).append(("参见", "../hongloumeng/index.html", "红楼梦（俞平伯评点）"))

# 笑得好的网传版本：与初集、二集各只作“参见”
for _k, _n, _w, _wn in [("xiaodehao1", "笑得好初集", "xiaodehao1w", "笑得好初集·网传版本"), ("xiaodehao2", "笑得好二集", "xiaodehao2w", "笑得好二集·网传版本")]:
    TIJIE_LINKS.setdefault(_k, []).append(("参见", f"../{_w}/index.html", _wn + "（底本之外的网传文字）"))
    TIJIE_LINKS.setdefault(_w, []).append(("参见", f"../{_k}/index.html", _n + "（底本）"))

# 搜神后记题名承搜神记、体例相近，但作者并非干宝（旧题陶潜实为托名），不算严格的前后作，只作“参见”
TIJIE_LINKS.setdefault("soushenji", []).append(("参见", "../soushenhouji/index.html", "搜神后记（体例相近的后出之书，非干宝所作）"))
TIJIE_LINKS.setdefault("soushenhouji", []).append(("参见", "../soushenji/index.html", "搜神记（题名所承的志怪书）"))

# 剪灯余话是李昌祺仿剪灯新话之作，不是瞿佑自己的续篇，只作“参见”
TIJIE_LINKS.setdefault("jiandengxinhua", []).append(("参见", "../jiandengyuhua/index.html", "剪灯余话（李昌祺仿作，非瞿佑所作）"))
TIJIE_LINKS.setdefault("jiandengyuhua", []).append(("参见", "../jiandengxinhua/index.html", "剪灯新话（所仿之书）"))

# 三言二拍：首页一个条目，点进去分三言、二拍，再进去才是各书
COLLECTIONS = {
    "fojiaodianji": {
        "title": "佛教典籍", "author": "汉译佛经、禅宗典籍", "children": ["jingangjing", "xinjing", "liuzutanjing", "zhaozhouyulu", "wuliangshoujing", "amituojing", "dabanruojing"],
        "home_intro": "汉译佛经与禅宗典籍，配逐句白话与详注：《金刚般若波罗蜜经》（鸠摩罗什译）、《般若波罗蜜多心经》（玄奘译）、《六祖坛经》（惠能）、《赵州和尚语录》（从谂）、《佛说无量寿经》（康僧铠译）、《佛说阿弥陀经》（鸠摩罗什译）；另收《大般若波罗蜜多经》（玄奘译，六百卷）。",
        "intro": "这里收汉译佛经和禅宗典籍，每部都附逐句白话、题解和尽量详细的注释（梵语原词、佛教名相与义理脉络）。目前收七部：《佛说阿弥陀经》（后秦鸠摩罗什译，约二千字，净土三经中最短、流传最广的一部，劝人执持名号、一心不乱而求往生），《佛说无量寿经》（曹魏康僧铠译，分上下卷，讲法藏比丘发四十八愿、建成极乐净土与往生的次第，是净土宗的根本经典之一），《赵州和尚语录》（唐赵州从谂禅师语录，文远记录，三卷加偈颂、行状，是“吃茶去”“庭前柏树子”等公案的出处），《六祖坛经》（唐惠能说，元宗宝编订的通行本，十品，是禅宗“顿悟见性”的根本典籍），另有三部般若类经典：《金刚般若波罗蜜经》（姚秦鸠摩罗什译，约六千字）和《般若波罗蜜多心经》（唐玄奘译，二百六十字）两部配逐句白话与详注，《大般若波罗蜜多经》（唐玄奘译，六百卷）篇幅宏大，是《般若经》的全本。前两部同属《般若经》系统，核心都是“空”与“不住相”：《金刚经》以问答展开，《心经》则是它的精要浓缩。原文据维基文库录入，未据藏经影印本逐字校勘。",
    },
    "xiaodehaochu": {
        "title": "笑得好初集", "author": "［清］石成金", "children": ["xiaodehao1", "xiaodehao1w"],
        "home_intro": "清石成金编的笑话集《笑得好》初集：自叙、题辞与八十则笑话，每则后附评语，劝人改过；另列网传版本的文字。",
        "intro": "《笑得好》是清初扬州石成金（字天基，约1660—约1739）编的笑话集，分初集、二集。作者在自叙里说，正言人听了想睡，笑话却人人爱听，所以用笑话来“怵”人，让读的人闻笑生愧，改过向善；每则笑话后都缀有一段点破讽意的评语。初集据维基文库收录的刻本整理，校勘脚注已就地并入正文；底本之外的网传文字单列为“网传版本”。",
    },
    "xiaodehaoer": {
        "title": "笑得好二集", "author": "［清］石成金", "children": ["xiaodehao2", "xiaodehao2w"],
        "home_intro": "清石成金编的笑话集《笑得好》二集：题辞与三十余则笑话，每则后附评语，劝人改过；另列网传版本的文字。",
        "intro": "《笑得好》二集是石成金继初集之后编的又一部笑话集，体例相同：每则笑话先标明所笑的对象，再附评语点破讽意，部分改编自潘游龙、刘元卿、江盈科等人的笑话。二集据维基文库收录的刻本整理，校勘脚注已就地并入正文；底本之外的网传文字单列为“网传版本”。",
    },
    "sanyanerpai": {
        "title": "三言二拍", "author": "［明］冯梦龙、凌濛初", "children": ["sanyan", "erpai"],
        "home_intro": "明代最有影响的两组白话短篇小说集：冯梦龙的“三言”（喻世明言、警世通言、醒世恒言）和凌濛初的“二拍”（初刻拍案惊奇、二刻拍案惊奇），共五部。",
        "intro": "“三言”“二拍”是明代后期白话短篇小说的两座高峰。冯梦龙搜集整理宋元以来的话本和拟话本，编成“三言”；凌濛初受其启发，自己取材编撰，成了“二拍”。五部书合起来一共收近二百篇故事，写市井商贾、婚姻情爱、官府断案、僧道神怪、侠义友情和因果报应，是了解明代社会与通俗文学的重要材料。下面分“三言”“二拍”两组。",
    },
    "sanyan": {
        "title": "三言", "author": "［明］冯梦龙辑", "parent": "sanyanerpai",
        "children": ["yushimingyan", "jingshitongyan", "xingshihengyan"],
        "card_intro": "冯梦龙编的三部白话短篇小说集：喻世明言、警世通言、醒世恒言，各四十卷（篇），多据宋元话本加工而成。",
        "intro": "“三言”是明末冯梦龙（1574—1646，字犹龙，苏州长洲人）编纂的三部白话短篇小说集：《喻世明言》（原名《古今小说》）、《警世通言》、《醒世恒言》，先后在天启年间刊行，每部四十卷，各收一篇故事，共一百二十篇。其中一部分是宋元旧话本，一部分经过冯梦龙的修订加工，另有一些是他自己的拟作。书名里的“明”“通”“恒”三字，取的是“明言、通言、恒言”，都带有劝世醒世的用意，题材遍及爱情婚姻、商贾世情、官府断案、友情义侠和神仙鬼怪。",
    },
    "erpai": {
        "title": "二拍", "author": "［明］凌濛初", "parent": "sanyanerpai",
        "children": ["chuke", "erke"],
        "card_intro": "凌濛初编撰的两部白话短篇小说集：初刻拍案惊奇、二刻拍案惊奇，各四十卷，故事多取材于笔记史传与时事。",
        "intro": "“二拍”是明末凌濛初（1580—1644，字初成，号即空观主人，浙江乌程人）仿“三言”编撰的两部白话短篇小说集：《初刻拍案惊奇》刊于崇祯元年（1628）前后，《二刻拍案惊奇》继之，各四十卷。与“三言”多改编旧话本不同，二拍的大部分故事是凌濛初从笔记、史传和时事里取材自撰的，多写商人发迹、婚姻诉讼和僧道奇闻。《二刻》最后一卷是杂剧，不是小说。",
    },
}
COLLECTION_OF = {}
for _k, _c in COLLECTIONS.items():
    for _child in _c["children"]:
        COLLECTION_OF[_child] = _k
PARENT_CRUMBS = {}      # 书 slug → 它上面各层目录的面包屑（从外到内）；href 相对于 books/<书>/
for _child, _k in COLLECTION_OF.items():
    _chain, _cur = [], _k
    while _cur:
        _chain.append((COLLECTIONS[_cur]["title"], f"../{_cur}/index.html"))
        _cur = COLLECTIONS[_cur].get("parent")
    PARENT_CRUMBS[_child] = _chain[::-1]


def top_crumbs(slug, r):
    return [("古典文库", r + "index.html")] + PARENT_CRUMBS.get(slug, [])


INTRO_ED_CASE = {"mutianzi"}


def intro_html(slug):
    """目录页简介：维基文库标题下有介绍则用之，否则同首页简介；按换行分段。"""
    text = (BOOK_INTRO[slug] if slug == "hongloumeng" else WIKI_INTRO.get(slug, {}).get("text")) or BOOK_INTRO[slug]      # 红楼梦已改用俞平伯评点本，不再用维基文库的“不包括批语”简介
    fmt = ed_plain if POETRY.get(slug, {}).get("original_only") else (lambda h: ed_html(h, [False]))  # 仅“只整理原文”的书去尖括号
    if slug in INTRO_ED_CASE:      # 简介里编者的“案：……”按语显示为小字灰体
        base = fmt
        fmt = lambda h: re.sub(r"( 案：.*)$", r'<span class="ed">\1</span>', base(h))
    out = "".join(f'<p class="intro">{fmt(esc(x))}</p>' for x in text.split("\n") if x.strip())
    # 全书题解（src/<slug>/tijie）不另立页面，接在简介之后，每段以“主题。”领起
    path = _src(slug) / "tijie" / "01.txt"
    if path.exists():
        for para in parse_poems([path])[0]["intro"][:2]:       # 只留前两段，去掉“主题。”标题，并入简介
            head, sep, rest = para.partition("。")
            out += f'<p class="intro tijie">{esc(rest if sep else para)}</p>'
    for label, url, *shown in TIJIE_LINKS.get(slug, []):
        out += f'<p class="intro tijie"><strong>{esc(label)}：</strong><a href="{esc(url)}">{esc(shown[0] if shown else url)}</a></p>'
    return out


CIRC = re.compile(r"([\u2460-\u2473\u3251-\u325f]+)")
CIRC1 = re.compile(r"[\u2460-\u2473\u3251-\u325f]")
CIRC_LEAD = re.compile(r"^([\u2460-\u2473\u3251-\u325f])\s*")


def circ_num(c):
    """①→1 … ⑳→20，㉑→21 …"""
    return ord(c) - 0x2460 + 1 if c <= "\u2473" else ord(c) - 0x3251 + 21


def ed_html(h, state):
    """〈…〉是编者夹注：包进 .ed（小字灰色）；夹注跨句时在每句内各自闭合、续开。state 是长度 1 的列表，记录是否仍在夹注内。"""
    if "〈" not in h and "〉" not in h and not state[0]:
        return h
    out = ['<span class="ed">'] if state[0] else []
    prev = ""
    for c in h:       # state[0] 是夹注嵌套深度（〈…〈…〉…〉 里层不另开 span）
        pc, prev = prev, c
        if c == "〈" and pc == "■":     # “■〈…〉”是原站对缺字的造字描述，不是夹注，照字面显示
            out.append(c)
        elif c == "〈":
            if not state[0]:
                out.append('<span class="ed">')
            out.append('<i class="br">〈</i>'); state[0] = int(state[0]) + 1       # 尖括号留在文本里（保持原文），但不显示
        elif c == "〉" and state[0]:
            out.append('<i class="br">〉</i>'); state[0] = int(state[0]) - 1
            if not state[0]:
                out.append("</span>")
        else:
            out.append(c)
    if state[0]:
        out.append("</span>")
    return "".join(out)


def ed_plain(h):
    """标题、目录、简介里的〈…〉小注：去掉尖括号，只留小字灰体。"""
    return ed_html(h, [False]).replace("〈", "").replace("〉", "")


def title_h(t):
    """标题（目录条目、页标题）：转义后，〈…〉小注去掉尖括号、显示为小字灰体。"""
    return ed_plain(esc(t))


def poem_orig(text):
    out = []
    for i, part in enumerate(CIRC.split(esc(text))):
        out.append(f"<sup>{part}</sup>" if i % 2 else part.replace("/", "<br>"))
    return "".join(out)


def parse_poems(paths):
    sections = []
    cur = None
    for path in paths:
        for ln in path.read_text(encoding="utf8").splitlines():
            ln = ln.rstrip()
            if not ln.strip():
                continue
            if ln.startswith("# "):
                cur = {"title": ln[2:].strip(), "intro": [], "chunks": []}
                sections.append(cur)
            elif ln.startswith("题解："):
                cur["intro"].append(ln[3:].strip())
            elif ln.startswith("原："):
                if "||" in ln:
                    o, t = (x.strip() for x in ln[2:].split("||", 1))
                else:
                    o, t = ln[2:].strip(), None
                cur["chunks"].append({"o": o, "t": t, "notes": []})
            elif ln.startswith("诗："):
                if "||" in ln:      # 带白话的诗行：居中显示，逐句悬浮白话
                    o, t = (x.strip() for x in ln[2:].split("||", 1))
                    cur["chunks"].append({"o": o, "t": t, "verse": True, "notes": []})
                else:
                    cur["chunks"].append({"o": ln[2:].strip(), "t": None, "verse": True, "notes": []})
            elif ln.startswith("图题："):
                cur["chunks"].append({"o": ln[3:], "t": None, "diagram": True, "notes": []})
            elif ln.startswith("图行："):
                last = cur["chunks"][-1]
                assert last.get("diagram"), (path, "图行没有图题")
                last["o"] += "\n" + ln[3:]
            elif ln.startswith("表题："):
                cur["chunks"].append({"tbl": {"cap": ln[3:].strip(), "head": None, "rows": []}, "notes": []})
            elif ln.startswith("表头："):
                last = cur["chunks"][-1] if cur["chunks"] else None
                if last and "tbl" in last and last["tbl"]["head"] is None and not last["tbl"]["rows"]:
                    last["tbl"]["head"] = ln[3:].split("｜")
                else:
                    cur["chunks"].append({"tbl": {"cap": "", "head": ln[3:].split("｜"), "rows": []}, "notes": []})
            elif ln.startswith("表行："):
                if not cur["chunks"] or "tbl" not in cur["chunks"][-1]:      # 无题无头的表：由首行表行开表
                    cur["chunks"].append({"tbl": {"cap": "", "head": None, "rows": []}, "notes": []})
                cur["chunks"][-1]["tbl"]["rows"].append(ln[3:].split("｜"))
            elif ln.startswith("注原："):      # 照录原站注释：一行一条，不再拆分
                cur["chunks"][-1]["notes"].append(ln[3:].strip())
            elif ln.startswith("注："):
                cur["chunks"][-1]["notes"].extend(split_notes(ln[2:].strip()))
            else:
                raise ValueError(f"{path}: 无法解析：{ln}")
    return sections


YEAR_LEAD = re.compile(r"^((?:宋|金)?(?:徽宗|钦宗|高宗|孝宗|光宗|宁宗)?(?:宣和|靖康|建炎|绍兴|隆兴|乾道|淳熙|绍熙|庆元|嘉泰|开禧|嘉定)?(?:[一二三四五六七八九十]+|元)年(?:[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]?)?)")      # 瓯北诗话·陆放翁年谱的纪年
DRAMA = re.compile(r"(〔[^〕]*〕|【[^】]*】)")
# 只有题解与注释、不设白话的书（原文本身是白话或半白话）
NOTES_ONLY = {"wushishitouji", "yunyuyuan", "xuehongleishi", "leizhuyuan", "xujiuweigui", "yulihun", "hutushijie", "zhandiyinghualu", "xuhaishangfanhuameng", "haishangfanhuameng", "shiweigui", "nieyuanjing", "xinshitouji", "zhenzhubo", "huanhaishengchenlu", "damabian", "taixianmangao", "wenmingxiaoshi", "huodiyu", "zhongguoxianzaiji", "jinshinianguaixianzhuang", "huanhai", "xiaodehao1w", "xiaodehao2w", "guosetianxiang", "taowuxianping", "dongduji", "xiaodehao1", "xiaodehao2", "huanxiyuanjia", "dongyouji", "xiaozan", "qingpingshantang", "yinshuici", "yujiaoli", "pingshanlengyan", "haoqiuzhuan", "shenghuameng", "wudaishipinghua", "jiaohongji", "fengshenyanyi", "dongzhoulieguozhi", "qingshi", "gujintangai", "sanxiawuyi", "liushizhongqu", "jiandengxinhua", "jiandengyuhua", "xingshiyinyuan", "guwangyan", "huayuehen", "haishanghualiezhuan", "qiludeng", "wutongyu", "hangongqiu", "jianfubei", "qingshanlei", "wangcandenglou", "likuifujing", "kanqiannu", "qiuhuxiqi", "chenzhoudimi"}
STAGE_BOOKS = {"changshengdian", "xixiangji", "taohuashan", "qiangtoumashang", "qiannulihun", "guanhanqing", "zhaoshigu", "wutongyu", "hangongqiu", "jianfubei", "qingshanlei", "wangcandenglou", "likuifujing", "kanqiannu", "qiuhuxiqi", "chenzhoudimi", "mudanting", "liushizhongqu"}
# 科白、脚色用圆括号标注的剧本（桃花扇，以及维基文库上一批元杂剧、六十种曲）：括号内同样显示为小字灰体
PAREN_STAGE_BOOKS = {"taohuashan", "jianfubei", "likuifujing", "kanqiannu", "qiuhuxiqi", "wangcandenglou", "chenzhoudimi", "liushizhongqu"}
# 姑妄言：行内批语【…】
GUJIN_COMMENT = re.compile(r"(〔[^〕]*〕)")      # 古今笑（原名古今谭概）：各部小序“〔子犹曰：……〕”
GUWANG_BATCH = re.compile(r"(【[^】]*】)")
# 花月痕：〔曲牌〕、（科白）以及“《金缕曲》一阕云”式的词牌
HUAYUE_DRAMA = re.compile(r"(〔[^〕]*〕|\([^()]*\)|（[^（）]*）|《[^》]{2,6}》(?=词?一?[阕首]|词云|词曰))")
PEACH_DRAMA = re.compile(r"(〔[^〕]*〕|【[^】]*】|\([^()]*\)|（[^（）]*）)")
ERKE_STAGE = re.compile(r"(〈（[^〉]*）〉|〔[^〕]*〕|【[^】]*】)")
PEACH_TUNES = {"鹧鸪天", "皂罗袍"}
WESTERN_STAGE = re.compile(r"扮|科|(?:云|唱|下|上|上开|上去|念|念曰|白|了|坐|叫|起发)$")
WESTERN_STAGE_EXTRA = {"洁叫了，住", "红见仆人", "见夫人", "歌曰"}


def _verse_like(o):
    return len(o) >= 8 and "“" not in o and "”" not in o and all(len(x) <= 9 for x in re.split(r"[，。！？；、]", o))


def _lyric_like(o):
    """曲词：分句平均不超过 9 字。"""
    parts = [x for x in re.split(r"[，。！？；、]", o) if x]
    return len(o) >= 8 and len(parts) >= 3 and sum(map(len, parts)) / len(parts) <= 9


def hyh_verse(o, prev_poem=False):
    """花月痕：书中的诗多以“…”引出，首行带引号，通用的 is_poem 认不全。整段是五言或七言诗句（至少两句，或紧接在诗行之后）才居中。"""
    t = o.strip().lstrip("“‘").rstrip("”’")
    if not 5 <= len(t) <= 64 or re.search(r"[“”：（）〔〕]", t):
        return False
    clauses = [x for x in re.split(r"[，。！？；、]", t) if x]
    return (len(clauses) >= 2 or prev_poem) and all(len(x) in (5, 7) for x in clauses)


def is_poem(o, prev, prev_poem=False, nxt=""):
    """红楼梦等：诗词曲联在原文里没有单独标记。以“/”分行的短行段落，紧接在“念道：”“联云：”“正是：”等引语之后的无引号短段，
    紧接在诗行之后的无引号短段，以及曲牌名（短标题，后面紧跟曲词），视为诗歌（含对联、曲），页面居中。“下回分解”之类的回末套语不算。"""
    segs = o.split("/")
    if len(segs) > 1:
        if "下回" in o or re.search(r"[道曰笑说][：:]“", o):
            return False
        return max(len(re.sub(r"\s*[—―]+.*$", "", x)) for x in segs) <= 40
    if len(o) <= 10 and not re.search(r"[，。！？；：“”、]", o) and nxt and "/" not in nxt and _lyric_like(nxt):
        return True    # 曲牌名
    if prev_poem and len(o) <= 200 and not re.search(r"却说|且说|话说|看官|只见|当下", o) and _lyric_like(o) and len(prev) <= 10 and not re.search(r"[，。！？；：“”、]", prev):
        return True    # 曲牌名之后的曲词
    if len(o) >= 60 or "“" in o or "”" in o or "下回" in o or "且听" in o:
        return False
    if prev and re.search(r"(诗|词|曰|云|歌|赞|联|道|是|如|念|唱)[：:—]+$", prev):
        return True
    return prev_poem and bool(re.search(r"[，。！？；]$", o)) and all(len(x) in (5, 7) or "兮" in x for x in re.split(r"[，。！？；]", o) if x)


def _verse_seg(x):
    return (len(x) <= 40 and re.search(r"[，。！？；]$", x) and not re.search(r"[“”‘’「」『』：]", x)
            and "下回" not in x and all(4 <= len(y) <= 9 for y in re.split(r"[，。！？；]", x) if y))


def split_poem_runs(o):
    """正文里夹着的整行诗（连续两行以上，如回首诗、回末对联）：返回 [(是否诗, 文本), ...]；没有则 None。"""
    segs = o.split("/")
    flags = [bool(_verse_seg(x)) for x in segs]
    out, i = [], 0
    while i < len(segs):
        j = i
        while j < len(segs) and flags[j] == flags[i]:
            j += 1
        out.append([flags[i] and j - i >= 2, "/".join(segs[i:j])])
        i = j
    merged = []
    for isp, t in out:
        if merged and merged[-1][0] == isp:
            merged[-1][1] += "/" + t
        else:
            merged.append([isp, t])
    return merged if any(m[0] for m in merged) and len(merged) > 1 else None


_ORPHAN = re.compile(r"[\s…⋯□.。)）」』’”〉：；，、！？\]〕]*")


def sent_units(text):
    """切句；只剩标点、省略号或缺字符的残片，并入上一句（与 split_pairs 的配对一致）。"""
    sents = []
    for s in split_sents(text):
        if sents and _ORPHAN.fullmatch(s):
            sents[-1] += s
        else:
            sents.append(s)
    return sents


def drama_html(text, stage_book=None):
    out = []
    pattern = GUJIN_COMMENT if stage_book == "gujintangai" else GUWANG_BATCH if stage_book in ("guwangyan", "hongloumeng") else HUAYUE_DRAMA if stage_book == "huayuehen" else PEACH_DRAMA if stage_book in PAREN_STAGE_BOOKS else {"erke": ERKE_STAGE}.get(stage_book, DRAMA)
    for i, part in enumerate(pattern.split(text)):
        if i % 2:
            label = part[1:-1].strip()
            tune = part.startswith("【") or (stage_book == "erke" and part.startswith("〔"))
            if stage_book == "xixiangji" and tune:
                tune = not (WESTERN_STAGE.search(label) or label in WESTERN_STAGE_EXTRA)
            elif stage_book in ("guwangyan", "gujintangai", "hongloumeng"):      # 行内批语、小序整体为小字灰体
                tune = False
            elif stage_book == "huayuehen":      # 书中穿插的曲：〔曲牌〕为曲牌，（…）为科白
                tune = part.startswith(("〔", "《"))
            elif stage_book == "taohuashan":
                tune = tune or label in PEACH_TUNES or bool(re.fullmatch(r"鼓词[一二三四五六七八九十]+", label))
            cls = "cp" if tune else "sd"
            label_html = esc(part).replace("/", "<br>") if stage_book else esc(part)
            if stage_book == "gujintangai":      # 〔〕留在文本里（保持原文），但不显示
                label_html = f'<i class="br">〔</i>{esc(part[1:-1])}<i class="br">〕</i>'
            out.append(f'<span class="{cls}">{label_html}</span>')
        else:
            out.append(esc(part).replace("/", "<br>"))
    return "".join(out)


def circ_sup(h, on):
    """原站正文里的圆圈数字注号（①②…）显示为上标。"""
    return CIRC1.sub(lambda m: f'<sup class="n" data-n="{circ_num(m.group())}"></sup>', h) if on else h


def table_html(t):
    def cell(tag, c):
        return f"<{tag}>" + "<br>".join(esc(x) for x in c.split("／")) + f"</{tag}>"
    head = ""
    if t["head"]:
        head = "<thead><tr>" + "".join(cell("th", c) for c in t["head"]) + "</tr></thead>"
    body = "".join("<tr>" + "".join(cell("td", c) for c in r) + "</tr>" for r in t["rows"])
    cap = f"<h4 class=\"tcap\">{esc(t['cap'])}</h4>" if t["cap"] else ""
    return f'{cap}<div class="biao-wrap"><table class="biao{" biao-n" if len(t["rows"][0] if t["rows"] else []) >= 10 else ""}">{head}<tbody>{body}</tbody></table></div>'


toc_written = set()
_N = "[0-9０-９一二三四五六七八九十百零〇两]"
_UNIT = {"部分": "部"}
_SUB_FIRST = re.compile(rf"^第{_N}+(部分|[部编卷篇集辑章回话讲课节幕场段])")
_SUB_LEAD = re.compile(rf"^([卷部编篇]){_N}+")
_SUB_NUMBERED = re.compile(rf"^({_N}+|[IVXLivxl]+)(?:[、．.]|\s|$)")


def sub_kind(t):
    """标题的“样式”：第#章、第#部、一（中文序号）、1（阿拉伯序号）……；没有编号的标题归为 u。"""
    m = _SUB_FIRST.match(t)
    if m:
        return "第#" + _UNIT.get(m.group(1), m.group(1))
    m = _SUB_LEAD.match(t)
    if m:
        return m.group(1) + "#"
    m = _SUB_NUMBERED.match(t)
    if m:
        c = m.group(1)[0]
        return "ar" if c in "0123456789０１２３４５６７８９" else "ro" if c in "IVXLivxl" else "cn"
    return "u"


def sub_pure(t):
    return bool(re.fullmatch(rf"(?:{_N}+|[IVXLivxl]+)[、．.]?", t))


_PART_KINDS = {"第#部", "第#编", "第#卷", "第#篇", "卷#", "部#", "编#", "篇#"}
_TAIL_TITLE = re.compile(r"^(?:结语|结论|后记|跋|附录|尾声|致谢|余论|代跋|译后记|注释|参考文献|索引)")


def infer_sub_depths(titles):
    """按各节标题出现的先后推导每个标题的层级（返回与 titles 等长的列表）：新样式出现时，作为前一个样式的下一级；
    出现过的样式再出现，回到它那一级。无编号标题通常是顶层（序、后记等）；
    但出现在“第N部分”之类分部标题之后的无编号标题，是该部的下一级，直到下一个分部或结语、附录等篇末部分；
    紧跟在无编号标题后的单纯序号（一、二、三）才作它的下一级。"""
    depth, stack, part, out = {}, [], None, []
    for t in titles:
        k = sub_kind(t)
        if k == "u":
            if part and not _TAIL_TITLE.match(t):
                out.append(depth[part] + 1)
                continue
            stack, part = ["u"], None
            depth.setdefault("u", 1)
            out.append(1)
            continue
        if k in stack:
            del stack[stack.index(k) + 1:]
        else:
            if stack and stack[-1] == "u" and not sub_pure(t):
                stack = []
            stack.append(k)
        depth.setdefault(k, len(stack))
        out.append(depth[k])
        if k in _PART_KINDS:
            part = k
    return out


def sub_toc_html(items, numeric):
    """左侧目录里当前页的小目录。items=[(节序号, 显示html, 原标题)]。
    层级由 infer_sub_depths 按本页各节标题的先后顺序推出（一个目录页常是独立的一部书，不跨页推）；每深一层缩进一级、字号再小一级；
    全是数字或没有层级的小目录仍按原来的平铺。"""
    flat = (f'<ul class="sub{" num" if numeric else ""}">' + "".join(f'<li><a href="#e{k}">{h}</a></li>' for k, h, _t in items) + "</ul>")
    if numeric:
        return flat
    ds = infer_sub_depths([t for _k, _h, t in items])
    rank = {d: i + 1 for i, d in enumerate(sorted(set(ds)))}      # 本页只用到的层级，压成连续的 1、2、3…
    if len(rank) < 2:
        return flat
    root, stack = [], []
    for (k, h, t), d in zip(items, ds):
        node = {"k": k, "h": h, "n": sub_pure(t), "d": rank[d], "c": []}
        while stack and stack[-1]["d"] >= node["d"]:
            stack.pop()
        (stack[-1]["c"] if stack else root).append(node)
        stack.append(node)

    def render(nodes, cls):
        if nodes and all(x["n"] and not x["c"] for x in nodes):
            cls = "num"
        return f'<ul class="{cls}">' + "".join(f'<li><a href="#e{x["k"]}">{x["h"]}</a>' + (render(x["c"], "lv") if x["c"] else "") + "</li>" for x in nodes) + "</ul>"
    return render(root, "sub")


TOC_JS = """(function(){var D=__DATA__;var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
"""


def overlay_notes(bslug, slug, secs):
    """白话小说（只有原文的几十部）的自撰题解与注释：sources/<书>/notes/<页>.json = {"题解": "…", "注": ["词语：解释", ...]}。
    每条注挂到原文里含该词语的段（从上一条所在段起往后找，找不到再从头找），所以注的顺序最好随原文顺序。"""
    f = ROOT / "sources" / bslug / "notes" / f"{slug}.json"
    if not f.exists():
        return
    d = json.loads(f.read_text(encoding="utf8"))
    guide = [g.strip() for g in d.get("题解", "").split("\n") if g.strip()]
    assert guide, (bslug, slug, "缺题解")
    secs[0]["intro"].extend(guide)
    chunks = [c for s_ in secs for c in s_["chunks"] if "tbl" not in c]
    i = 0
    for note in d.get("注", []):
        word = note.split("：", 1)[0].strip() if "：" in note else ""
        assert word, (bslug, slug, "注格式应为“词语：解释”", note[:20])
        for k in list(range(i, len(chunks))) + list(range(0, i)):
            if word in chunks[k]["o"].replace("/", ""):
                chunks[k]["notes"].extend(split_notes(note.strip()))
                i = k
                break
        else:
            raise AssertionError((bslug, slug, "注的词语不在本回原文里", word))


def relocate_notes(bslug, secs):
    """注释词语不在所属段、却在同页别的段里出现时，把注释挪到出现该词语的段（由近及远，最远 8 段），
    免得记号被丢到本段段尾。词语在本段白话里、或词语太短（单字）的不挪。"""
    chunks = [c for s_ in secs for c in s_["chunks"] if "o" in c]

    def view(c):
        return re.sub(r"【[^】]*】", lambda m_: "\x00" * len(m_.group()), c["o"]) if bslug == "hongloumeng" else c["o"]
    for ci, c in enumerate(chunks):
        keep = []
        for n in c["notes"]:
            terms = _note_terms(n)
            if not terms or len(terms[0]) < 2 or _locate_note([view(c)], n, 0, 0) is not None or (c.get("t") and any(t in c["t"] for t in terms)):
                keep.append(n)
                continue
            for k in [x for d_ in range(1, 9) for x in (ci + d_, ci - d_) if 0 <= x < len(chunks)]:        # 先后文、后前文，由近及远，最远 8 段
                if _locate_note([view(chunks[k])], n, 0, 0) is not None:
                    chunks[k]["notes"].append(n)
                    break
            else:
                keep.append(n)
        c["notes"] = keep


def overlay_gloss(bslug, slug, secs):
    """给只有原文页的书叠加逐句白话：sources/<书>/gloss/<页>__<起始段号>.json = {"start": 起始段号, "白话": ["句白话¦句白话", ...]}，
    每个元素对应该页第 start+k 个原文段（段序同 tools/gloss_book.py show 所列），段内每个以。！？；结束的原文句对应一句，¦ 分隔。"""
    d = ROOT / "sources" / bslug / "gloss"
    files = sorted(d.glob(f"{slug}__*.json")) + ([d / f"{slug}.json"] if (d / f"{slug}.json").exists() else [])
    if not files:
        return
    chunks = [c for s_ in secs for c in s_["chunks"] if "tbl" not in c]
    for f in files:
        data = json.loads(f.read_text(encoding="utf8"))
        start = data.get("start", 0)
        for k, tr in enumerate(data["白话"]):
            c = chunks[start + k]
            sents, parts = split_sents(c["o"]), tr.split("¦")
            assert len(parts) == len(sents) and all(x.strip() for x in parts), (bslug, slug, start + k, "句数", len(sents), len(parts))
            assert [o for o, _t in split_pairs(c["o"], tr)] == sents, (bslug, slug, start + k, "会退回整段悬浮")
            c["t"] = tr


def build_poetry(bslug, spec):
    r = "../../"
    base = _src(bslug)
    btitle = spec["title"]
    pages = []
    for slug, title in spec["pages"]:
        if slug is None:
            pages.append((None, title, []))
            continue
        files = sorted((base / slug).glob("*.txt")) if (base / slug).exists() else []
        pages.append((slug, title, files))
    avail = [i for i, (_, _, f) in enumerate(pages) if f]
    cells, total = [], 0
    mulu_items, mulu_h1, mulu_n, mulu_ver, mulu_on = [], "", 0, 0, False      # 红楼梦：目录里回目下的俞校，在索引页用上标和注释列出（每组回目一个注释下拉框）

    def mulu_block():
        nonlocal mulu_items, mulu_ver
        if not mulu_items:
            return ""
        mulu_ver += 1
        html_ = ('<button class="note-btn" type="button" aria-expanded="false" aria-controls="mulu-notes%d"><span class="caret">▸</span> ' % mulu_ver
                 + f'注释（{len(mulu_items)}）</button><ul class="notes plain src" id="mulu-notes{mulu_ver}" hidden>'
                 + "".join(f'<li data-n="{n_}">{esc(x)}</li>' for n_, x in mulu_items) + "</ul>")
        mulu_items = []
        return html_
    if bslug == "hongloumeng" and (ROOT / "sources/hongloumeng/mulu_notes.json").exists():
        _mulu = json.loads((ROOT / "sources/hongloumeng/mulu_notes.json").read_text(encoding="utf8"))
        mulu_by_ch = {n["ch"]: n for n in _mulu["notes"]}
        mulu_n, mulu_on = 1, True
        mulu_items.append((1, f'{_mulu["title"]["label"]}：{_mulu["title"]["text"]}'))
        mulu_h1 = '<sup class="n" data-n="1"></sup>'
    for i, (slug, title, files) in enumerate(pages):
        if slug is None:
            wide = ' style="grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))"' if spec.get("wide_index") else ""
            cells.append(f'</ul>{mulu_block()}<h3 class="grp">{esc(title)}</h3><ul class="vols"{wide}>')
            continue
        if not files:
            status = "阙" if slug in spec.get("missing_slugs", ()) else "亡" if slug in spec.get("lost_slugs", ()) else "待整理"
            cells.append(f'<li class="todo"><span>{esc(title)}<small>{status}</small></span></li>')
            continue
        secs = parse_poems(files)
        overlay_notes(bslug, slug, secs)
        overlay_gloss(bslug, slug, secs)
        relocate_notes(bslug, secs)
        _SPLIT_CFG["mask_notes"] = bslug == "hongloumeng"
        stage_book = bslug if bslug in STAGE_BOOKS and (bslug != "taohuashan" or slug.startswith("p")) else None
        if (bslug, slug) == ("erke", "040"):
            stage_book = bslug
        paragraph_style = "dr" if stage_book or not spec.get("prose") else ({"huayuehen": "nv sdi", "guwangyan": "nv gwy", "gujintangai": "nv sdi", "hongloumeng": "nv sdi"}.get(bslug, "nv"))
        dstyle = stage_book or (bslug if bslug in ("huayuehen", "guwangyan", "gujintangai", "hongloumeng") else None)      # 花月痕：正文里穿插的曲牌、科白也显示为小字灰体
        nchunk = sum(1 for s in secs for c in s["chunks"] if "tbl" not in c)
        total += len(secs) if spec.get("count_entries") else nchunk
        cnt = (spec["count"](secs) if "count" in spec else
               (None if spec.get("no_count") else (len(secs), spec.get("unit2", spec.get("unit", "节")))))
        small = f"<small>{cnt[0]}{cnt[1]}</small>" if cnt and cnt[0] > 1 else ""
        index_label = spec.get("page_options", {}).get(slug, {}).get("index_label")
        if index_label:
            small = f"<small>{esc(index_label)}</small>"
        mark = ""
        if mulu_on and slug.isdigit() and int(slug) in mulu_by_ch:
            _n = mulu_by_ch[int(slug)]
            mulu_n += 1
            mulu_items.append((mulu_n, f'{_n["label"]}：{_n["text"]}'))
            mark = f'<sup class="n" data-n="{mulu_n}"></sup>'
        cells.append(f'<li class="ok"><a href="{slug}.html">{title_h(title)}{small}</a>{mark}</li>')
        uid = 0
        body_secs = []
        for si, sec in enumerate(secs, 1):
            parts = [f'<section class="entry" id="e{si}">']
            multi = len(secs) > 1 or bool(spec.get("sub_single"))      # 选本：卷内只有一篇也列子目录条目、正文加子标题
            au_html = ""
            if spec.get("byline_heading") and sec["chunks"] and "o" in sec["chunks"][0] and re.fullmatch(r"──[^，。！？；：]{1,20}", sec["chunks"][0]["o"]):
                c0 = sec["chunks"].pop(0)      # 篇首单独一行的署名（“──魏禧（冰叔）”）改放标题后，小字灰体；署名的注释并入题解
                au_html = f' <span class="au">{esc(c0["o"][2:])}</span>'
                sec["intro"].extend("作者简介：" + n.split("：", 1)[1] for n in c0["notes"] if "：" in n)
            parts.append(f'<h3>{ed_plain(esc(sec["title"]))}{au_html}</h3>' if multi and sec["title"] != title and not (bslug == "gujintangai" and sec["title"] == "正文") else "")
            head_idx = len(parts) - 1 if parts[-1] else None      # 节标题所在位置：只在标题里出现的词（篇题、作者）的注释，记号标在标题上
            entry_source = spec.get("section_sources", {}).get(slug, {}).get(sec["title"])
            if entry_source:
                label = esc(entry_source.get("label", "维基文库"))
                revision = entry_source.get("revision")
                version = f"（修订版本 {esc(revision)}）" if revision else ""
                credit = f'；原文据<a href="{esc(entry_source["url"])}">{label}</a>{version}'
                if is_wiki_source(entry_source["url"]):
                    credit = f'<span hidden>{credit}</span>'
                parts.append(f'<p class="hint source-note">原署／材料归属：{esc(entry_source["author"])}{credit}。</p>')
            if sec["intro"]:
                uid += 1
                items = "".join(f"<p>{esc(x)}</p>" for x in sec["intro"])
                parts.append(
                    f'<button class="note-btn" type="button" aria-expanded="false" aria-controls="n{uid}">'
                    f'<span class="caret">▸</span> 题解</button><div class="notes intro-box" id="n{uid}" hidden>{items}</div>')
            prev_o, prev_poem = "", False
            ed_state = [False]
            held_cn = []          # 花月痕：曲牌段的注释，并入随后的曲词段
            held_cn_open = False   # 正处在“科白/曲牌 → 曲词”的连排中
            chunks_ = sec["chunks"]
            if head_idx is not None and not spec.get("source_markers"):      # 只在节标题里出现的词（篇题、作者）的注释，集中到节内第一段，记号标在标题上
                text_ch = [c for c in chunks_ if "o" in c and "tbl" not in c and not c.get("diagram")]
                for c in text_ch[1:]:
                    mv = [n for n in c["notes"] if not any(t in c["o"] for t in _note_terms(n)) and any(t in sec["title"] for t in _note_terms(n))]
                    if mv:
                        c["notes"] = [n for n in c["notes"] if n not in mv]
                        text_ch[0]["notes"] = text_ch[0]["notes"] + mv
            for ci, ch in enumerate(chunks_):
                if "tbl" in ch:
                    parts.append(table_html(ch["tbl"]))
                    continue
                if ch.get("diagram"):
                    parts.append(f'<pre class="source-diagram" style="max-width:100%;overflow-x:auto">{esc(ch["o"])}</pre>')
                    continue
                chunk_start = len(parts)
                _tune = lambda c: "o" in c and bool(re.fullmatch(r"〔[^〕]*〕", c["o"].strip()))
                _stage = lambda c: "o" in c and bool(re.fullmatch(r"（[^）]*）", c["o"].strip()))
                # 花月痕：（科白）+〔曲牌〕+曲词 视作同一行：前两者靠左、曲词接其后，注号连续、注释合成一组
                lead_tune = bslug == "huayuehen" and (_tune(ch) or (_stage(ch) and ci + 1 < len(chunks_) and _tune(chunks_[ci + 1])))
                follow_tune = bslug == "huayuehen" and not lead_tune and bool(held_cn_open)
                pg = spec.get("ping_paras", {}).get(slug, 0)
                pg = pg if isinstance(pg, list) else [0, pg]
                pstyle = paragraph_style + (" ping" if pg[0] <= ci < pg[0] + pg[1] else "") + (" tl" if lead_tune else " tn" if follow_tune else "")      # 花月痕：曲牌靠左，曲词接在其后      # 姑妄言：回前卷评，小字灰体
                if bslug == "hongloumeng" and re.fullmatch(r"(?:【[^】]*】)+", ch["o"]):      # 红楼梦：诗句的批语另起一段，宽度同诗句
                    pstyle += " pn"
                src_marks = bool(spec.get("source_markers"))
                if src_marks:
                    anchors, chunk_notes = [], ch["notes"]
                else:
                    anchors, chunk_notes = anchor_notes([re.sub(r"【[^】]*】", lambda m_: "\x00" * len(m_.group()), ch["o"]) if bslug == "hongloumeng" else ch["o"]], ch["notes"], [ch["o"]] if bslug == "hongloumeng" else None)      # 红楼梦：行内批语里的字不作注释词语的定位对象
                at = [a[1] for a in anchors if a is not None]
                tail = sum(1 for a in anchors if a is None)
                hmarks = 0
                if head_idx is not None and tail and not src_marks:      # 节内第一段：段里找不到、但词语出现在节标题里的注释，记号移到标题后
                    un = list(chunk_notes[len(chunk_notes) - tail:])
                    hn = [n for n in un if any(t in sec["title"] for t in _note_terms(n))]
                    if hn:
                        chunk_notes = hn + list(chunk_notes[:len(chunk_notes) - tail]) + [n for n in un if n not in hn]
                        tail -= len(hn)
                        hmarks = len(hn)
                        ANCHOR_STATS["unplaced"] -= len(hn)
                head_target, head_idx = head_idx, None
                is_p = ch.get("verse") or bool(bslug in ("huayuehen", "chanzhenyishi") and hyh_verse(ch["o"], prev_poem)) or bool(bslug != "huayuehen" and spec.get("center_poems") and not (bslug == "hongloumeng" and not slug.isdigit()) and ch["t"] is None and is_poem(ch["o"], prev_o, prev_poem, chunks_[ci + 1]["o"] if ci + 1 < len(chunks_) and "o" in chunks_[ci + 1] else ""))
                poem = (" poem cen" if bslug in ("taohuashan", "classic_list", "yinshuici", "taoyuanmingji", "shenghuameng", "leizhuyuan") else " poem") if is_p else ""
                prev_o, prev_poem = ch["o"], is_p
                if bslug == "hongloumeng" and slug in ("xuyan", "bianyan") and is_p:      # 序言、弁言里引用的书中语句：与诗词同宽、灰体、靠左
                    pstyle += " qt"
                if ch["t"] is None:
                    runs = split_poem_runs(ch["o"]) if spec.get("center_poems") and not poem and not (bslug == "hongloumeng" and not slug.isdigit()) else None
                    if runs:
                        pos = 0
                        for ri, (isp, txt) in enumerate(runs):
                            end = pos + len(txt)
                            ins = [max(q - pos, 0) for q in at if q <= end]
                            at = [q for q in at if q > end]
                            body = drama_html(mark_text(txt, ins), dstyle)
                            if ri == len(runs) - 1:
                                body += NOTE_MARK * tail
                            parts.append(f'<p class="v {pstyle}{" poem" if isp else ""}">{circ_sup(body, src_marks)}</p>')
                            pos = end + 1
                    else:
                        body = drama_html(mark_text(ch["o"], at), dstyle)
                        if spec.get("ed_notes"):
                            body = ed_html(body, ed_state)
                        body += NOTE_MARK * tail
                        parts.append(f'<p class="v {pstyle}{poem}">{circ_sup(body, src_marks)}</p>')
                else:
                  spans = ""
                  pairs = marked_pairs(ch["o"], ch["t"], at)
                  if pairs is None:        # 极少数对不齐：该段注释记到段末
                      tail += len(at)
                      pairs = split_pairs(ch["o"], ch["t"])
                  if spec.get("unaligned_translation_details") and not has_sentence_pairs(ch):
                      parts.append(f'<p class="v nv">{drama_html(ch["o"])}</p>'
                                   f'<details class="translation-draft"><summary>段落白话</summary>'
                                   f'<p>{esc(ch["t"])}</p></details>')
                      pairs = []
                  if spec.get("strict_pairs"):
                      original_sents = sent_units(ch["o"])
                      if (len(original_sents) != len(ch["t"].split("¦"))
                              or [o.replace(NOTE_MARK, "") for o, _t in pairs] != original_sents):
                          raise ValueError(f"{bslug}/{slug}: 原文与白话必须逐句对应，不能整段回退")
                  year_bold = bslug == "oubeishihua" and sec["title"] == "陆放翁年谱"      # 年谱：每条开头的年份加粗
                  for pi_, (o2, t2) in enumerate(pairs):
                      if o2.startswith("/"):
                          spans += "<br>"
                          o2 = o2[1:]
                      shown = drama_html(o2, dstyle) if dstyle else poem_orig(o2)      # 戏曲：科白、曲牌在悬浮句内也显示为小字灰体
                      if year_bold and pi_ == 0:
                          shown = YEAR_LEAD.sub(lambda m_: f'<b class="yr">{m_.group(1)}</b>', shown, count=1)
                      if not t2 and "〈" in o2 + (ed_state[0] and "〈" or ""):      # 编者小注（如《资治通鉴》校刊）没有白话：不做悬浮，也不与后面的句子连成一个悬浮
                          spans += ed_html(shown, ed_state)
                      else:
                          spans += f'<span class="s" tabindex="0" data-t="{esc(t2)}">{ed_html(shown, ed_state)}</span>'
                  if pairs:
                      spans += NOTE_MARK * tail
                      label = ch["o"].strip() if bslug == "hanfeizi" else ""
                      if bslug == "guanzi" and re.fullmatch(r"右[^，。；：！？]{1,12}", ch["o"].strip()):
                          parts.append(f'<p class="v end-marker">{spans}</p>')
                      elif label == "右经":
                          parts.append(f'<p class="hf-end-marker">{spans}</p>')
                      elif re.fullmatch(r"说[一二三四五六七八九十]+", label):
                          parts.append(f'<h3 class="hf-example-heading">{spans}</h3>')
                      elif bslug in ("wulinjiushi", "changwuzhi", "yuanye"):      # 地名/条目名单列一行加粗，其后的解释缩进，分清层次
                          is_name = len(ch["o"]) <= (12 if bslug == "wulinjiushi" else 14) and not re.search(r"[。，；：！？“”]" if bslug != "wulinjiushi" else r"[。，；：！？、（“]", ch["o"])
                          parts.append(f'<p class="v {"wl-n" if is_name else "wl-d"}">{spans}</p>')
                      elif ch.get("verse"):
                          parts.append(f'<p class="v {pstyle}{poem}">{spans}</p>')
                      else:
                          parts.append(f'<p class="v">{spans}</p>')
                if lead_tune and not held_cn_open:          # 连排的科白/曲牌/曲词放进同一个块，与上下段分开
                    parts.insert(chunk_start, '<div class="tchain">')
                num = 1 + (len(held_cn) if (lead_tune or follow_tune) and held_cn_open else 0)      # 连排各段视作一段，注号接着排
                if hmarks:
                    parts[head_target] = parts[head_target].replace("</h3>", NOTE_MARK * hmarks + "</h3>", 1)
                    parts[head_target], num = number_marks(parts[head_target], num)
                for k in range(chunk_start, len(parts)):
                    parts[k], num = number_marks(parts[k], num)
                if lead_tune:
                    held_cn = held_cn + list(chunk_notes)
                    held_cn_open = True
                    chunk_notes = []
                elif follow_tune:
                    chunk_notes = held_cn + list(chunk_notes)
                    held_cn, held_cn_open = [], False
                    parts.append("</div>")
                if chunk_notes:
                    uid += 1
                    if src_marks:     # 原站注释前的圆圈数字改为纯数字序号（无序号的补充说明不编号）
                        li = ""
                        for n in chunk_notes:
                            m = CIRC_LEAD.match(n)
                            li += f'<li data-n="{circ_num(m.group(1))}">{esc(n[m.end():])}</li>' if m else f"<li>{esc(n)}</li>"
                    else:
                        li = "".join(f"<li>{esc(n)}</li>" for n in chunk_notes)
                    note_html = (
                        f'<button class="note-btn" type="button" aria-expanded="false" aria-controls="n{uid}">'
                        f'<span class="caret">▸</span> 注释（{len(chunk_notes)}）</button><ul class="notes plain{" src" if src_marks else ""}" id="n{uid}" hidden>{li}</ul>')
                    parts.append(note_html)
            if held_cn_open:
                parts.append("</div>")
            if si == len(secs) and spec.get("page_tails", {}).get(slug):      # 页末另起一行的附注/链接
                parts.append(spec["page_tails"][slug])
            parts.append("</section>")
            body_secs.append("\n".join(x for x in parts if x))
        single = bool(spec.get("single_page")) and len(pages) == 1     # 只有一个目录条目：书的首页直接就是阅读页
        toc = ""
        if spec.get("side_toc", True):
            # 全书总目录每本书只存一份 toc.js，页面里只留空位、本页的小目录和当前页文件名，由 toc.js 在页面里填入（省下每页重复的整份目录）
            data, sub = [], ""
            for sl, tt, page_files in pages:
                if sl is None:
                    data.append(["g", tt])
                elif sl == slug:
                    if spec.get("sub_toc", True):
                        labels = spec.get("sub_labels", {}).get(slug)
                        subs = [(k, s_) for k, s_ in enumerate(secs, 1) if not (s_["title"] == title and (not s_["chunks"] or spec.get("skip_lead_toc"))) and not (bslug == "gujintangai" and s_["title"] == "正文") and not (spec.get("sub_single") and s_["title"] == title)]
                        numeric = sum(1 for _k, s_ in subs if s_["title"].isdigit()) * 2 > len(subs)
                        if len(subs) >= (1 if spec.get("sub_single") else 2):
                            sub = sub_toc_html([(k, ed_plain(esc(labels[k - 1] if labels and k - 1 < len(labels) else s_["title"])), s_["title"]) for k, s_ in subs], numeric)
                    data.append(["l", ("index" if single else sl) + ".html", title_h(tt)])
                elif page_files:
                    data.append(["l", f"{sl}.html", title_h(tt)])
                else:
                    status = "阙" if sl in spec.get("missing_slugs", ()) else "亡" if sl in spec.get("lost_slugs", ()) else "待整理"
                    data.append(["x", f"{tt}（{status}）"])
            toc_ver = hashlib.md5(json.dumps(data, ensure_ascii=False).encode("utf8")).hexdigest()[:8]      # 目录内容变了就换一个版本号，避免浏览器沿用旧 toc.js
            if bslug not in toc_written:
                toc_written.add(bslug)
                (BOOKS_OUT / bslug).mkdir(parents=True, exist_ok=True)
                (BOOKS_OUT / bslug / "toc.js").write_text(TOC_JS.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":"))), encoding="utf8")
            toc = (f'<details class="toc side{" bk" if bslug in BOOK_PAGES else ""}" open data-cur="{"index" if single else slug}.html"><summary>总目录</summary><ul></ul>'
                   f'<template>{sub}</template><noscript><p><a href="index.html">全书目录</a></p></noscript></details>'
                   f'<script src="toc.js?v={toc_ver}"></script>')
            if single and not sub:      # 全书只有一页、页内又无小目录：左侧不放只有一条的总目录
                toc = ""
        elif secs:
            tocs = [(k, s) for k, s in enumerate(secs, 1) if not (s["title"] == title and not s["chunks"])]
            numeric = sum(1 for _k, s in tocs if s["title"].isdigit()) * 2 > len(tocs)
            if numeric:
                toc = ('<details class="toc" open><summary>本页目录</summary><ul class="num">'
                       + "".join(f'<li><a href="#e{k}">{esc(s["title"])}</a></li>' for k, s in tocs)
                       + "</ul></details>")
            else:
                toc = ('<details class="toc" open><summary>本页目录</summary><ol>'
                       + "".join(f'<li><a href="#e{k}">{esc(s["title"])}</a></li>' for k, s in tocs)
                       + "</ol></details>")
        prev_i = max([j for j in avail if j < i], default=None)
        next_i = min([j for j in avail if j > i], default=None)
        prev_h = (f'<a href="{pages[prev_i][0]}.html">← {esc(pages[prev_i][1])}</a>' if prev_i is not None
                  else '<span class="off">&nbsp;</span>')
        next_h = (f'<a href="{pages[next_i][0]}.html">{esc(pages[next_i][1])} →</a>' if next_i is not None
                  else '<span class="off">&nbsp;</span>')
        source = spec.get("page_sources", {}).get(slug)
        page_options = spec.get("page_options", {}).get(slug, {})
        revision_note = f'（修订版本 {esc(source["revision"])}）' if source and source.get("revision") else ""
        source_note = (f'{esc(source.get("prefix", "原文据"))}<a href="{esc(source["url"])}">{esc(source.get("label", "维基文库"))}</a>整理{revision_note}；{esc(source.get("after", ""))}'
                       if source else ("本页题解为编者自撰；" if slug == "tijie" and bslug in ("xixiangji", "xiyouji", "shuihuzhuan", "sanguoyanyi", "roupotuan", "zuozhuan") else "原文依所标明底本整理；"))
        if spec.get("omit_source_credit"):
            source_note = ""
        elif source and is_wiki_source(source["url"]):
            source_note = f'<span hidden>{source_note}</span>'
        if page_options.get("no_tip", spec.get("no_tip")):
            hint = ""
            foot_text = "注释为编者自撰，仅供辅助阅读，以原文为准。"
            if spec.get("original_only"):
                hint = "原文阅读版；白话与注释待整理。条目编号为整理者所加。"
                foot_text = spec.get("original_footer", "保留原站校勘记及缺文标记；尚未据影印本逐字校勘。")
        else:
            hint = ""
            foot_text = "白话译文、注释、题解为编者自撰，仅供辅助阅读，以原文为准。"
        if bslug in NOTES_ONLY:
            hint, foot_text = "", "注释、题解为编者自撰，仅供辅助阅读，以原文为准。"
        hint = page_options.get("reading_hint", spec.get("reading_hint", hint))
        foot_text = page_options.get("footer", foot_text)
        if single:
            head = f"""{crumbs(top_crumbs(bslug, r) + [(btitle, None)])}
<h1>{esc(btitle)}<small>{esc(spec["author"])}</small></h1>
{intro_html(bslug)}"""
            pager = ""
        else:
            head = f"""{crumbs(top_crumbs(bslug, r) + [(btitle, "index.html"), (title.replace("〈", "").replace("〉", ""), None)])}
<h1>{title_h(title)}<small>{esc(btitle)}</small></h1>"""
            pager = f'<nav class="pager">{prev_h}<a href="index.html">目录</a>{next_h}</nav>'
        body = f"""<header class="top">
{head}
{f'<p class="hint">{hint}</p>' if hint else ""}
</header>
<main class="reading-layout{"" if toc else " solo"}">
{toc}
<div class="reading-content">
{chr(10).join(body_secs)}
{pager}
</div>
</main>
<div id="tip" role="tooltip" hidden></div>
<footer>{source_note}{foot_text}</footer>"""
        out = BOOKS_OUT / bslug / ("index.html" if single else f"{slug}.html")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(btitle if single else f'{title.replace("〈", "").replace("〉", "")}·{btitle}', body, r, True), encoding="utf8")
        if single and (BOOKS_OUT / bslug / f"{slug}.html").exists():
            (BOOKS_OUT / bslug / f"{slug}.html").unlink()
    if spec.get("single_page") and len(pages) == 1:
        return total
    intro_credit = ""
    if WIKI_INTRO.get(bslug, {}).get("verbatim") and not spec.get("omit_source_credit"):
        url = esc(WIKI_INTRO[bslug]["url"])
        visibility = "" if spec.get("visible_intro_credit") else " hidden"
        label = "简介据维基文库" if spec.get("visible_intro_credit") else "维基文库"
        intro_credit = (f'<span{visibility}> · <a href="{url}">{label}</a> · '
                        '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a></span>')
    entry_search = entry_empty = entry_script = ""
    if spec.get("entry_search"):       # 目录页内的篇目搜索框（只过滤本页的篇目，不跳转）
        entry_search = (f'<div class="book-search" role="search" aria-label="搜索篇目">\n<label for="entry-search">搜索篇名或作者</label>\n'
                        '<div class="search-row"><input type="search" id="entry-search" placeholder="例如：赤壁、苏轼、赋" autocomplete="off" '
                        'aria-controls="entry-list"><button type="button" id="entry-clear">清空</button></div>\n'
                        '<p class="search-status" id="entry-status" role="status" aria-live="polite"></p>\n</div>\n')
        entry_empty = '<p class="search-empty" id="entry-empty" hidden>没有找到匹配的篇目，请换个关键词。</p>'
        entry_script = '<script src="../../assets/entry-search.js" defer></script>'
    mulu_html = mulu_block()
    body = f"""<header class="top">
{crumbs(top_crumbs(bslug, "../../") + [(btitle, None)])}
<h1>{esc(btitle)}{mulu_h1}<small>{esc(spec["author"])}</small></h1>
{intro_html(bslug)}
</header>
<main>{entry_search}<section class="part"><ul class="vols"{' id="entry-list"' if spec.get('entry_search') else ''}{' style="grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))"' if spec.get('wide_index') else ''}>{"".join(cells)}</ul>{entry_empty}</section>{mulu_html}{entry_script}</main>
<footer>{esc(spec.get("index_footer", f'已整理 {total} {spec.get("summary_unit", "节")}。'))}{intro_credit}</footer>"""
    (BOOKS_OUT / bslug).mkdir(parents=True, exist_ok=True)
    (BOOKS_OUT / bslug / "index.html").write_text(page(btitle, body, "../../", extra_js=bool(mulu_ver)), encoding="utf8")
    for old_slug, target in spec.get("page_redirects", {}).items():
        redirect = f'<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="refresh" content="0; url={esc(target)}"><link rel="canonical" href="{esc(target)}"><title>{esc(btitle)}·合并阅读</title></head><body><h1>合并阅读</h1><p>本篇已合入统一阅读页：<a href="{esc(target)}">打开本篇</a></p></body></html>'
        (BOOKS_OUT / bslug / (old_slug + ".html")).write_text(redirect, encoding="utf8")
    return total


# 书名首字的拼音首字母，供首页字母索引使用；新增书目若首字不在表内，build 会报错提醒补充。
INITIAL = dict(zip("容战曾经梦政西水三肉春资餐小闲阅盐宋淮商聊牡红史世古楚诗东传关赵倩墙拜林声镜晏周论孟庄道礼尚嘉墨",
                   "RZCJMZXSSRCZCXXYYSHSLMHSSGCSDCGZQQBLSJYZLMZDLSJM"))


INITIAL["荀"] = "X"
INITIAL["隔"] = "G"
INITIAL["艳"] = "Y"
INITIAL["玉"] = "Y"
INITIAL["绘"] = "H"
INITIAL["绮"] = "Q"
INITIAL["补"] = "B"
INITIAL["无"] = "W"
INITIAL.setdefault("生", "S")
INITIAL.setdefault("活", "H")
INITIAL.setdefault("近", "J")
INITIAL.setdefault("宦", "H")
INITIAL.setdefault("文", "W")
INITIAL.setdefault("尔", "E")
INITIAL.setdefault("虞", "Y")
INITIAL.setdefault("焚", "F")
INITIAL.setdefault("长", "C")
INITIAL.setdefault("名", "M")
INITIAL.setdefault("大", "D")
INITIAL.setdefault("陨", "Y")
INITIAL.setdefault("雪", "X")
INITIAL.setdefault("泪", "L")
INITIAL.setdefault("九", "J")
INITIAL.setdefault("糊", "H")
INITIAL.setdefault("战", "Z")
INITIAL.setdefault("十", "S")
INITIAL.setdefault("孽", "N")
INITIAL.setdefault("珍", "Z")
INITIAL.setdefault("太", "T")
INITIAL.setdefault("中", "Z")
INITIAL.setdefault("佛", "F")
INITIAL.update({"二": "E", "公": "G", "了": "L", "棋": "Q", "朱": "Z"})
INITIAL["梼"] = "T"
INITIAL.update({"贞": "Z", "读": "D", "天": "T", "日": "R"})
INITIAL.update({"性": "X", "沧": "C", "白": "B", "齐": "Q", "武": "W", "文": "W", "困": "K", "物": "W", "长": "C", "园": "Y", "营": "Y"})
INITIAL["老"] = "L"
INITIAL["脂"] = "Z"
INITIAL["十"] = "S"
INITIAL["搜"] = "S"
INITIAL["全"] = "Q"
INITIAL.setdefault("夜", "Y")
INITIAL.setdefault("陶", "T")
INITIAL.setdefault("惜", "X")
INITIAL.setdefault("随", "S")
INITIAL.setdefault("瓯", "O")
INITIAL.setdefault("饮", "Y")
INITIAL.setdefault("博", "B")
INITIAL.setdefault("神", "S")
INITIAL.setdefault("搜", "S")
INITIAL.setdefault("郁", "Y")
INITIAL.setdefault("笑", "X")
INITIAL.setdefault("云", "Y")
INITIAL.setdefault("玉", "Y")
INITIAL.setdefault("平", "P")
INITIAL.setdefault("好", "H")
INITIAL.setdefault("新", "X")
INITIAL.setdefault("梧", "W")
INITIAL.setdefault("汉", "H")
INITIAL.setdefault("荐", "J")
INITIAL.setdefault("青", "Q")
INITIAL.setdefault("王", "W")
INITIAL.setdefault("李", "L")
INITIAL.setdefault("看", "K")
INITIAL.setdefault("秋", "Q")
INITIAL.setdefault("陈", "C")
INITIAL.setdefault("封", "F")
INITIAL.setdefault("东", "D")
INITIAL.setdefault("隋", "S")
INITIAL.setdefault("英", "Y")
INITIAL.setdefault("杨", "Y")
INITIAL.setdefault("三", "S")
INITIAL.setdefault("北", "B")
INITIAL.setdefault("残", "C")
INITIAL.setdefault("禅", "C")
INITIAL.setdefault("剪", "J")
INITIAL.setdefault("石", "S")
INITIAL.setdefault("西", "X")
INITIAL.setdefault("情", "Q")
INITIAL.setdefault("古", "G")
INITIAL.setdefault("型", "X")
INITIAL.setdefault("娇", "J")
INITIAL.setdefault("醒", "X")
INITIAL.setdefault("歧", "Q")
INITIAL.setdefault("绿", "L")
INITIAL.setdefault("姑", "G")
INITIAL.setdefault("子", "Z")
INITIAL.setdefault("续", "X")
INITIAL.setdefault("小", "X")
INITIAL.setdefault("施", "S")
INITIAL.setdefault("儿", "E")
INITIAL.setdefault("品", "P")
INITIAL.setdefault("花", "H")
INITIAL.setdefault("海", "H")
INITIAL.setdefault("六", "L")
INITIAL["桃"] = "T"
INITIAL["国"] = "G"
INITIAL["新"] = "X"
INITIAL.update({"冷": "L", "劫": "J", "后": "H", "最": "Z", "近": "J"})
INITIAL.update({"喻": "Y", "警": "J", "醒": "X"})
INITIAL["玄"] = "X"
INITIAL["续"] = "X"
INITIAL["邓"] = "D"
INITIAL["大"] = "D"
INITIAL["韩"] = "H"
INITIAL["仪"] = "Y"
INITIAL["洛"] = "L"
INITIAL["吕"] = "L"
INITIAL["方"] = "F"
INITIAL["昭"] = "Z"
INITIAL["玉"] = "Y"
INITIAL["乐"] = "Y"
INITIAL["人"] = "R"
INITIAL["长"] = "C"
INITIAL["昌"] = "C"
INITIAL.update({"越": "Y", "吴": "W", "酉": "Y", "春": "C", "帝": "D"})
INITIAL.update({"文": "W", "管": "G", "列": "L"})
for _c, _l in zip("晋南北旧明隋梁陈魏辽元通汉太", "JNBJMSLCWLYTHT"):
    INITIAL.setdefault(_c, _l)
INITIAL.update({"山": "S", "今": "J", "穆": "M", "燕": "Y"})
INITIAL.update({"扬": "Y", "陶": "T", "帝": "D", "都": "D", "徐": "X"})
INITIAL.update({"诗": "S", "围": "W", "菜": "C", "浮": "F", "增": "Z", "颜": "Y", "孙": "S", "西": "X", "尹": "Y", "申": "S", "慎": "S"})
INITIAL["东"] = "D"
INITIAL["金"] = "J"
INITIAL["儒"] = "R"
INITIAL.update({"游": "Y", "欢": "H", "清": "Q", "孽": "N", "商": "S", "廿": "N", "发": "F", "负": "F"})
INITIAL.update({"官": "G", "初": "C", "二": "E", "九": "J"})


def build_collection(slug):
    """多级目录页（三言二拍 → 三言/二拍 → 各书）：简介 + 下一级条目的卡片。"""
    c = COLLECTIONS[slug]
    cards = []
    for k in c["children"]:
        if k in COLLECTIONS:
            title, author, intro = COLLECTIONS[k]["title"], COLLECTIONS[k]["author"], COLLECTIONS[k]["card_intro"]
        else:
            title, author, intro = POETRY[k]["title"], POETRY[k]["author"], BOOK_INTRO[k]
        cards.append(f'<li><a href="../{k}/index.html"><strong>{esc(title)}</strong><span>{esc(author)}</span><p>{esc(intro)}</p></a></li>')
    body = f"""<header class="top">
{crumbs([("古典文库", "../../index.html")] + PARENT_CRUMBS.get(slug, []) + [(c["title"], None)])}
<h1>{esc(c["title"])}<small>{esc(c["author"])}</small></h1>
<p class="intro">{esc(c["intro"])}</p>
</header>
<main><ul class="books">{"".join(cards)}</ul></main>
<footer>本页简介为编者自撰。</footer>"""
    (BOOKS_OUT / slug).mkdir(parents=True, exist_ok=True)
    (BOOKS_OUT / slug / "index.html").write_text(page(c["title"], body, "../../"), encoding="utf8")


def build_catalog():
    """总目录：全部条目的列表（不带简介），按书名首字拼音首字母分组；多级目录里的书列在所属目录之下。
    直接取自 BOOKS / POETRY / COLLECTIONS，新增条目随构建自动列入。"""
    leaves = set()

    def item(key, b):
        line = f'<a href="../{key}/index.html">{esc(b["title"])}</a><span>{esc(b["author"])}</span>'
        if key not in COLLECTIONS:
            leaves.add(key)
            return f"<li>{line}</li>"
        sub = []
        for k in COLLECTIONS[key]["children"]:
            sub.append(item(k, COLLECTIONS[k] if k in COLLECTIONS else POETRY[k]))
        return f'<li>{line}<ul>{"".join(sub)}</ul></li>'

    def order(entry):
        title = entry[1]["title"].lstrip("《")
        letter = "0-9" if title[0] in "0123456789" else INITIAL[title[0]]
        return letter, title.encode("gb18030")      # GB 编码的常用字区按拼音排列

    top = ([(b["slug"], b) for b in BOOKS] + [(k, v) for k, v in POETRY.items() if k not in COLLECTION_OF]
           + [(k, c) for k, c in COLLECTIONS.items() if "parent" not in c])
    groups = {}
    for key, b in sorted(top, key=order):
        groups.setdefault(order((key, b))[0], []).append(item(key, b))
    jump = "".join(f'<a href="#l{c}">{c}</a>' for c in groups)
    lists = "".join(f'<h3 class="grp" id="l{c}">{c}</h3><ul class="catalog">{"".join(v)}</ul>' for c, v in groups.items())
    body = f"""<header class="top">
{crumbs([("古典文库", "../../index.html"), ("总目录", None)])}
<h1>总目录<small>共 {len(leaves)} 种</small></h1>
</header>
<main><nav class="catalog-jump" aria-label="按首字母跳转">{jump}</nav>{lists}</main>"""
    (BOOKS_OUT / "zongmulu").mkdir(parents=True, exist_ok=True)
    (BOOKS_OUT / "zongmulu" / "index.html").write_text(page("总目录", body, "../../"), encoding="utf8")


def build_home():
    def card(href, b):
        first = b["title"][0]
        assert first in INITIAL, f"首页字母索引缺少“{first}”的拼音首字母（build.py INITIAL）"
        return (f'<li data-letter="{INITIAL[first]}"><a href="books/{href}/index.html"><strong>{esc(b["title"])}</strong>'
                f'<span>{esc(b["author"])}</span><p>{esc(b["intro"])}</p></a></li>')
    cards = ("".join(card(b["slug"], b) for b in BOOKS) + "".join(card(k, v) for k, v in POETRY.items() if k not in COLLECTION_OF)
             + "".join(card(k, dict(c, intro=c["home_intro"])) for k, c in COLLECTIONS.items() if "parent" not in c))
    letters = "".join(f'<button type="button" class="letter" data-letter="{c}" aria-pressed="false">{c}</button>'
                      for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    body = f"""<header class="top"><h1>古典文库<small>文言典籍逐句对照白话，白话小说径读原文</small></h1></header>
<main>
<div class="book-search" role="search" aria-label="搜索书籍">
<label for="book-search">搜索书名、作者或简介</label>
<div class="search-row"><input type="search" id="book-search" placeholder="例如：聊斋、王夫之、诗经" autocomplete="off" aria-controls="book-list"><button type="button" id="search-clear">清空</button></div>
<div class="letters" id="letter-bar" role="group" aria-label="按书名首字拼音首字母浏览"><a class="letter-all" href="books/zongmulu/index.html">总目录</a>{letters}</div>
<p class="search-status" id="search-status" role="status" aria-live="polite"></p>
</div>
<ul class="books" id="book-list">{cards}</ul>
<nav class="pager" id="pager" aria-label="分页"></nav>
<p class="search-empty" id="search-empty" hidden>没有找到匹配的书籍，请换个关键词。</p>
<script src="assets/search.js?v={_hl.md5((ROOT / "assets" / "search.js").read_bytes()).hexdigest()[:8]}" defer></script>
</main>"""
    (ROOT / "index.html").write_text(page("古典文库", body, ""), encoding="utf8")


if __name__ == "__main__":
    for b in BOOKS:
        build_book(b)
    for _k, _v in POETRY.items():
        build_poetry(_k, _v)
    for _k in COLLECTIONS:
        build_collection(_k)
    build_catalog()
    build_home()
    print("done", dict(ANCHOR_STATS))
