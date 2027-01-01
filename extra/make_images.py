#!/usr/bin/env python3
"""The pictures per raid for the README, made from the real files of the zones: images/raid-*.jpg, and the films in images/*.gif.

usage: ./build.sh first, then: python3 extra/make_images.py (the GIF needs ffmpeg)
New zone or another boss? Add it to the lists at the bottom. A design that more bosses use goes in one place, with their names below it.
The number behind a zone is the size of the boss, times the hidden scale of the model (the feet lines in src/visuals.txt).
"""
import glob, struct, subprocess, sys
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
class Moving:
    """Plays a zone from make_moving.py the way the game does: each layer has a bone that turns and grows, and a track for how visible it is."""
    def __init__(self,path,scale,view,P):
        r=self.r=open(B+path,'rb').read(); u=self.u=lambda o,k=1:struct.unpack_from(f'<{k}I',r,o); g=(np.arange(P)+.5)/P*2-1; self.x,self.y=-g[:,None]*view*np.ones(P),-g[None,:]*view*np.ones((P,1)); self.k=scale
        n,o=u(0x5C,2); self.t=[]
        for i in range(n):
            l,q=u(o+16*i+8,2); name=r[q:q+l].split(b'\0')[0].decode().split('\\')[1].upper(); a=Image.open([p for f in ('Spells','Spells1024') for p in glob.glob(B+f+'/*.blp') if p.split('/')[-1].upper()==name][0]).convert('RGBA'); self.t.append(np.asarray(a).astype(float))
        v=u(u(0x50)[0],11); self.b=[struct.unpack_from('<BbHHHhHHHHHHH',r,v[9]+24*k) for k in range(v[8])]
    def track(self,q,c,form,t,still):
        _,loop,_,_,n,at,_,to=struct.unpack_from('<hh6I',self.r,q)
        if not n: return still
        t=t*1000%self.u(self.u(0x18)[0]+4*loop)[0] if loop>=0 else t*1000; w=self.u(at,n); K=np.array([struct.unpack_from(f'<{c}{form}',self.r,to+j*c*struct.calcsize(form)) for j in range(n)],float); return [np.interp(t,w,K[:,j]) for j in range(c)]
    def frame(self,t,im):
        im,u=im.copy(),self.u
        for b in self.b:
            i=b[3]; q=u(0x38)[0]+108*i; see=self.track(u(0x68)[0]+28*i,1,'h',t,[0])[0]/32767
            if see<=0: continue
            _,_,z,w=self.track(q+40,4,'f',t,(0,0,0,1)); s=self.track(q+68,3,'f',t,(1,1,1))[0]*self.k; c,d=1-2*z*z,2*z*w; x,y=(self.x*c+self.y*d)/s,(self.y*c-self.x*d)/s
            V=np.array([struct.unpack_from('<3f',self.r,u(0x48)[0]+48*(4*i+k))[:2]+(1,)+struct.unpack_from('<2f',self.r,u(0x48)[0]+48*(4*i+k)+32) for k in range(4)]); M=np.linalg.lstsq(V[:,:3],V[:,3:],rcond=None)[0]; T=self.t[b[9]]; N=T.shape[0]
            p,h=((x*M[0,k]+y*M[1,k]+M[2,k]) for k in (0,1)); on=(p>0)&(p<1)&(h>0)&(h<1); step=max(1,round(N*abs(M[:2]).sum(0).max()/self.k*(self.x[0,0]-self.x[1,0])/2)); S=T[::step,::step] if step<2 else np.asarray(Image.fromarray(T.astype('u1')).resize((N//step,)*2,Image.BOX)).astype(float); n=S.shape[0]
            c=np.stack([map_coordinates(S[...,k],[h[on]*n-.5,p[on]*n-.5],order=1,mode='nearest') for k in range(4)],-1); a=c[:,3:]/255*see; im[on]=im[on]*(1-a)+c[:,:3]*a
        return im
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
def wide(name,title,note,path,scale,left,right,half,fl):
    """One long zone on its side. The boss looks to the right. left, right and half: yards to show."""
    G,TOP,W=22,104,1544; H=round(W*2*half/(left+right)); z=draw(path,scale,(left+right)/2,H,W,mid=(right-left)/2); z=np.rot90(z,-1); im=floor(*FLOORS[fl],W,W,5)[:H]; im=im*(1-z[...,3:]/255)+z[...,:3]
    o=Image.new('RGB',(W+2*G,TOP+H+G+44),(22,22,25)); D=ImageDraw.Draw(o); D.text((G+3,26),title,font=FONT(46),fill=(245,240,230)); w=D.textlength(note,font=FONT(24)); D.text((G+W-w-4,45),note,font=FONT(24),fill=(165,160,152)); o.paste(Image.fromarray(im.clip(0,255).astype('u1')),(G,TOP))
    X,Y=G+W*left/(left+right),TOP+H/2; q=(G+12,TOP+H+27)
    for x,y in ((X,Y),q): D.ellipse([x-8,y-8,x+8,y+8],fill=(20,20,20),outline=(255,255,255),width=4)
    D.text((G+31,TOP+H+12),'Onyxia. The arrows show which way she faces',font=FONT(23),fill=(165,160,152)); o.save(ROOT/'images'/f'{name}.jpg',quality=90); print(name,o.size)
def film(name,title,note,cols,cells,P=208,long=24.,rate=8):
    """The same layout as sheet(), but it moves. cells: boss, spell, floor, file, size of the boss, yards to show, seconds until it starts again."""
    G,TOP,CAP=14,58,48; rows=-(-len(cells)//cols); W,H=cols*(P+G)+G,TOP+rows*(P+CAP+G); o=Image.new('RGB',(W,H),(22,22,25)); D=ImageDraw.Draw(o); D.text((G+2,12),title,font=FONT(27),fill=(245,240,230)); w=D.textlength(note,font=FONT(14)); D.text((W-G-4-w,24),note,font=FONT(14),fill=(165,160,152)); todo=[]
    for k,(boss,spell,fl,file,scale,view,again) in enumerate(cells):
        X,Y=G+k%cols*(P+G),TOP+k//cols*(P+CAP+G); D.text((X+2,Y+P+5),boss,font=FONT(17),fill=(245,240,230)); D.text((X+2,Y+P+26),spell,font=FONT(14),fill=(178,172,164)); assert D.textlength(spell,font=FONT(14))<P-2,spell
        todo.append((X,Y,Moving(file,scale,view,P),np.ones((P,P,1))*np.array([FLOORS[fl]]).mean((0,1))*.92,again))
    out=[]
    for f in range(int(long*rate)):
        q=o.copy()
        for X,Y,z,fl,again in todo: q.paste(Image.fromarray(z.frame(f/rate%again,fl).clip(0,255).astype('u1')),(X,Y))
        out.append(q)
    to=ROOT/'images'/f'{name}.gif'      # one set of colors for the whole GIF and a plain floor, or the file gets too large for Discord (10 MB)
    subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(rate),'-i','-','-vf','split[a][b];[a]palettegen=max_colors=88:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle',str(to)],input=b''.join(q.tobytes() for q in out),check=True)
    print(name,(W,H),len(out),'frames',to.stat().st_size//1024,'KB'); assert to.stat().st_size<9.5*2**20
if __name__=='__main__':
    f=lambda d,fl,**k:dict(d,fl=fl,**k)
    shared=[('Ring of fire','MC: Geddon (Inferno)|BWL: Spellbinders, Hatchers|Karazhan 10: Grizikil',f(ring('FireRing',1,22),'stone')),('Alarm','Flashes when a Rain of Fire or Blizzard|lands, and on the bugs of the Twin Emperors',f(ring('Alarm',1,8),'stone'))]
    bwl=[('Firemaw, Ebonroc and Flamegor','Blackwing Lair. Wing Buffet: you fly this way',f(dict(items=[(S_('ConeWingBuffet'),1.3)],view=20,mid=10.5),'stone',dot=0.)),('Captain Drenn',"Ruins of Ahn'Qiraj. Lightning Cloud",f(ring('Lightning',1,11.3),'sand'))]
    aq40=[('Ouro','Sweep: the arrows show where you fly',f(ring('OuroSweep',7.5,32.3),'temple')),('Ouro','Sand Blast: he aims it forward',f(dict(items=[(S_('OuroSandBlast'),7.5)],view=32,mid=19),'temple',dot=0.)),('Ouro','Dirt mounds: the zone moves along',f(ring('SandCracks',2.25,9),'temple')),
      ('Viscidus','Poison clouds|Also: Lord Kri, when he dies',f(ring('PoisonPool',1,6),'temple')),('Twin Emperors','Blizzard',f(ring('IceShards',1,11),'temple')),("C'Thun",'Dark Glare, 3 seconds before',f(dict(items=[(S_('GlareStart'),1)],view=34,mid=30),'cave',dot=0.)),("C'Thun",'Dark Glare: it turns this way',f(dict(items=[(S_('GlareLeft'),1)],view=34,mid=30),'cave',dot=0.))]
    note='Colors and shapes as in the game. Not to scale.'
    sheet('raid-shared','Shared and other raids',note,2,shared); wide('raid-onyxia','Onyxia: Deep Breath','226 yards long, 76 yards wide',S_('BreathStrip'),1.8*5.5,46,196,45,'cave'); sheet('raid-bwl-aq20',"Blackwing Lair and Ruins of Ahn'Qiraj",'Not to scale.',2,bwl); sheet('raid-aq40',"Temple of Ahn'Qiraj",note,4,aq40)
    film('moving-zones',"Molten Core to Ahn'Qiraj",'As in the game, but not to scale.',3,(('Incindis','MC. Fire Nova: 4.5 s','fire',S_('IncindisNova'),1,2.9,6),('Baron Geddon','MC. Living Bomb: 8 s','fire',S_('LivingBomb'),1,21.3,8),('Baron Geddon','MC. Armageddon: 8 s','fire',S_('Armageddon'),4,23,8),
      ('Thaurissan','MC. Rune of Power','fire',S_('RunePower'),1,9.3,24),('Vaelastrasz','BWL. Burning Adrenaline: 20 s','stone',S_('Adrenaline'),1,11.9,24),('Kurinnaxx','AQ20. Sand Trap: silences you','sand','World/Kalimdor/Silithus/ActiveDoodads/AhnQirajDoor/AhnQirajSandTrap.m2',1,9.7,12),
      ('Anubisaths','AQ20 and AQ40. Explosion: 6 s','temple',S_('AnubisExplode'),1,2.8,8),('Battleguard Sartura','AQ40. Whirlwind','temple',S_('SarturaWhirl'),2.75,11.9,2),('Twin Emperors','AQ40. Exploding bugs: 3 s','temple',S_('BugExplode'),1,10,4)))
    film('naxxramas','Naxxramas','As in the game, but not to scale.',3,(("Anub'Rekhan",'Locust Swarm: 30 yards','stone',S_('Locusts'),1,34,12),('Grobbulus','Mutating Injection: 10 s','stone',S_('Mutation'),1,23,12),("Kel'Thuzad",'Detonate Mana: 5 s','cave',S_('ManaBomb'),1,12,6),('Sapphiron','Ice block: hide here','stone',S_('IceShelter'),1,4.8,2),("Kel'Thuzad",'Frost Blast: 5 hits','cave',S_('FrostCrystals'),1,4.5,6),("Kel'Thuzad",'Shadow Fissure: 3 s','cave',S_('ShadowEye'),1,6,4)),long=12.)
    film('fire-and-plague','More raids','Not to scale.',2,(('Rain of Fire','MC, BWL, Naxxramas, Timbermaw','stone',S_('Meteors'),1,11.8,4.8),('Anubisaths','AQ20 and AQ40. Plague: 40 s','temple',S_('Scarabs'),1,6,18)),long=14.4)
    film('timbermaw','Timbermaw Hold','As in the game, but not to scale.',3,(('Kodiak','Fearful Roar: 4 s','stone',S_('FearfulRoar'),1,11.8,6),('Loktanag','Infected Secretion: 30 s','cave',S_('Infected'),1,11.8,18),('Partath','Leeching Strike: 3.5 s','stone',S_('LeechStrike'),1,11.8,4.5),("Peroth'arn",'Flames of Purgation: 8 s','cave',S_('Thorns'),1,9.5,9),('Trioch','Flame Spew: stand behind him','cave',S_('FlameSpewSides'),3.5,43,4.5),('Trioch','Flame Spew: stand at his sides','cave',S_('FlameSpewRear'),3.5,43,4.5)),long=18.)
