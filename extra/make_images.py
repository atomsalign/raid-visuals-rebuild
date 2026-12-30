#!/usr/bin/env python3
"""The pictures per raid for the README, made from the real files of the zones: images/raid-*.jpg.

usage: ./build.sh first, then: python3 extra/make_images.py
New zone or another boss? Add it to the lists at the bottom. A design that more bosses use goes in one place, with their names below it.
The number behind a zone is the size of the boss, times the hidden scale of the model (see ZONES in src/rebuild.cpp).
"""
import glob, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "extra/tools"))
import make_rings as m

B, T = str(ROOT / "work/includes") + "/", {}
def tex(d):
    t=d[0xA90:0xAAB].split(b'\0')[0].decode().split('\\')[1].upper()
    if t not in T:
        q=np.asarray(Image.open([p for p in glob.glob(B+'Spells1024/*.blp') if p.split('/')[-1].upper()==t][0]).convert('RGBA')).astype(float); T[t]=np.dstack([q[...,:3]*q[...,3:]/255,q[...,3]])
    return T[t]
def draw(path,scale,view,W,H,mid=0.,side=0.):
    """All flat pieces of the model, seen from above. Forward is up. view: yards from the middle to the top."""
    d=open(B+path,'rb').read(); n,o=struct.unpack_from('<2I',d,0x44); V=np.array([struct.unpack_from('<3f',d,o+48*i)+struct.unpack_from('<2f',d,o+48*i+32) for i in range(n)])
    S=2; w,h=W*S,H*S; j,i=np.meshgrid(np.arange(w)+.5,np.arange(h)+.5); k=2*view/h; f=(h/2-i)*k+mid; l=(w/2-j)*k+side; out=np.zeros((h,w,4)); t=tex(d); N=t.shape[0]
    # smaller version when zoomed out, as the game does
    for g in range(0,n-3,4):
        q=V[g:g+4]; x0,x1=q[:,0].min()*scale,q[:,0].max()*scale; y0,y1=q[:,1].min()*scale,q[:,1].max()*scale
        if x1-x0<1e-6 or y1-y0<1e-6: continue
        M=np.linalg.lstsq(np.c_[q[:,0]*scale,q[:,1]*scale,np.ones(4)],q[:,3:5],rcond=None)[0]; on=(f>=x0)&(f<x1)&(l>=y0)&(l<y1)
        if not on.any(): continue
        u=f[on]*M[0,0]+l[on]*M[1,0]+M[2,0]; v=f[on]*M[0,1]+l[on]*M[1,1]+M[2,1]; out[on]=np.stack([map_coordinates(t[...,c],[v*N-.5,u*N-.5],order=1,mode='nearest') for c in range(4)],-1)
    return out.reshape(H,S,W,S,4).mean((1,3))
FONT=lambda s:ImageFont.load_default(s)
noise=np.stack([m.clouds(90,8)]*3,-1); fine=np.stack([m.clouds(23,40)]*3,-1)
def floor(lo,hi,W,H,seed):
    n=(noise*.72+fine*.28)[...,0]; n=np.rot90(n,seed%4); n=n[:,::-1] if seed//4%2 else n; q=760; ox,oy=(seed*97)%(1024-q),(seed*61)%(1024-q); n=n[oy:oy+q,ox:ox+q]
    a=np.asarray(Image.fromarray((n*255).clip(0,255).astype('uint8')).resize((max(W,H),max(W,H)),Image.BICUBIC)).astype(float)[:H,:W,None]/255
    return np.array(lo)+(np.array(hi)-np.array(lo))*a
FLOORS={'fire':((34,26,26),(88,62,54)),'stone':((38,36,40),(86,80,80)),'sand':((104,84,56),(188,156,108)),'temple':((58,46,34),(118,96,68)),'cave':((30,28,36),(80,70,72))}
SPOT=(255,255,255)
def panel(items,fl,W,H,seed,dot=None,view=1,mid=0.):
    im=floor(*FLOORS[fl],W,H,seed)
    for p,s in items: q=draw(p,s,view,W,H,mid); im=im*(1-q[...,3:]/255)+q[...,:3]
    yy,xx=np.mgrid[0:H,0:W]; e=np.minimum(np.minimum(xx,W-1-xx),np.minimum(yy,H-1-yy)); im*=np.clip(.72+.28*e/40.,0,1)[...,None]
    im=Image.fromarray(im.clip(0,255).astype('uint8'))
    if dot is not None:
        D=ImageDraw.Draw(im); y=H/2-(dot-mid)/view*H/2; D.ellipse((W/2-8,y-8,W/2+8,y+8),fill=(20,20,22),outline=SPOT,width=3)
    return im
