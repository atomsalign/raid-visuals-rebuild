"""The turtle of the window, in six states. The other costumes were ideas that are not in use."""
import math
STATES=[('ready','Ready'),('old','Out of date'),('working','Patching'),('done','Done'),('problem','Problem'),('test','Test mode')]
SHELL={'ready':('#2C7560','#3F937A','#6FC0A2','#0C2B25'),'old':('#7D5128','#A06B36','#CB965A','#2B190A'),'working':('#234A42','#306055','#417569','#0A211D'),'done':('#CB9634','#EBBE5B','#FFE9A8','#5A3C0C'),'problem':('#7C3A31','#A3534A','#CC8278','#2B0F0B'),'test':('#40599A','#6480BC','#9CB4E4','#121D3B')}
E0=math.radians(43); CX,CY,R=160,150,116
def P(lam,phi,k=1.0):
    l,f=math.radians(lam),math.radians(phi); x,y,z=math.cos(f)*math.sin(l),math.sin(f)*.94,math.cos(f)*math.cos(l)
    return CX+R*k*x*1.06, CY-R*k*(y*math.cos(E0)-z*math.sin(E0)), y*math.sin(E0)+z*math.cos(E0)
def top(a,b,k=1.0):                                                        # a flat drawing on the plate at the very top. 1 = its border
    return P(math.degrees(math.atan2(a,b)),90-20*math.hypot(a,b),k)
f1=lambda v:f'{v:.1f}'
def path(p,close=True): return 'M'+' L'.join(f1(a[0])+' '+f1(a[1]) for a in p)+('Z' if close else '')
def cell(l0,l1,p0,p1,s=0.,n=6):
    lm,pm=(l0+l1)/2,(p0+p1)/2; m=lambda v,c:c+(v-c)*(1-s); l0,l1,p0,p1=m(l0,lm),m(l1,lm),m(p0,pm),m(p1,pm); q=[]
    q+=[P(l0+(l1-l0)*i/n,p0) for i in range(n+1)]; q+=[P(l1-(l1-l0)*i/n,p1) for i in range(n+1)]; return q
def cap(s=0.): return [top(math.sin(math.radians(60*i+30))*(1-s),math.cos(math.radians(60*i+30))*(1-s)) for i in range(6)]
RING1=[0,60,-60,120,-120,180]; RING2=[-18,18,-54,54,-90,90]
def plates():
    out=[('cap',None,cap)]
    out+=[('r1',l,lambda s,l=l:cell(l-29,l+29,41,68.5,s)) for l in RING1]
    out+=[('r2',l,lambda s,l=l:cell(l-17,l+17,11,38.5,s)) for l in RING2]
    return out
def star(x,y,r,c,o=1): return f'<path d="M{x} {y-r}Q{x+r*.16} {y-r*.16} {x+r} {y}Q{x+r*.16} {y+r*.16} {x} {y+r}Q{x-r*.16} {y+r*.16} {x-r} {y}Q{x-r*.16} {y-r*.16} {x} {y-r}Z" fill="{c}" opacity="{o}"/>'
KIND={ # head: x and y radius, middle; skin: light, middle, dark, line
 'war':dict(hx=50,hy=42,hy0=234,skin=('#93B98A','#4F7F63','#254A3E','#0D211B'),spikes=.27,trim=True,eye=.62,line=3.2),
 'cute':dict(hx=70,hy=60,hy0=226,skin=('#C4EBBF','#7CC79A','#3F8F73','#1C4B3D'),spikes=0,trim=False,eye=1.18,line=2.4),
 'both':dict(hx=62,hy=53,hy0=228,skin=('#B1DDAC','#64A983','#2F6F5A','#123229'),spikes=.17,trim=True,eye=1.0,line=2.9)}
