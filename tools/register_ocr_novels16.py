#!/usr/bin/env python3
"""据 src/<slug>/*/01.txt 生成 sources/<slug>/{chapters,pages}.json 与 README.md，并在 build.py 登记（幂等）。
用法：python3 tools/register_ocr_novels16.py <slug> [<slug> ...]"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CN = "零一二三四五六七八九"


def cn(n):
    if n < 10:
        return CN[n]
    if n < 20:
        return "十" + (CN[n - 10] if n > 10 else "")
    if n < 100:
        return CN[n // 10] + "十" + (CN[n % 10] if n % 10 else "")
    return CN[n // 100] + "百" + ("" if n % 100 == 0 else ("零" + CN[n % 10] if n % 100 < 10 else cn(n % 100)))


# slug: (书名, 作者, 简介, 底本与整理说明)
META = {
    "shiweigui": ("十尾龟", "［清］陆士谔", "陆士谔的清末民初小说，四十回写永康富户费春泉初到上海，受骗、嫖赌，并及洋场、买办、官场与会党的种种丑态。",
                  "据《中国古典孤本小说宝库》第十五卷（孙再民 主编，中央民族大学出版社，2001 年）OCR 整理。书上署“清朝·陆士谔著”，四十回，分集连载，无序跋。", "回"),
    "zhenzhubo": ("珍珠舶", "［清］鸳湖烟水散人", "清代世情小说，六卷十八回，写松江赵相结交蒋云、托母妻照看反遭其害，另有金生、谢宾又、东方生等人的奇遇姻缘。",
                  "据《中国古典孤本小说宝库》第三十五卷（孙再民 主编，中央民族大学出版社，2001 年）OCR 整理。书上署“清朝·鸳湖烟水散人 著”，六卷每卷三回。卷四第一回与卷五第三回末原书标“下缺”，如实保留；末回止于“也罪不得陆氏一个。”，应是所收残本到此为止。", "回"),
    "haishangfanhuameng": ("海上繁华梦", "［清］孙家振", "孙家振的清末小说，初集三十回，写青年杜少牧随友游沪，沉迷花界、赌局，几经骗局与风月纠葛。",
                           "据《中国古典孤本小说宝库》第三十六卷（孙再民 主编，中央民族大学出版社，2001 年）OCR 整理。书上署“民国·孙家振著”（号警梦痴仙），本册只收初集三十回，书末有“初集到此煞尾”语，二集、三集未收。", "回"),
    "xuhaishangfanhuameng": ("续海上繁华梦", "［清］孙家振", "孙家振续写《海上繁华梦》，写刘药荪、戚祖诒、邢蕙春等人，描写清末民初上海租界的嫖赌、骗局与世相。",
                             "据《中国近代小说大系·续海上繁华梦（上）》（江西人民出版社，1989 年；邵毅平等校点）OCR 整理，原刊为上海文明书局绘图本。本册收初集全部三十回、二集前二十回；二集回号接着初集排为第三十一至五十回（即二集第一至二十回），二集后十回及三集未收。", "回"),
    "xujiuweigui": ("九尾龟续集", "［民国］张春帆", "张春帆续《九尾龟》前书的民国章回小说，一百九十二回，写章秋谷回上海后嫖界、官场之外，兼及辛亥革命前后的各地时局。",
                    "据《中国近代小说大系·九尾龟续集》上下册（百花洲文艺出版社，1993 年；上册冯金牛等校点，下册陈麦青、钱振民校点）OCR 整理，署“漱六山房（张春帆）著”，原本为国学书室 1918—1925 年分十二集出版，此处按回排列，不分集。", "回"),
    "damabian": ("大马扁", "［清］黄世仲", "黄小配的晚清小说，十六回写康有为从科场失意、骗人敛财，到戊戌政变前后的种种行径，立场讥讽。",
                 "据《中国近代小说大系·廿载繁华梦、大马扁、宦海升沉录》（百花洲文艺出版社；王太原校点）OCR 整理，底本为阿英编《晚清文学丛钞·小说三卷》所收本，原书 1908 年东京三光堂排印，前有吾卢主人梭功氏序。册名误作“天马扁”，正文作“大马扁”。", "回"),
    "huanhaishengchenlu": ("宦海升沉录", "［清］黄世仲", "黄小配的晚清小说，二十二回以袁世凯仕途为线，写从入李鸿章幕府、朝鲜事务、小站练兵、戊戌政变到被迫归隐的经过。",
                           "据《中国近代小说大系·廿载繁华梦、大马扁、宦海升沉录》（百花洲文艺出版社，1996 年；王太原校点）OCR 整理，署“黄帝嫡裔（黄小配）著”，据 1909 年香港实报馆本，前有作者之兄黄伯耀序。与站内张春帆的《宦海》不是同一部书。", "回"),
    "zhandiyinghualu": ("战地莺花录", "［民国］李涵秋", "李涵秋的民初言情小说，二十四回以福建林赛姑为线，写她在南北战事中与方钧、赵珏等人的离合聚散，题“爱国小说”。",
                        "据《中国近代小说大系·战地莺花录》（江西人民出版社，1989 年；王太原、林平校点）OCR 整理，校点底本为 1919 年上海新民图书馆兄弟公司本。原书分上集十回、下集十四回，此处不分集；前有三篇序，回末有“（原评）”“（独鹤评）”评语，以“〔评〕”起头保留。", "回"),
    "leizhuyuan": ("泪珠缘", "［清］陈蝶仙", "天虚我生（陈蝶仙）的清末长篇小说，写杭州秦府公子宝珠与表姊妹婉香等人的情事，及秦、叶、石诸家的盛衰。",
                   "据《中国近代小说大系·泪珠缘》（百花洲文艺出版社，1991 年；金曾琴、朱邦薇校点）OCR 整理，据杭州萃利公司 1907 年一至四集初版本，回号全书连续。", "回"),
    "taixianmangao": ("太仙漫稿", "［清］韩邦庆", "韩邦庆的文言短篇与杂文集，含传奇、笔记、寓言等十二篇，原载《海上奇书》，另四篇辑自亚东本《海上花》附录。",
                      "据《中国近代小说大系·海上花列传、太仙漫稿》合册（百花洲文艺出版社，1993 年）OCR 整理，署“花也怜侬”，前有例言，共十二篇，各篇图说已去掉。", "篇"),
    "yulihun": ("玉梨魂", "［民国］徐枕亚", "徐枕亚的骈体哀情小说，写何梦霞与寡妇梨影、筠倩之间的情事。",
                "据《中国近代小说大系》玉梨魂、雪鸿泪史、孽冤镜、陨玉怨合册（百花洲文艺出版社，1993 年）OCR 整理。", "章"),
    "xuehongleishi": ("雪鸿泪史", "［民国］徐枕亚", "徐枕亚据《玉梨魂》同一故事改写的日记体骈文小说，以何梦霞日记写其与梨影、筠倩的情事，每章附作者评语。",
                      "据《中国近代小说大系》玉梨魂、雪鸿泪史、孽冤镜、陨玉怨合册（百花洲文艺出版社，1993 年；金曾琴校点，底本为 1915 年小说丛报社版）OCR 整理，署“东海三郎枕亚氏著”。日记体，按章分，章末作者自评以“〔评〕”起头保留；前有自序与序十篇、例言、题词，后有题跋三篇。", "章"),
    "nieyuanjing": ("孽冤镜", "［民国］吴双热", "吴双热的民初骈散相间哀情小说，二十四章写王可青与薛环娘订情，因父命另娶、家庭专制而双双殉情。",
                    "据《中国近代小说大系》玉梨魂、雪鸿泪史、孽冤镜、陨玉怨合册（百花洲文艺出版社，1993 年；孔沂澜校点）OCR 整理，署“双热著”，自序署民国二年十二月；前有序六篇、自序、题诗、题词、楔子，后有题跋。", "章"),
    "yunyuyuan": ("陨玉怨", "［民国］李定夷", "李定夷的民初言情小说，三十回写刘绮斋与史霞卿沪上相识订情，遭庶母与父亲阻挠，霞卿殉情，绮斋东渡归葬。",
                  "据《中国近代小说大系》玉梨魂、雪鸿泪史、孽冤镜、陨玉怨合册（百花洲文艺出版社，1993 年；金曾琴校点）OCR 整理，序署民国元年、三年；前有序三篇、题词，后有评语与后序。", "回"),
    "xinshitouji": ("新石头记", "［清］吴趼人", "吴趼人的晚清科幻与社会政治小说，四十回写贾宝玉出家后重回人间，先逛上海、遇义和团，后入“文明境界”游历。",
                    "据《中国近代小说大系·近十年之怪现状、新石头记、糊涂世界、两晋演义》（苏越校点）OCR 整理，四十回，无序跋，回目以正文为准。", "回"),
    "hutushijie": ("糊涂世界", "［清］茧叟", "晚清官场谴责小说，十二回写湖南、京城、广东、四川等地候补官员的钻营、行贿与世态。",
                   "据《中国近代小说大系·近十年之怪现状、新石头记、糊涂世界、两晋演义》OCR 整理，序署“茧叟”，十二回，序的后半在底本 OCR 里缺失，第九回缺一页，原文如此。", "回"),
}
INIT = {"十": "S", "珍": "Z", "海": "H", "续": "X", "九": "J", "大": "D", "宦": "H", "战": "Z", "泪": "L", "太": "T", "玉": "Y",
        "雪": "X", "孽": "N", "陨": "Y", "新": "X", "糊": "H"}


def build_files(slug):
    title, author, intro, note, unit = META[slug]
    pages = []
    for d in sorted((ROOT / "src" / slug).iterdir()):
        f = d / "01.txt"
        if not f.exists():
            continue
        lines = f.read_text(encoding="utf8").splitlines()
        assert lines[0].startswith("# "), (slug, d.name)
        secs, cur = [], None
        for ln in lines:
            if ln.startswith("# "):
                cur = {"title": ln[2:].strip(), "paras": []}
                secs.append(cur)
            elif ln[:2] in ("原：", "诗："):
                cur["paras"].append(ln[2:])
        tf = ROOT / "sources" / slug / "titles.json"
        titles = json.loads(tf.read_text(encoding="utf8")) if tf.exists() else {}
        pages.append((d.name, titles.get(d.name, secs[0]["title"]), secs))

    def key(p):
        s = p[0]
        m = re.fullmatch(r"p(\d+)", s)
        return (1, int(m.group(1)), "") if m else None
    body = [p for p in pages if key(p)]
    body.sort(key=key)
    pre_names = [p for p in pages if not key(p)]
    # 前置页与后置页的顺序：由 sources/<slug>/order.txt 指定（每行一个页号），缺省按目录名
    order_f = ROOT / "sources" / slug / "order.txt"
    if order_f.exists():
        order = order_f.read_text(encoding="utf8").split()
        pos = {s: i for i, s in enumerate(order)}
        allp = sorted(pages, key=lambda p: pos[p[0]])
    else:
        allp = pre_names + body
    n_body = len(body)
    group = None
    out_pages, cat = [], []
    for s, t, paras in allp:
        g = None
        if slug == "zhenzhubo" and re.fullmatch(r"p\d+", s):      # 六卷，每卷三回：卷名作灰体组名
            g = "卷" + cn((int(s[1:]) - 1) // 3 + 1)
        if n_body >= 40 and re.fullmatch(r"p\d+", s):
            k = int(s[1:])
            a = (k - 1) // 10 * 10 + 1
            g = f"第{cn(a)}{unit}至第{cn(min(a + 9, n_body))}{unit}"
        out_pages.append([s, t, g])
        cat.append({"slug": s, "title": t, "head": "", "url": "", "revision": "", "heads": [],
                    "sections": [{"title": x["title"], "level": 3, "path": [], "author": "", "paragraphs": x["paras"]} for x in paras]})
    sd = ROOT / "sources" / slug
    sd.mkdir(parents=True, exist_ok=True)
    (sd / "chapters.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf8")
    (sd / "pages.json").write_text(json.dumps(out_pages, ensure_ascii=False), encoding="utf8")
    chars = sum(len(y) for _s, _t, ps in allp for x in ps for y in x["paras"])
    (sd / "README.md").write_text(
        f"# {title}\n\n- 作者：{author}\n- 底本：{note}\n- 整理：文字据书籍扫描件识别（OCR），尚未逐字校对；去掉封面、版权页、丛书说明、目录、页眉页脚、校点者的校勘记与页脚注；"
        f"“自已”一律改“自己”；校点者的更正括注取更正后的字；OCR 存疑字保留原样。题解与注释为本站自撰，写在 `notes/` 下。\n- 共 {len(allp)} 页，约 {chars:,} 字。\n",
        encoding="utf8")
    return title, author, intro


def register(slug, title, author, intro):
    p = ROOT / "build.py"
    s = p.read_text(encoding="utf8")
    if f'"{slug}": _notes_spec(' in s:
        return
    anchor = '    "huanhai": _notes_spec("huanhai", "宦海", "［清］张春帆"),\n'
    assert anchor in s
    s = s.replace(anchor, anchor + f'    "{slug}": _notes_spec("{slug}", "{title}", "{author}"),\n', 1)
    ia = '    "huanhai": "张春帆的晚清小说'
    assert ia in s
    s = s.replace(ia, f'    "{slug}": "{intro}",\n' + ia, 1)
    na = 'NOTES_ONLY = {'
    assert na in s
    s = s.replace(na, f'NOTES_ONLY = {{"{slug}", ', 1)
    c = title[0]
    if c not in INIT:
        raise SystemExit(f"INITIAL 缺 {c}")
    if f'INITIAL.setdefault("{c}"' not in s:
        s = s.replace('INITIAL.setdefault("大", "D")\n', f'INITIAL.setdefault("大", "D")\nINITIAL.setdefault("{c}", "{INIT[c]}")\n', 1)
    p.write_text(s, encoding="utf8")


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        t, a, i = build_files(slug)
        register(slug, t, a, i)
        print("ok", slug)