S_=lambda n:'Spells/'+n+'.m2'
def ring(n,s,size,extra=()): return dict(items=[(S_(n),s),*[(S_(e),1) for e in extra]],view=size*1.07)
def sheet(name,title,note,cols,cells,P=500):
    G,TOP,CAP=22,104,46+30*max(len(c[1].split('|')) for c in cells); rows=-(-len(cells)//cols); W=cols*(P+G)+G; H=TOP+rows*(P+CAP+G)+(34 if any('dot' in c[2] for c in cells) else 0)
    o=Image.new('RGB',(W,H),(22,22,25)); D=ImageDraw.Draw(o); D.text((G+2,24),title,font=FONT(46),fill=(245,240,230)); w=D.textlength(note,font=FONT(24)); assert W-G-4-w>D.textlength(title,font=FONT(46))+G+20,title; D.text((W-G-4-w,42),note,font=FONT(24),fill=(165,160,152))
    for k,(boss,spell,c) in enumerate(cells):
        c=dict(c); fl=c.pop('fl'); r=k//cols; left=(W-(min(cols,len(cells)-r*cols)*(P+G)-G))//2; X,Y=left+k%cols*(P+G),TOP+r*(P+CAP+G)
        im=panel(c['items'],fl,P,P,k*3+len(title),c.get('dot'),c['view'],c.get('mid',0.)); mask=Image.new('L',(P*2,P*2)); ImageDraw.Draw(mask).rounded_rectangle((0,0,P*2-1,P*2-1),28,fill=255); o.paste(im,(X,Y),mask.resize((P,P),Image.LANCZOS))
        D.text((X+4,Y+P+9),boss,font=FONT(29),fill=(245,240,230)); [D.text((X+4,Y+P+43+30*q),t,font=FONT(23),fill=(178,172,164)) for q,t in enumerate(spell.split('|'))]; assert all(D.textlength(t,font=FONT(23))<P-4 for t in spell.split('|')),spell
    if any('dot' in c[2] for c in cells):
        y=H-32; D.ellipse((G+4,y,G+20,y+16),fill=(20,20,22),outline=SPOT,width=3); D.text((G+30,y-5),'The boss, facing up',font=FONT(21),fill=(165,160,152))
    o.save(ROOT/'images'/f'{name}.jpg',quality=90); print(name,o.size)
if __name__=='__main__':
    f=lambda d,fl,**k:dict(d,fl=fl,**k)
    shared=[('Ring of fire','MC: Gehennas, Incindis, Geddon (Inferno)|BWL: Warlocks, Spellbinders, Hatchers|AQ20 and AQ40: exploding Anubisaths|Karazhan 10: Grizikil',f(ring('FireRingSmall',1,11),'stone')),('Alarm','Flashes when a Rain of Fire or Blizzard|lands, and on the bugs of the Twin Emperors',f(ring('Alarm',1,6.2),'stone')),
      ('Onyxia','Deep Breath: the way she faces in phase 2',f(dict(items=[(S_('BreathStrip'),1.8*5.5)],view=118,mid=75),'cave',dot=0.))]
    mc=[('Baron Geddon','Living Bomb: this player walks away',f(ring('LivingBomb',1,20),'fire')),('Baron Geddon','Armageddon, just before he dies',f(ring('Armageddon',4,22),'fire')),('Thaurissan','Rune of Power',f(ring('RunePower',1,8.8),'fire'))]
    bwl=[('Vaelastrasz','Burning Adrenaline: this player explodes|Also: the exploding bugs in AQ40',f(ring('Adrenaline',1,11.2),'stone')),('Firemaw, Ebonroc and Flamegor','Wing Buffet: the arrows show where you fly',f(dict(items=[(S_('ConeWingBuffet'),1.3)],view=20,mid=10.5),'stone',dot=0.))]
    aq20=[('Kurinnaxx','Sand Trap: silences you',f(dict(items=[('World/Kalimdor/Silithus/ActiveDoodads/AhnQirajDoor/AhnQirajSandTrap.m2',1)],view=9.7),'sand')),('Captain Drenn','Lightning Cloud',f(ring('Lightning',1,11.3),'sand'))]
    aq40=[('Battleguard Sartura','Whirlwind',f(ring('SarturaWhirl',2.75,11.2),'temple')),('Ouro','Sweep: the arrows show where you fly',f(ring('OuroSweep',7.5,32.3),'temple')),('Ouro','Sand Blast: he aims it forward',f(dict(items=[(S_('OuroSandBlast'),7.5)],view=32,mid=19),'temple',dot=0.)),('Ouro','Dirt mounds: the zone moves along',f(ring('SandCracks',2.25,9),'temple')),
      ('Viscidus','Poison clouds|Also: Lord Kri, when he dies',f(ring('PoisonPool',1,6),'temple')),('Twin Emperors','Blizzard',f(ring('IceShards',1,11),'temple')),("C'Thun",'Dark Glare, 3 seconds before',f(dict(items=[(S_('GlareStart'),1)],view=34,mid=30),'cave',dot=0.)),("C'Thun",'Dark Glare: it turns this way',f(dict(items=[(S_('GlareLeft'),1)],view=34,mid=30),'cave',dot=0.))]
    note='Colors and shapes as in the game. Not to scale.'
    sheet('raid-shared','Shared and other raids',note,3,shared); sheet('raid-mc','Molten Core',note,3,mc); sheet('raid-bwl','Blackwing Lair',note,2,bwl); sheet('raid-aq20',"Ruins of Ahn'Qiraj",note,2,aq20); sheet('raid-aq40',"Temple of Ahn'Qiraj",note,4,aq40)