def turtle(kind,state,uid,lit=8,v='',ring=True):
    new=v!=''
    K=KIND[kind]; sl,sm,sd,ln=K['skin']; lw=K['line']; hx,hy,h0=K['hx'],K['hy'],K['hy0']; o=[]; a=o.append
    gold=SHELL['done']; col=SHELL[state]; war=kind=='war'; cute=kind=='cute'
    a(f'<defs><radialGradient id="{uid}s" cx="34%" cy="22%" r="85%"><stop offset="0" stop-color="{sl}"/><stop offset=".48" stop-color="{sm}"/><stop offset="1" stop-color="{sd}"/></radialGradient>'
      f'<radialGradient id="{uid}d" cx="33%" cy="18%" r="88%"><stop offset="0" stop-color="#fff" stop-opacity=".42"/><stop offset=".34" stop-color="#fff" stop-opacity=".05"/><stop offset=".68" stop-color="#03100e" stop-opacity=".16"/><stop offset="1" stop-color="#03100e" stop-opacity=".62"/></radialGradient>'
      f'<radialGradient id="{uid}g"><stop offset="0" stop-color="#030c0b" stop-opacity=".75"/><stop offset=".6" stop-color="#030c0b" stop-opacity=".45"/><stop offset="1" stop-color="#030c0b" stop-opacity="0"/></radialGradient>'
      f'<linearGradient id="{uid}m" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFE7A0"/><stop offset=".45" stop-color="#D49E3E"/><stop offset="1" stop-color="#7A5117"/></linearGradient>'
      f'<radialGradient id="{uid}w"><stop offset="0" stop-color="#FFF3C4" stop-opacity=".9"/><stop offset="1" stop-color="#FFC94F" stop-opacity="0"/></radialGradient></defs>')
    a(f'<ellipse cx="164" cy="292" rx="138" ry="24" fill="url(#{uid}g)"/>')
    if v=='ring' and ring:
        rc={'ready':('#CF4A1E','#FFB878'),'old':('#5C4630','#A98558'),'working':('#E0621E','#FFD27A'),'done':('#D9A03C','#FFF0B8'),'problem':('#A81C2A','#FF7C86'),'test':('#4A6BC4','#B9D0FF')}[state]
        e=lambda t,k=1.0:(160+154*k*math.sin(math.radians(t)),258+48*k*-math.cos(math.radians(t)))
        full=[e(t) for t in range(0,360,5)]; a(f'<path d="{path(full)}" fill="{rc[0]}" fill-opacity=".20" stroke="#04110F" stroke-width="13" stroke-opacity=".55"/>')
        part=[e(t) for t in range(0,(int(360*lit/13) if state=='working' else 360)+1,5)]
        if state=='working': a(f'<path d="{path(full)}" fill="none" stroke="#5A3420" stroke-width="5"/>')
        dash=' stroke-dasharray="20 15"' if state=='old' else ''
        for w,c,oo in ((15,rc[0],.35),(8,rc[0],1),(3,rc[1],1)): a(f'<path d="{path(part,False)}" fill="none" stroke="{c}" stroke-width="{w}" stroke-opacity="{oo}" stroke-linejoin="round"{dash}/>')
        for t in (90,270,127,233): 
            q=[e(t+d,k) for d,k in ((-6,.80),(0,.90),(6,.80))]; a(f'<path d="{path(q,False)}" fill="none" stroke="{rc[1]}" stroke-width="5" stroke-opacity=".9" stroke-linecap="round" stroke-linejoin="round"/>')
        if state=='working': x,y=part[-1]; a(f'<circle cx="{f1(x)}" cy="{f1(y)}" r="19" fill="url(#{uid}w)"/><circle cx="{f1(x)}" cy="{f1(y)}" r="6" fill="#FFF8E2"/>')
    if state=='done': a(f'<circle cx="160" cy="137" r="140" fill="url(#{uid}w)" opacity=".42"/>')
    # back feet, tail side
    for s in (-1,1): a(f'<path d="M{160+s*88} 208C{160+s*124} 206 {160+s*136} 232 {160+s*126} 254C{160+s*114} 262 {160+s*92} 258 {160+s*80} 244Z" fill="{sd}" stroke="{ln}" stroke-width="{lw}" stroke-linejoin="round"/>')
    # front feet
    for s in (-1,1):
        X=lambda v:f1(160+s*v)
        if war: a(f'<path d="M{X(50)} 214C{X(92)} 200 {X(124)} 226 {X(122)} 262C{X(120)} 284 {X(76)} 292 {X(58)} 280C{X(46)} 268 {X(44)} 236 {X(50)} 214Z" fill="url(#{uid}s)" stroke="{ln}" stroke-width="{lw}" stroke-linejoin="round"/>')
        else: a(f'<path d="M{X(54)} 226C{X(92)} 210 {X(126)} 236 {X(122)} 266C{X(118)} 288 {X(82)} 292 {X(64)} 280C{X(52)} 270 {X(48)} 244 {X(54)} 226Z" fill="url(#{uid}s)" stroke="{ln}" stroke-width="{lw}" stroke-linejoin="round"/>')
        for i,toe in enumerate((72,92,111)):
            y=(285,284,274)[i]
            if cute: a(f'<path d="M{X(toe-6)} {y-2}q{f1(s*6)} -9 {f1(s*12)} 0" fill="none" stroke="{ln}" stroke-width="2" stroke-linecap="round" opacity=".6"/>')
            else: a(f'<path d="M{X(toe-8)} {y-6}Q{X(toe)} {y-17} {X(toe+8)} {y-6}L{X(toe+1)} {y+(9 if war else 5)}Z" fill="#F2E6C4" stroke="{ln}" stroke-width="{lw*.7:.1f}" stroke-linejoin="round"/>')
        if not cute:                                                         # scales on the skin
            for x,y,r in ((84,238,6),(99,246,5.5),(88,256,5)): a(f'<path d="M{X(x-r)} {y}l{f1(s*r)} -{r} {f1(s*r)} {r} -{f1(s*r) if s>0 else f1(s*r)[1:] if False else r} {r}z" fill="{sd}" opacity=".45"/>' if False else f'<ellipse cx="{X(x)}" cy="{y}" rx="{r}" ry="{r*.75:.1f}" fill="{sd}" opacity=".42"/>')
    # shell: body, plates, dome
    rim=[P(l,2,1.0) for l in range(-96,97,6)]; back=[(CX+R*1.075*math.cos(math.radians(t)),CY-R*1.0*math.sin(math.radians(t))) for t in range(0,181,6)]
    body=[P(l,0,1.03) for l in range(-90,91,6)]+[(CX+R*1.09*math.cos(math.radians(t)),CY-R*1.0*math.sin(math.radians(t))) for t in range(0,181,6)]
    a(f'<path d="{path(body)}" fill="{col[3]}" stroke="{ln}" stroke-width="{lw+1.4:.1f}" stroke-linejoin="round"/>')
    ps=plates(); order=[i for i,(k,l,_) in enumerate(ps)]
    def spike(lam,phi,h,w):
        b=P(lam,phi); t=P(lam,phi+4,1+h); dx,dy=t[0]-b[0],t[1]-b[1]; q=math.hypot(dx,dy) or 1; nx,ny=-dy/q*w,dx/q*w
        if q<9: return ''
        return f'<path d="M{f1(b[0]-nx)} {f1(b[1]-ny)}Q{f1(b[0]-dx*.12)} {f1(b[1]-dy*.12+3)} {f1(b[0]+nx)} {f1(b[1]+ny)}L{f1(t[0])} {f1(t[1])}Z" fill="#EFE0B8" stroke="{ln}" stroke-width="{lw*.75:.1f}" stroke-linejoin="round"/><path d="M{f1(b[0]+nx*.2)} {f1(b[1]+ny*.2)}L{f1(b[0]+nx)} {f1(b[1]+ny)}L{f1(t[0])} {f1(t[1])}Z" fill="#8D7443" opacity=".55"/>'
    if K['spikes'] and v!='forest':
        for l in (180,120,-120): a(spike(l,50,K['spikes'],10 if war else 8))
    for i in (6,4,5,0,2,3,1,11,12,9,10,7,8):
        k,l,g=ps[i]; on=state=='working' and i<lit; c=gold if on else col
        a(f'<path d="{path(g(.05))}" fill="{c[0]}" stroke="{c[3]}" stroke-width="{1.4 if cute else 2}" stroke-linejoin="round"/>')
        a(f'<path d="{path(g(.26 if not cute else .22))}" fill="{c[1]}" stroke="{c[3]}" stroke-opacity=".35" stroke-width="1" stroke-linejoin="round"/>')
        if k!='cap' or not war: a(f'<path d="{path(g(.58))}" fill="{c[2]}" opacity=".9"/>')
        q=g(.12); n=len(q)//2
        if k!='cap': a(f'<path d="{path(q[n:],False)}" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="{2 if cute else 1.7}" stroke-linecap="round" stroke-linejoin="round"/>')
    if war:                                                                  # a carved sign in the top plate, of my own: a wave under a sun
        glow={'ready':'#B8FFE0','old':'#C79A5C','working':'#FFF0B0','done':'#FFFFFF','problem':'#FF9C84','test':'#CFE2FF'}[state]
        for w,oo in ((7,.28),(2.8,1)):
            if state=='old' and w==7: continue
            ring=[top(.24*math.sin(t*.3491),-.22+.24*math.cos(t*.3491)) for t in range(18)]
            wave=[top(-.6+1.2*t/20,.36+.13*math.sin(t*.63)) for t in range(21)]
            a(f'<path d="{path(ring)}" fill="none" stroke="{glow}" stroke-opacity="{oo}" stroke-width="{w}" stroke-linejoin="round"/><path d="{path(wave,False)}" fill="none" stroke="{glow}" stroke-opacity="{oo}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
    a(f'<path d="{path(body)}" fill="url(#{uid}d)"/>')
    if new:
        arc=[(CX+R*1.045*math.cos(math.radians(t)),CY-R*.955*math.sin(math.radians(t))) for t in range(104,172,4)]
        a(f'<path d="{path(arc,False)}" fill="none" stroke="#EFFFF6" stroke-opacity=".55" stroke-width="3.2" stroke-linecap="round"/>')
    if v=='forest':
        def shroom(l,p,z,cc):
            x,y,_=P(l,p); a(f'<path d="M{f1(x-z*.3)} {f1(y)}L{f1(x-z*.24)} {f1(y-z)}H{f1(x+z*.24)}L{f1(x+z*.3)} {f1(y)}Z" fill="#EFE4C6" stroke="{ln}" stroke-width="2" stroke-linejoin="round"/><path d="M{f1(x-z)} {f1(y-z*.8)}C{f1(x-z)} {f1(y-z*2.1)} {f1(x+z)} {f1(y-z*2.1)} {f1(x+z)} {f1(y-z*.8)}Q{f1(x)} {f1(y-z*.45)} {f1(x-z)} {f1(y-z*.8)}Z" fill="{cc}" stroke="{ln}" stroke-width="2.4" stroke-linejoin="round"/><circle cx="{f1(x-z*.35)}" cy="{f1(y-z*1.25)}" r="{z*.17:.1f}" fill="#FFF3DC"/><circle cx="{f1(x+z*.32)}" cy="{f1(y-z*1.1)}" r="{z*.13:.1f}" fill="#FFF3DC"/>')
        for l,p in ((-28,74),(20,70),(-66,44),(-54,32),(58,50),(72,40),(4,82)):
            x,y,_=P(l,p); a(f'<g fill="#6E9A45" stroke="#2C4119" stroke-width="1.6"><circle cx="{f1(x-9)}" cy="{f1(y+2)}" r="7"/><circle cx="{f1(x+8)}" cy="{f1(y+3)}" r="6.5"/><circle cx="{f1(x)}" cy="{f1(y-3)}" r="8.5"/></g><circle cx="{f1(x-2)}" cy="{f1(y-6)}" r="3" fill="#A9CC72"/>')
        shroom(-64,40,17,'#C8553D'); shroom(-48,30,11,'#D9774A'); shroom(66,46,14,'#C8553D')
        x,y,_=P(0,90); a(f'<path d="M{f1(x)} {f1(y+2)}C{f1(x-5)} {f1(y-14)} {f1(x+4)} {f1(y-24)} {f1(x)} {f1(y-38)}" fill="none" stroke="{ln}" stroke-width="8" stroke-linecap="round"/><path d="M{f1(x)} {f1(y+2)}C{f1(x-5)} {f1(y-14)} {f1(x+4)} {f1(y-24)} {f1(x)} {f1(y-38)}" fill="none" stroke="#8A6238" stroke-width="4" stroke-linecap="round"/>')
        for q,c in ((f'M{f1(x)} {f1(y-36)}C{f1(x-8)} {f1(y-60)} {f1(x-34)} {f1(y-62)} {f1(x-42)} {f1(y-52)}C{f1(x-34)} {f1(y-32)} {f1(x-14)} {f1(y-28)} {f1(x)} {f1(y-36)}Z','#9CCB5B'),(f'M{f1(x)} {f1(y-36)}C{f1(x+6)} {f1(y-58)} {f1(x+28)} {f1(y-64)} {f1(x+38)} {f1(y-56)}C{f1(x+34)} {f1(y-36)} {f1(x+14)} {f1(y-28)} {f1(x)} {f1(y-36)}Z','#7DB548')): a(f'<path d="{q}" fill="{c}" stroke="{ln}" stroke-width="2.8" stroke-linejoin="round"/>')
    # the rim
    lo=[P(l,-3 if K["trim"] else -1,1.05) for l in range(-94,95,4)]; hi=[P(l,9,1.0) for l in range(94,-95,-4)]
    if K['trim']:
        a(f'<path d="{path(lo+hi)}" fill="url(#{uid}m)" stroke="{ln}" stroke-width="{lw:.1f}" stroke-linejoin="round"/>')
        for l in (-84,-66,-48,48,66,84): x,y,_=P(l,3,1.03); a(f'<circle cx="{f1(x)}" cy="{f1(y)}" r="3.4" fill="#FFF0BE" stroke="#6B4512" stroke-width="1.3"/>')
    else: a(f'<path d="{path(lo+hi)}" fill="{col[2]}" stroke="{ln}" stroke-width="{lw:.1f}" stroke-linejoin="round"/>')
    if K['spikes'] and v!='forest':
        for l in (60,-60):                                                   
            x,y,_=P(l,53); t=-14 if l<0 else 14
            a(f'<g transform="rotate({t} {f1(x)} {f1(y)})"><path d="M{f1(x-7.5)} {f1(y-.5)}Q{f1(x)} {f1(y+6)} {f1(x+7.5)} {f1(y-.5)}L{f1(x)} {f1(y-25)}Z" fill="#EFE0B8" stroke="{ln}" stroke-width="{lw*.75:.1f}" stroke-linejoin="round"/><path d="M{f1(x+1.5)} {f1(y+2)}Q{f1(x+5)} {f1(y+2)} {f1(x+7.5)} {f1(y-.5)}L{f1(x)} {f1(y-25)}Z" fill="#8D7443" opacity=".55"/></g>')
        for l in (90,-90): a(spike(l,25,K['spikes']*.95,10 if war else 8))
    if v=='winter':                                                          # a thick fur collar, and snow on the shell
        z=[P(t,66-9*abs(math.sin(math.radians(t*2.5)))**.7*(1 if abs(t)<115 else .3),1.025) for t in range(-180,180,18)]; m=[((z[k][0]+z[(k+1)%len(z)][0])/2,(z[k][1]+z[(k+1)%len(z)][1])/2) for k in range(len(z))]
        d=f'M{f1(m[-1][0])} {f1(m[-1][1])}'+''.join(f'Q{f1(z[k][0])} {f1(z[k][1])} {f1(m[k][0])} {f1(m[k][1])}' for k in range(len(z)))+'Z'
        a(f'<path d="{d}" fill="#B7CCD9" stroke="{ln}" stroke-width="{lw:.1f}" stroke-linejoin="round" transform="translate(0 3)"/><path d="{d}" fill="#F4FAFD"/>')
        for rr,n,sz,c in ((1.13,15,17,'#A9BBC6'),(1.0,13,17,'#E4EDF2')):
            pts=[(160+hx*1.12*rr*math.sin(math.radians(-128+256*k/(n-1))),h0+8-hy*1.06*rr*math.cos(math.radians(-128+256*k/(n-1)))) for k in range(n)]
            a(f'<g fill="{c}" stroke="{ln}" stroke-width="{2*lw:.1f}">'+''.join(f'<circle cx="{f1(x)}" cy="{f1(y)}" r="{sz}"/>' for x,y in pts)+'</g><g fill="'+c+'">'+''.join(f'<circle cx="{f1(x)}" cy="{f1(y)}" r="{sz}"/>' for x,y in pts)+'</g>'+f'<g fill="none" stroke="#7E95A3" stroke-width="2" stroke-linecap="round" stroke-opacity=".7">'+''.join(f'<path d="M{f1(x-7)} {f1(y-6)}q6 -5 12 1"/>' for x,y in pts[1:-1:2])+'</g>')
    # head
    H=lambda x,y:(160+x*hx,h0+y*hy)
    if war: d=f'M{160-hx} {h0+4}C{160-hx-4} {h0-hy*.8} {160-hx*.6} {h0-hy} 160 {h0-hy}C{160+hx*.6} {h0-hy} {160+hx+4} {h0-hy*.8} {160+hx} {h0+4}C{160+hx} {h0+hy*.62} {160+hx*.46} {h0+hy} 160 {h0+hy+7}C{160-hx*.46} {h0+hy} {160-hx} {h0+hy*.62} {160-hx} {h0+4}Z'
    else: d=f'M{160-hx} {h0+6}C{160-hx-2} {h0-hy*.72} {160-hx*.62} {h0-hy} 160 {h0-hy}C{160+hx*.62} {h0-hy} {160+hx+2} {h0-hy*.72} {160+hx} {h0+6}C{160+hx} {h0+hy*.78} {160+hx*.55} {h0+hy} 160 {h0+hy}C{160-hx*.55} {h0+hy} {160-hx} {h0+hy*.78} {160-hx} {h0+6}Z'
    a(f'<ellipse cx="160" cy="{h0-6}" rx="{hx+7}" ry="{hy+4}" fill="#03100e" opacity=".32"/><path d="{d}" fill="url(#{uid}s)" stroke="{ln}" stroke-width="{lw+.6:.1f}" stroke-linejoin="round"/>')
    if not cute:
        for x,y,r in ((0,-.74,8),(-.27,-.62,7),(.27,-.62,7),(0,-.44,6)): X,Y=H(x,y); a(f'<path d="M{f1(X-r)} {f1(Y)}L{f1(X-r*.5)} {f1(Y-r*.7)}H{f1(X+r*.5)}L{f1(X+r)} {f1(Y)}L{f1(X+r*.5)} {f1(Y+r*.7)}H{f1(X-r*.5)}Z" fill="{sd}" opacity=".5"/>')
    a(f'<path d="M{160-hx*.62} {f1(h0-hy*.66)}Q{160-hx*.3} {f1(h0-hy*.93)} {160+hx*.1} {f1(h0-hy*.9)}" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="{4 if cute else 3}" stroke-linecap="round"/>')
    ex=hx*(.50 if war else .47); ey=h0+(hy*-.02 if war else hy*.02); er=(11 if war else 13.5)*K['eye'] if not war else 9
    er={'war':9,'cute':17,'both':14.5}[kind]
    iris={'war':'#FFC445','cute':'#2A5A4A','both':'#C98A1E'}[kind]
    look={'working':(0,-.28)}.get(state,(0,0))
    for s in (-1,1):
        x=160+s*ex; dy=0
        if new and state=='old': continue
        if state=='done':
            a(f'<path d="M{f1(x-er)} {f1(ey+er*.35)}Q{f1(x)} {f1(ey-er*1.1)} {f1(x+er)} {f1(ey+er*.35)}" fill="none" stroke="{ln}" stroke-width="{er*.34:.1f}" stroke-linecap="round"/>'); continue
        a(f'<ellipse cx="{f1(x)}" cy="{f1(ey)}" rx="{er}" ry="{er*(.86 if war else 1.12):.1f}" fill="{"#1A1408" if war else "#FFFDF2"}" stroke="{ln}" stroke-width="{lw*.85:.1f}"/>')
        px,py=x-s*er*.12+look[0]*er,ey+er*.08+look[1]*er
        a(f'<ellipse cx="{f1(px)}" cy="{f1(py)}" rx="{er*.72:.1f}" ry="{er*(.66 if war else .86):.1f}" fill="{iris}"/><ellipse cx="{f1(px)}" cy="{f1(py)}" rx="{er*(.26 if war else .46):.1f}" ry="{er*(.6 if war else .6):.1f}" fill="#0C1512"/><circle cx="{f1(px-er*.24)}" cy="{f1(py-er*.34)}" r="{er*.24:.1f}" fill="#fff"/>')
        if not war: a(f'<circle cx="{f1(px+er*.26)}" cy="{f1(py+er*.34)}" r="{er*.12:.1f}" fill="#fff" opacity=".9"/>')
        if state=='old': a(f'<path d="M{f1(x-er-1.5)} {f1(ey+er*.1)}A{er+1.5} {er*1.25:.1f} 0 0 1 {f1(x+er+1.5)} {f1(ey+er*.1)}Z" fill="{sm}" stroke="{ln}" stroke-width="{lw*.85:.1f}" stroke-linejoin="round"/>')
        if war or state=='problem':                                          # brows
            i,u={'problem':(-7,5),'old':(2,2),'working':(5,-2)}.get(state,(4,-5)); y=ey-er*(1.15 if war else 1.42); w=er*1.25
            a(f'<path d="M{f1(x-s*w*.8)} {f1(y+i)}L{f1(x+s*w)} {f1(y+u)}" stroke="{ln}" stroke-width="{7 if war else 4.5}" stroke-linecap="round"/>'+(f'<path d="M{f1(x-s*w*.8)} {f1(y+i)}L{f1(x+s*w)} {f1(y+u)}" stroke="{sm}" stroke-width="3" stroke-linecap="round"/>' if war else ''))
        if not war: a(f'<ellipse cx="{f1(160+s*hx*.74)}" cy="{f1(h0+hy*.42)}" rx="{9 if cute else 7.5}" ry="{5.5 if cute else 4.5}" fill="#F08A78" opacity="{.62 if cute else .5}"/>')
    if new and state=='old':                                                 # a sleeping mask
        y=ey-1; w=hx*.80
        a(f'<path d="M{f1(160-hx*.99)} {f1(y+3)}Q{f1(160-hx*.8)} {f1(y-3)} {f1(160-w)} {f1(y-4)}M{f1(160+hx*.99)} {f1(y+3)}Q{f1(160+hx*.8)} {f1(y-3)} {f1(160+w)} {f1(y-4)}" stroke="{ln}" stroke-width="8" stroke-linecap="round"/><path d="M{f1(160-w)} {f1(y-10)}C{f1(160-w*.8)} {f1(y-24)} {f1(160-w*.2)} {f1(y-22)} 160 {f1(y-15)}C{f1(160+w*.2)} {f1(y-22)} {f1(160+w*.8)} {f1(y-24)} {f1(160+w)} {f1(y-10)}C{f1(160+w*1.05)} {f1(y+18)} {f1(160+w*.35)} {f1(y+24)} 160 {f1(y+7)}C{f1(160-w*.35)} {f1(y+24)} {f1(160-w*1.05)} {f1(y+18)} {f1(160-w)} {f1(y-10)}Z" fill="#7C6BB0" stroke="{ln}" stroke-width="{lw:.1f}" stroke-linejoin="round"/><path d="M{f1(160-w*.86)} {f1(y-9)}C{f1(160-w*.7)} {f1(y-18)} {f1(160-w*.3)} {f1(y-17)} {f1(160-w*.1)} {f1(y-12)}" fill="none" stroke="#C3B6EC" stroke-width="2.6" stroke-linecap="round"/>')
        for s in (-1,1): x=160+s*w*.5; a(f'<path d="M{f1(x-10)} {f1(y-3)}Q{f1(x)} {f1(y+7)} {f1(x+10)} {f1(y-3)}M{f1(x-7)} {f1(y+1.5)}l-3 5M{f1(x)} {f1(y+3)}v6M{f1(x+7)} {f1(y+1.5)}l3 5" fill="none" stroke="#F3ECFF" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>')
    if v=='knight':
        t=h0-hy
        a(f'<path d="M164 {t-2}C168 {t-38} 206 {t-56} 238 {t-34}C224 {t-34} 226 {t-24} 234 {t-14}C216 {t-22} 214 {t-10} 218 {t+2}C200 {t-12} 184 {t-8} 176 {t+6}Z" fill="#C8443A" stroke="{ln}" stroke-width="2.8" stroke-linejoin="round"/><path d="M172 {t-6}C180 {t-28} 200 {t-40} 222 {t-38}" fill="none" stroke="#FF9D86" stroke-width="3" stroke-linecap="round"/>')
        a(f'<path d="M94 {t+44}C88 {t+4} 122 {t-10} 160 {t-10}C198 {t-10} 232 {t+4} 226 {t+44}C227 {t+56} 224 {t+64} 220 {t+70}L211 {t+45}Q190 {t+28} 170 {t+36}L166 {t+66}L160 {t+72}L154 {t+66}L150 {t+36}Q130 {t+28} 109 {t+45}L100 {t+70}C96 {t+64} 93 {t+56} 94 {t+44}Z" fill="#8FA3AE" stroke="{ln}" stroke-width="{lw+.5:.1f}" stroke-linejoin="round"/>')
        a(f'<path d="M104 {t+34}C104 {t+8} 130 {t} 152 {t-1}" fill="none" stroke="#F1F8FC" stroke-width="5" stroke-opacity=".85" stroke-linecap="round"/><path d="M192 {t+1}C212 {t+8} 222 {t+24} 219 {t+44}L212 {t+38}C206 {t+22} 198 {t+10} 192 {t+1}Z" fill="#3D4F5A" opacity=".5"/>')
        a(f'<path d="M152 {t-10}H168L167 {t+64}L160 {t+71}L153 {t+64}Z" fill="url(#{uid}m)" stroke="{ln}" stroke-width="2.4" stroke-linejoin="round"/><path d="M109 {t+44}Q130 {t+27} 151 {t+35}M211 {t+44}Q190 {t+27} 169 {t+35}" fill="none" stroke="{ln}" stroke-width="7.5"/><path d="M109 {t+44}Q130 {t+27} 151 {t+35}M211 {t+44}Q190 {t+27} 169 {t+35}" fill="none" stroke="#E0AE4C" stroke-width="4"/>')
        for X in (104,216): a(f'<circle cx="{X}" cy="{t+54}" r="3" fill="#FFF0BE" stroke="{ln}" stroke-width="1.4"/>')
    if v=='mage':
        t=h0-hy; hc={'ready':'#5B4BA0'}.get(state,'#5B4BA0')
        a(f'<path d="M112 {t+12}C120 {t-26} 134 {t-62} 168 {t-88}C190 {t-100} 214 {t-92} 222 {t-74}C206 {t-78} 196 {t-72} 192 {t-58}C200 {t-34} 206 {t-10} 208 {t+12}Z" fill="{hc}" stroke="{ln}" stroke-width="{lw+.4:.1f}" stroke-linejoin="round"/><path d="M126 {t-2}C134 {t-34} 146 {t-58} 172 {t-78}" fill="none" stroke="#A99BE6" stroke-width="5" stroke-linecap="round" stroke-opacity=".9"/><path d="M182 {t-52}C192 {t-32} 198 {t-10} 200 {t+8}L184 {t+8}C186 {t-14} 184 {t-34} 182 {t-52}Z" fill="#2B2058" opacity=".45"/>')
        a(f'<ellipse cx="160" cy="{t+15}" rx="86" ry="17" fill="{hc}" stroke="{ln}" stroke-width="{lw+.4:.1f}"/><path d="M84 {t+12}Q110 {t+1} 134 {t+1}" fill="none" stroke="#A99BE6" stroke-width="4" stroke-linecap="round"/><path d="M113 {t+6}Q160 {t+22} 207 {t+6}L205 {t-8}Q160 {t+8} 116 {t-8}Z" fill="url(#{uid}m)" stroke="{ln}" stroke-width="2.4" stroke-linejoin="round"/>')
        for X,Y,r in ((150,t-30,9),(172,t-58,6),(182,t-22,5.5)): a(star(X,Y,r,'#FFE9A8'))
    # mouth
    my=h0+hy*(.60 if war else .50); mw=hx*(.42 if war else .22)
    for s in (-1,1): a(f'<ellipse cx="{160+s*4}" cy="{f1(h0+hy*(.26 if war else .27))}" rx="1.5" ry="2.1" fill="{ln}"/>')
    st=f'fill="none" stroke="{ln}" stroke-width="{lw:.1f}" stroke-linecap="round" stroke-linejoin="round"'
    if state in('ready','test'): a(f'<path d="M{160-mw} {f1(my-3)}Q160 {f1(my+(8 if not war else 5))} {160+mw} {f1(my-3)}" {st}/>')
    elif state=='done': a(f'<path d="M{160-mw*1.15} {f1(my-5)}Q160 {f1(my+1)} {160+mw*1.15} {f1(my-5)}Q{160+mw*.8} {f1(my+15)} 160 {f1(my+15)}Q{160-mw*.8} {f1(my+15)} {160-mw*1.15} {f1(my-5)}Z" fill="#6B231E" stroke="{ln}" stroke-width="{lw:.1f}" stroke-linejoin="round"/><path d="M{160-mw*.55} {f1(my+12)}Q160 {f1(my+3)} {160+mw*.55} {f1(my+12)}Q160 {f1(my+16)} {160-mw*.55} {f1(my+12)}Z" fill="#EE8374"/>')
    elif state=='working': a(f'<path d="M{160-mw*.8} {f1(my)}H{160+mw*.8}" {st}/><path d="M{160+mw*.1:.1f} {f1(my)}v5q{mw*.26:.1f} 7 {mw*.52:.1f} 0v-5z" fill="#EE8374" stroke="{ln}" stroke-width="{lw*.7:.1f}" stroke-linejoin="round"/>')
    elif state=='problem': a(f'<path d="M{160-mw} {f1(my+5)}Q160 {f1(my-7)} {160+mw} {f1(my+5)}" {st}/>')
    else: a(f'<path d="M{160-mw*.7} {f1(my+1)}Q160 {f1(my+3)} {160+mw*.7} {f1(my+1)}" {st}/>')
    if war or kind=='both':                                                  # two small tusks
        z,y=(mw*.92,my) if war else (mw*1.25,my-1)
        if state!='done' or war:
            for s in (-1,1): a(f'<path d="M{f1(160+s*z-4)} {f1(y+1)}L{f1(160+s*(z+1.5))} {f1(y-(13 if war else 8))}L{f1(160+s*z+4)} {f1(y+1)}Z" fill="#F7EDCF" stroke="{ln}" stroke-width="{lw*.6:.1f}" stroke-linejoin="round"/>')
    if v=='forest':
        lc={'ready':'#9BF5CF','old':'#6B5B3C','working':'#FFD676','done':'#FFF1B4','problem':'#FF8A70','test':'#A9C6FF'}[state]; x,y,_=P(-83,12); y+=6
        if state!='old': a(f'<defs><radialGradient id="{uid}l"><stop offset="0" stop-color="{lc}" stop-opacity=".75"/><stop offset="1" stop-color="{lc}" stop-opacity="0"/></radialGradient></defs><circle cx="{f1(x)}" cy="{f1(y+32)}" r="46" fill="url(#{uid}l)"/>')
        a(f'<path d="M{f1(x)} {f1(y)}v13" stroke="{ln}" stroke-width="3.4"/><path d="M{f1(x-10)} {f1(y+20)}L{f1(x-6)} {f1(y+13)}H{f1(x+6)}L{f1(x+10)} {f1(y+20)}Z" fill="url(#{uid}m)" stroke="{ln}" stroke-width="2.2" stroke-linejoin="round"/><rect x="{f1(x-9)}" y="{f1(y+20)}" width="18" height="22" rx="3" fill="{lc}" stroke="{ln}" stroke-width="2.4"/><path d="M{f1(x)} {f1(y+20)}v22" stroke="{ln}" stroke-width="1.8" stroke-opacity=".7"/><path d="M{f1(x-11)} {f1(y+42)}h22v5h-22z" fill="url(#{uid}m)" stroke="{ln}" stroke-width="2.2" stroke-linejoin="round"/>')
    # what goes with the state
    if state=='done':
        for x,y,r in ((40,70,15),(284,58,18),(262,20,9),(64,26,9),(296,132,9)): a(star(x,y,r,'#FFF3C4'))
    if state=='problem':
        x,y=160+hx*.98,h0-hy*.62; a(f'<path d="M{f1(x)} {f1(y-15)}C{f1(x+4)} {f1(y-6)} {f1(x+10)} {f1(y)} {f1(x+10)} {f1(y+6)}A10 10 0 0 1 {f1(x-10)} {f1(y+6)}C{f1(x-10)} {f1(y)} {f1(x-4)} {f1(y-6)} {f1(x)} {f1(y-15)}Z" fill="#9FDCF2" stroke="{ln}" stroke-width="2.4"/><path d="M{f1(x-5)} {f1(y+5)}q1 5 5 6" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>')
    if state=='old':
        for x,y,z in ((258,58,13),(276,36,17),(297,12,22)): a(f'<path d="M{x-z/2} {y-z/2}h{z}l-{z} {z}h{z}" fill="none" stroke="#F0DDB4" stroke-width="{z*.2:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
        for l,p in ((-76,50),(70,34),(-30,22)): x,y,_=P(l,p); a(f'<g fill="#7E9C4C" stroke="#33451B" stroke-width="1.3"><circle cx="{f1(x-7)}" cy="{f1(y+1)}" r="5.5"/><circle cx="{f1(x+6)}" cy="{f1(y+2)}" r="5"/><circle cx="{f1(x)}" cy="{f1(y-3)}" r="6.5"/></g>')
    if state=='working':
        for x,y,r in ((52,60,8),(276,70,8)): a(star(x,y,r,'#FFE9A8',.9))
    if state=='test':                                                        # goggles, pushed up on the head
        y=h0-hy*.62; g=hx*.36; r=hx*.27
        a(f'<path d="M{f1(160-hx*.93)} {f1(y+9)}Q160 {f1(y-16)} {f1(160+hx*.93)} {f1(y+9)}" fill="none" stroke="{ln}" stroke-width="13"/><path d="M{f1(160-hx*.93)} {f1(y+9)}Q160 {f1(y-16)} {f1(160+hx*.93)} {f1(y+9)}" fill="none" stroke="#7A4A26" stroke-width="8"/>')
        for s in (-1,1): x=160+s*g; a(f'<circle cx="{f1(x)}" cy="{f1(y-4)}" r="{r:.1f}" fill="url(#{uid}m)" stroke="{ln}" stroke-width="{lw:.1f}"/><circle cx="{f1(x)}" cy="{f1(y-4)}" r="{r*.68:.1f}" fill="#6FD3E8" stroke="{ln}" stroke-width="2"/><path d="M{f1(x-r*.36)} {f1(y-4-r*.02)}Q{f1(x-r*.3)} {f1(y-4-r*.4)} {f1(x+r*.1)} {f1(y-4-r*.42)}" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round"/>')
    return ''.join(o)
def svg(kind,state,size=320,uid=None,extra='',v=''): return f'<svg {extra}xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 -4 324 324">{turtle(kind,state,uid or kind[0]+state[:2],v=v)}</svg>'
VARIANTS=[('new','C1','Polished'),('ring','C2','Danger zone'),('knight','C3','Knight'),('winter','C4','Winter'),('forest','C5','Old forest'),('mage','C6','Mage')]
