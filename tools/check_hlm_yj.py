"""红楼梦：检查“俞校”注引号里的读法是否紧贴在注前面的正文里。python3 tools/check_hlm_yj.py report [回号,回号…]
   A 类 = 注挂在读法之后太远；B 类 = 正文读法与注里引的不同。"""
import re,sys,json,difflib
from pathlib import Path
PUN=re.compile(r"[，。、；：？！“”‘’《》〈〉·…—\s（）()\[\]]")
NORM=str.maketrans({"著":"着","象":"像","䰖":"髻","姊":"姐","纔":"才","嗳":"嗳"})
def nz(c): return c.translate(NORM)
mode=sys.argv[1]   # report / fixA
ONLY=[int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else None
catA=[];catB=[]
for n in (ONLY or range(1,121)):
    if not Path(f"src/hongloumeng/{n:03d}/01.txt").exists(): continue
    f=Path(f"src/hongloumeng/{n:03d}/01.txt")
    lines=f.read_text(encoding="utf8").split("\n")
    changed=False
    for li,ln in enumerate(lines):
        if ln[:2] not in("原：","诗："): continue
        t=ln
        # 反复处理（每次改动后重新扫描）
        pos=0
        while True:
            m=None
            for mm in re.finditer(r"【俞校：“([^”]+)”——",t):
                if mm.start()>=pos: m=mm;break
            if not m: break
            Y=m.group(1); Ys=nz(PUN.sub("",Y))
            # 到该注为止、剔除所有【】批语后的字符及其原位置
            chars=[];idx=[];depth=0
            for i,c in enumerate(t[:m.start()]):
                if c=="【": depth+=1;continue
                if c=="】": depth-=1;continue
                if depth: continue
                if PUN.match(c): continue
                chars.append(nz(c));idx.append(i)
            ps="".join(chars)
            if ps.endswith(Ys):
                pos=m.end(); continue
            k=ps.rfind(Ys, max(0,len(ps)-len(Ys)-30))
            if k>=0 and k+len(Ys)<len(ps):
                catA.append((n,li,Y,"".join(chars[-30:])))
                if mode=="fixA":
                    end_raw=idx[k+len(Ys)-1]+1
                    # 找完整俞校注
                    j=t.index("】",m.start())+1
                    note=t[m.start():j]
                    t=t[:m.start()]+t[j:]
                    t=t[:end_raw]+note+t[end_raw:]
                    lines[li]=t; changed=True
                    pos=0; continue
            else:
                catB.append((n,li,Y,"".join(chars[-len(Ys)-8:])))
            pos=m.end()
    if mode=="fixA" and changed:
        f.write_text("\n".join(lines),encoding="utf8")
print("A",len(catA),"B",len(catB))
if mode=="report":
    for x in catA: print("A",x)
    for x in catB: print("B",x)
