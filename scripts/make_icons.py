"""Ritar appikonerna till PWA:n (icons/). Kör vid behov: python3 scripts/make_icons.py
Egen enkel design: två fjälltoppar med snö mot fjordblå himmel. Allt viktigt ligger
inom mittersta 80 %, så att ikonen tål att beskäras rund (maskable)."""
from PIL import Image, ImageDraw
import os
S=1024
SKY=(59,110,143)      # fjordblå #3B6E8F
FAR=(43,54,64)        # skiffer #2B3640
NEAR=(31,45,56)       # skiffertext #1F2D38
SNOW=(247,246,242)    # snövit #F7F6F2
SUN=(241,220,158)

def draw():
    im=Image.new('RGB',(S,S),SKY);d=ImageDraw.Draw(im)
    d.ellipse((640,230,780,370),fill=SUN)
    # bakre fjäll
    far=[(150,760),(430,380),(560,520),(700,410),(900,760)]
    d.polygon(far,fill=FAR)
    d.polygon([(430,380),(372,458),(410,445),(445,470),(482,446)],fill=SNOW)
    d.polygon([(700,410),(650,474),(690,462),(722,482),(752,456)],fill=SNOW)
    # främre fjäll
    near=[(80,860),(380,520),(520,640),(620,560),(944,860)]
    d.polygon(near,fill=NEAR)
    d.polygon([(380,520),(318,590),(360,578),(392,604),(430,575),(470,598)],fill=SNOW)
    d.polygon([(620,560),(574,612),(612,602),(642,622),(676,600)],fill=SNOW)
    # snötäcke längst ner
    d.rectangle((0,860,S,S),fill=SNOW)
    d.polygon([(0,860),(0,820),(200,850),(420,830),(640,852),(860,826),(S,846),(S,860)],fill=SNOW)
    return im

im=draw()
out=os.path.join(os.path.dirname(__file__),'..','icons')
for n,sz in [('icon-192.png',192),('icon-512.png',512),('apple-touch-icon.png',180),('favicon-32.png',32)]:
    im.resize((sz,sz),Image.LANCZOS).save(os.path.join(out,n),optimize=True)
print('klart')
