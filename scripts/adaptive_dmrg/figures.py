"""Render figures from the derived CSVs with Pillow."""
import csv
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from build import OUT, ROOT

FIG = ROOT/"research/adaptive_dmrg/figures"
INK,GRAY,GRID = "#132e45","#465f73","#dbe4ea"
TEAL,BLUE,RED,GOLD = "#007971","#416fa1","#b03921","#b98632"


def table(name):
    with (OUT/(name+".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


@lru_cache(None)
def font(size,bold):
    for face in (("arialbd.ttf","DejaVuSans-Bold.ttf","LiberationSans-Bold.ttf") if bold
                 else ("arial.ttf","DejaVuSans.ttf","LiberationSans-Regular.ttf")):
        try:
            return ImageFont.truetype(face,size)
        except OSError:
            pass
    raise RuntimeError("Install Arial, DejaVu Sans or Liberation Sans")


def label(x,y,s,size=23,color=INK,b=False,anchor="lm"):
    draw.text((x,y),str(s),font=font(size,b),fill=color,anchor=anchor)


def line(x1,y1,x2,y2,color=GRID,w=2):
    draw.line((x1,y1,x2,y2),color,w)


def dot(x,y,c,r=8,open_=False):
    draw.ellipse((x-r,y-r,x+r,y+r),"white" if open_ else c,c,3)


def start(title,subtitle):
    global img, draw
    img = Image.new("RGB",(1660,920),"white")
    draw = ImageDraw.Draw(img)
    label(65,61,title,45,INK,True)
    label(67,119,subtitle,26,GRAY)
    line(65,164,1595,164)


def finish(name,note):
    line(65,809,1595,809)
    label(66,857,note,23,GRAY)
    img.save(FIG/(name+".png"))


def convergence(pts):
    start("A small final step can hide a large energy gap",
          "N2   /   cc-pVDZ, 14 electrons in 28 orbitals     •     All differences use the November finite-M replay at the same geometry.")
    label(65,216,"October replay minus November replay",29,INK,True)
    label(65,262,"Distance (Å)",21,GRAY)
    label(510,262,"Energy difference (µEh, log scale)",21,GRAY,False,"mm")
    x = lambda v: 209+553*math.log(v/0.4,500)
    for v in [.5,1,5,10,50,100]:
        line(x(v),302,x(v),729,GOLD if v==5 else GRID)
        label(x(v),756,v,21,GRAY,False,"mm")
    for i,a in enumerate(pts):
        g = float(a["R_A"])
        y = 317+i*44
        gap = float(a["delta_ueh"])
        c = RED if gap>10 else TEAL
        label(75,y,f"{g:.2f}"+(" refined" if i==6 else ""),20,c,True)
        line(209,y,x(gap),y,c,3)
        dot(x(gap),y,c,8,a["tensor_pass"]=="False")
        label(x(gap)+11,y,f"{gap:.2f}",18,c,True)
    line(872,201,872,771)
    label(919,216,"2.00 Å across the restart",29,INK,True)
    label(919,262,"Energy difference (µEh)",21,GRAY)
    rows = [s for s in table("sweeps") if s["run"]=="high/R2-00"]
    X=lambda i:981+30*i
    Y=lambda v:706-24*v
    for tick in [0,5,10,15]:
        line(965,Y(tick),1574,Y(tick),GOLD if tick==5 else GRID)
        label(948,Y(tick),tick,21,GRAY,False,"rm")
    vals=[float(pts[7]["delta_ueh"])]+[(float(s["energy_eh"])-float(pts[7]["reference_eh"]))*1e6 for s in rows]
    for i,v in enumerate(vals):
        c=RED if not i else BLUE if i<=6 else TEAL if i<=14 else INK
        if i:
            line(X(i-1),Y(vals[i-1]),X(i),Y(v),c,4)
        dot(X(i),Y(v),c,7)
    for i,t in [(0,"14.60  replay"),(6,"5.35"),(14,"0.55")]:
        label(X(i),Y(vals[i])-29,t,21,RED if i==0 else INK,True)
    for lo,hi,c,t in [(1,6,BLUE,"M=5000"),(7,14,TEAL,"M=6000"),(15,19,INK,"Polish")]:
        line(X(lo)-9,732,X(hi)+9,732,c,5)
        label((X(lo)+X(hi))/2,763,t,21,c,True,"mm")
    finish("convergence","Open circles failed the October tensor check. Right panel starts at the October replay and follows 19 optimizer sweeps.")


def resources(pts):
    start("Where the N2 calculation time went",
          "Summed worker hours per geometry     •     Includes the original 1.50 Å run, the refined restart and separate November audits.")
    label(65,214,"Recorded time by phase",29,INK,True)
    for x,c,t in [(76,BLUE,"October"),(277,TEAL,"November"),(515,GOLD,"Audit")]:
        draw.rectangle((x,254,x+26,272),c)
        label(x+37,263,t,22,GRAY)
    label(769,263,"Max RSS (GiB)",21,GRAY)
    for j in range(6):
        line(175+97*j,307,175+97*j,710)
        label(175+97*j,742,j,22,GRAY,False,"mm")
    for i,a in enumerate([v for v in pts if v["source"]!="no/R1-50"]):
        y=327+i*45
        label(77,y,f"{float(a['R_A']):.2f} Å",21,INK,True)
        x=175
        for k,c in [("through_source_h",BLUE),("high_wall_h",TEAL),("audit_h",GOLD)]:
            end=x+97*float(a[k])
            draw.rectangle((x,y-12,end,y+12),c)
            x=end
        label(x+9,y,f"{(x-175)/97:.2f}",20)
        label(832,y,f"{max(float(a['prefix_peak_gib']),float(a['high_peak_gib'])):.1f}",22,GRAY,False,"mm")
    label(441,780,"Hours per path",20,GRAY,False,"mm")
    line(936,205,936,767)
    label(985,214,"Hindsight stopping potential",29,INK,True)
    label(985,263,"Fraction of 34.30 hours omitted",22,GRAY)
    for i,a in enumerate([r for r in table("policies") if r["policy"]=="B7"]):
        y=340+61*i
        v=float(a["omitted_pct"])
        label(1085,y,a["tol_ueh"]+" µEh",21,INK,True,"rm")
        line(1110,y,1490,y,GRID,22)
        if v:
            line(1110,y,1110+v*6.33,y,TEAL,22)
        label(1590,y,f"{v:.1f}%",22,TEAL,True,"rm")
    label(985,719,"The oracle knows the final energy.",23,INK,True)
    label(985,757,"It stops only at eligible replayed checkpoints.",21,GRAY)
    finish("resources","1.00 Å uses a component sum. RSS is a process high-water mark. Potential time reductions have not been tested prospectively.")


def forecasts():
    start("The model missed the largest checkpoint error",
          "Each forecast uses sweeps through M=3000 and trains on the other eight distances. The target is the original M=4000 replay gap.")
    label(70,217,"Held-out geometry",23,INK,True)
    for x,c,t in [(410,BLUE,"GP median"),(680,TEAL,"Observed"),(934,GRAY,"GP upper 95%")]:
        if c==GRAY:
            line(x,208,x,226,c,3)
        else:
            dot(x,217,c)
        label(x+20,217,t,23,INK)
    label(1530,217,"Observed (µEh)",23,INK,True,"rm")
    X=lambda v:270+1030*math.log(v/.4,1000)
    for v in (.5,1,2,5,10,20,50,100,200):
        x=X(v)
        line(x,275,x,693,GOLD if v==50 else GRID,3 if v==50 else 2)
        label(x,726,v,21,GRAY,False,"mm")
    pts=[p for p in table("prefix_predictions") if p["target"]=="replay_gap_ueh" and p["prefix_M"]=="3000"]
    for i,p in enumerate(pts):
        y=296+47*i
        actual,gp,upper=[float(p[k]) for k in ("actual","gp","gp_upper95")]
        c=RED if actual>upper else TEAL
        label(106,y,f"{float(p['R_A']):.2f} Å",23,RED if c==RED else INK,True)
        line(X(gp),y,X(upper),y,GRAY,2)
        line(X(upper),y-10,X(upper),y+10,GRAY,3)
        if c==RED:
            line(X(upper),y,X(actual),y,RED,2)
        dot(X(gp),y,BLUE,8)
        dot(X(actual),y,c,8)
        label(1505,y,f"{actual:.2f}",23,c,True,"rm")
    label(788,773,"Replay energy above the November reference (µEh, log scale)",22,INK,False,"mm")
    finish("forecast","Gold line marks 50 µEh. The Gaussian process upper limit is model-based. At 1.50 Å it was 25.94 µEh against 151.58 µEh observed.")


if __name__=="__main__":
    FIG.mkdir(parents=True,exist_ok=True)
    pts=table("endpoints")
    convergence(pts)
    resources(pts)
    forecasts()
