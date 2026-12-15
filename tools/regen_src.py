#!/usr/bin/env python3
"""由 sources/（原文 json 与 annotations/ 注释稿）重新生成 src/ 里“可重建”的那部分书的逐页文本。

  python3 tools/regen_src.py

可重建的书列在 tools/regen_books.txt；它们的 src/<书>/ 不进 git（见 .gitignore），GitHub Actions 每次发布前先跑本脚本再跑 build.py。
本地改这些书的原文、白话、注释时，改 sources/<书>/ 下的 json，不要直接改 src/（下次重新生成会覆盖）。
src/ 里其余的书（手写文本或由别的流程整理）仍在 git 里，本脚本不碰。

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
         "prepare_lateqing_novels", "prepare_sanyan", "prepare_taohuashan", "prepare_three_novels"]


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
        (ROOT / "src").mkdir(exist_ok=True)
        for b in books():
            if not (tmp / "src" / b).is_dir():
                sys.exit(f"没有生成 src/{b}")
            if (ROOT / "src" / b).exists():
                shutil.rmtree(ROOT / "src" / b)
            shutil.copytree(tmp / "src" / b, ROOT / "src" / b)
    print("已生成", len(books()), "本书的 src/")


if __name__ == "__main__":
    main()
