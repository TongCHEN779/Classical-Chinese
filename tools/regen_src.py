#!/usr/bin/env python3
"""由 sources/ 生成脚本能重建的那部分书的逐页文本，放到 .cache/src/（不进 git）；build.py 开头会自动运行本脚本。

  python3 tools/regen_src.py          # 只生成 .cache/src/（build.py 读它和 sources/<书>/srctxt/）
  python3 tools/regen_src.py --src    # 另在仓库根目录生成完整的 src/，供 tools/ 里按 src/ 路径读写的检查、生成脚本使用（不进 git）

两类书：
  1. tools/regen_books.txt 里的书：由 prepare_* 脚本从 sources/<书>/ 的 json（chapters.json、annotations/）生成。
     改它们的原文、白话、注释，改 sources/<书>/ 下的 json。
     若 sources/<书>/srcpatch.diff 存在，生成后再打这个补丁（手工修订版与脚本输出的差异）；改手工修订，就改补丁对应的结果后重新生成补丁：
       diff -ruN <脚本生成的 src/书> <修订后的 src/书> 的输出存成 srcpatch.diff（路径要写成 a/…、b/…）。
  2. sources/<书>/srctxt/ 存在的书：手工整理或由别的流程（OCR 等）产出的逐页文本，srctxt/ 就是源数据，build.py 直接读它。
     改它们，改 sources/<书>/srctxt/ 里的 01.txt。
生成的 .cache/src/ 和 src/ 只是中间产物，直接改它们会在下次运行本脚本时被覆盖。

做法：各 prepare_* 脚本都是往仓库的 src/ 里写，而它们对清单外的书会写出与手工修订版不同的页面，
所以先在临时目录里整套跑一遍，只把清单里的书拷回 src/。
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = ["prepare_texts", "prepare_orig", "prepare_orig2", "prepare_ershinian", "prepare_five_novels",
         "prepare_lateqing_novels", "prepare_sanyan", "prepare_taohuashan", "prepare_three_novels",
         "prepare_jinpingmei", "prepare_jiuweigui", "prepare_laocanyouji", "prepare_laocanyoujixuji",
         "prepare_rulinwaishi", "prepare_shitouji",
         "prepare_changliwenchao", "prepare_changshengdian", "prepare_dadailiji", "prepare_dengxizi",
         "prepare_dongpozhilin", "prepare_fangyan", "prepare_guoyu", "prepare_lunheng", "prepare_renjiancihua",
         "prepare_wenxuan", "prepare_xinlun", "prepare_xuanzhenzi", "prepare_yuefu", "prepare_yutai", "prepare_zhouli"]


def books():
    return [x.strip() for x in (ROOT / "tools" / "regen_books.txt").read_text(encoding="utf8").splitlines() if x.strip() and not x.startswith("#")]


def main():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        shutil.copytree(ROOT / "tools", tmp / "tools", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "assets", tmp / "assets")
        for f in ("build.py", "shiji_pages.json"):
            if (ROOT / f).exists():
                shutil.copy(ROOT / f, tmp / f)
        (tmp / "sources").symlink_to(ROOT / "sources")
        (tmp / "src").mkdir()
        for name in STEPS:
            r = subprocess.run([sys.executable, str(tmp / "tools" / f"{name}.py")], cwd=tmp, capture_output=True, text=True)
            print(f"{name}: {'ok' if r.returncode == 0 else 'FAILED'}")
            if r.returncode:
                sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        out = ROOT / ".cache" / "src"
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        for b in books():
            if not (tmp / "src" / b).is_dir():
                sys.exit(f"没有生成 src/{b}")
            shutil.copytree(tmp / "src" / b, out / b)
            patch = ROOT / "sources" / b / "srcpatch.diff"
            if patch.exists():     # 脚本生成结果与手工修订版的差异（diff -ruN 生成），打上才是最终文本
                subprocess.run(["patch", "-p1", "-s", "-d", str(out / b), "-i", str(patch)], check=True)
        if "--src" in sys.argv:     # 另造完整 src/，给按 src/ 路径读写的检查、生成脚本用
            full = ROOT / "src"
            if full.exists():
                shutil.rmtree(full)
            shutil.copytree(out, full)
            for d in sorted((ROOT / "sources").glob("*/srctxt")):
                shutil.copytree(d, full / d.parent.name)
            print("另生成完整 src/", len(list(full.iterdir())), "本")
    print("已生成", len(books()), "本书的 .cache/src/")


if __name__ == "__main__":
    main()
