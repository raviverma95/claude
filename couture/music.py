"""Original 150 BPM runway techno, synthesised from scratch and hit-pointed to the edit. No samples, no licence."""
import sys,os,numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
import motion as M
BEATS=int(os.environ.get('BEATS',25)); SR=48000; N=int(SR*.4*BEATS); B=.4; S16=B/4; r=np.random.default_rng(7)
bus={k:np.zeros((N+SR*4,2)) for k in('kick','low','mid','top','fx')}
def t_(d): return np.arange(int(d*SR))/SR
def flt(x,f,k='low',o=2): return sosfilt(butter(o,f,k,fs=SR,output='sos'),x,axis=0)
def put(b,x,t,g=1,pan=0):
    i=int(round(t*SR)); x=np.asarray(x)
    if x.ndim==1: x=np.stack([x*np.cos((pan+1)*np.pi/4),x*np.sin((pan+1)*np.pi/4)],1)*1.414
    if i<0: x=x[-i:]; i=0
    e=min(len(bus[b]),i+len(x)); bus[b][i:e]+=x[:e-i]*g
def noise(d): return r.normal(size=int(d*SR))
def kick():
    t=t_(.34); f=46+190*np.exp(-t*52)+40*np.exp(-t*11); x=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*8.5); x+=.4*flt(noise(.34),3500,'high')*np.exp(-t*420); return np.tanh(x*2.6)*np.minimum(1,(.34-t)*60)
def hat(d): t=t_(.22); x=sum(np.sign(np.sin(2*np.pi*f*t)) for f in(3170,4390,5630,6710,8230,9340))*.12+noise(.22)*.5; return flt(x,7800,'high',4)*np.exp(-t/d)
def clap():
    t=t_(.30); n=flt(flt(noise(.3),900,'high'),7000); e=sum(np.exp(-np.maximum(t-d,0)*170)*(t>=d) for d in(0,.011,.022))+.9*np.exp(-np.maximum(t-.03,0)*20)*(t>=.03); return n*e*.55
def stab(f,d,cut):
    t=t_(d+.12); x=sum(2*((f*k*t+p)%1)-1 for k,p in((1,0),(1.006,.3),(.994,.7),(2.003,.1),(1.5,.4))); lo,hi=flt(x,cut*.5),flt(x,cut*2); e=np.exp(-t/(d*.45)); return np.tanh((lo*(1-e)+hi*e)*.55)*np.exp(-t/(d*.8))*np.minimum(1,t*800)
def impact(g=1):
    t=t_(1.1); x=np.sin(2*np.pi*np.cumsum(38+70*np.exp(-t*9))/SR)*np.exp(-t*4.2)+.35*flt(noise(1.1),2400)*np.exp(-t*9); return np.tanh(x*1.7)*g
def riser(d,a=400,b=9000):
    n=noise(d); L=len(n); o=np.zeros(L); H=1024; w=np.hanning(2*H)
    for i in range(0,L-2*H,H): c=a*(b/a)**(i/L); o[i:i+2*H]+=flt(n[i:i+2*H],[c*.7,min(c*1.5,22000)],'band')*w
    return o*np.linspace(0,1,L)**2.2
def swish(d=.22): t=t_(d); return flt(noise(d),[900,9000],'band')*np.sin(np.pi*t/d)**2
def shutter():
    o=np.zeros(int(.16*SR))
    for d,g in((0,1),(.045,.7),(.06,.45)): i=int(d*SR); x=flt(noise(.03),[1800,11000],'band')*np.exp(-t_(.03)*230); o[i:i+len(x)]+=x*g
    return o*2
def bell(f,d=1.2): t=t_(d); return sum(a*np.sin(2*np.pi*f*k*t)*np.exp(-t*q) for k,a,q in((1,1,4),(2.01,.5,6),(2.76,.45,8),(5.4,.25,13),(8.9,.12,20)))*.4
def cut(n): return next(a for x,a,l in M.SHOTS if x==n)/M.FPS
G,ST,CO,HE=cut('glow'),cut('star'),cut('couture'),cut('hero'); land=ST+.38; END=(BEATS-1)*B
K=kick(); root=[43.65,43.65,51.91,38.89]
for b in range(BEATS):
    t=b*B; drop=ST-.001<t<land-.02
    if not drop: put('kick',K,t,1 if b else 1.1)
    if b==BEATS-1: break
    if not drop:
        f=root[(b//4)%4]
        for q in(1,2,3): d=t_(.10); put('low',np.tanh(2.2*np.sin(2*np.pi*f*d)+.6*np.sin(4*np.pi*f*d))*np.minimum(1,d*300)*np.minimum(1,(.10-d)*90),t+q*S16,.52 if q!=2 else .66)
        put('top',hat(.075),t+2*S16,.36,.1)
    for q in range(4):
        if q!=2: put('top',hat(.022),t+q*S16,.15+.05*r.random(),(-1)**q*.4)
    if b%2==1 and not drop: put('mid',clap(),t,.62)
pat=[1,0,0,1,0,0,1,0,0,1,0,0,1,0,1,0]; nt=[0,0,0,0,0,0,3,0,0,0,0,0,-2,0,5,0]
for i in range((BEATS-1)*4):
    t=i*S16
    if pat[i%16] and not(ST<=t<land): put('mid',stab(174.6*2**(nt[i%16]/12),.17,700+2600*(.5-.5*np.cos(i/96*np.pi*4))+(1500 if t>=CO else 0)),t,.23,.3*np.sin(i))
for b in(0,2,4.3,6,7.5,9.5): put('fx',impact(),b*B-.0,.42 if b else .9)
for n in('adjust','runway','macro','spin','glow','dance','star','lean','couture','hero'): put('fx',swish(),cut(n)-.13,.20)
for b in(.9,1.75): put('fx',swish(.16),cut('runway')+b*B-.05,.18)
put('fx',riser(.72),G-.72-.02,.55); w=t_(.8); put('fx',swish(.8)*np.sin(np.pi*w/.8)**3,cut('spin'),.5)
for i in range(18): put('top',bell(1400*2**([0,3,7,10,12,15,19][i%7]/12)*(1+i//7*.5),.5),G+.05+i*.032,.05+.002*i,np.sin(i*2.1)*.8)
for i in range(3): put('fx',shutter(),cut('paparazzi')+i*.2,.62,(-.5,.5,0)[i]); put('fx',shutter(),cut('paparazzi')+i*.2+.1,.25,(.6,-.6,.3)[i])
put('fx',riser(.4,1500,14000),ST,.38)
for f,g in((1046.5,.32),(1568,.22),(2093,.2)): put('fx',bell(f,1.6),land,g)
put('fx',impact(),land,.7); put('fx',impact(),CO,.95); put('fx',impact(),HE,.95); put('fx',impact(),END,.8)
put('mid',stab(174.6,.5,3200),HE,.32); put('fx',bell(1046.5,1.4),HE+.4,.16)
if BEATS>25: put('fx',riser(.4,900,9000),25*B-.42,.3); put('fx',impact(),25*B,.9); put('fx',bell(1396.9,1.5),25*B,.2); put('fx',bell(1046.5,1.6),END,.24)
# sidechain, room, master
sc=np.ones(N+SR*4)
for b in range(BEATS):
    if not(ST-.001<b*B<land-.02): i=int(b*B*SR); q=t_(.30); sc[i:i+len(q)]=np.minimum(sc[i:i+len(q)],.12+.88*np.clip(q/.24,0,1)**1.4)
ir=r.normal(size=(int(SR*.9),2))*np.exp(-t_(.9)*7)[:,None]; ir=flt(flt(ir,300,'high'),6500); ir/=np.sqrt((ir**2).sum(0))
wet=fftconvolve(bus['mid']*.8+bus['fx']*.35+bus['top']*.2,ir,axes=0)[:N+SR*4]
rum=flt(flt(fftconvolve(bus['kick'],ir[:int(.4*SR)],axes=0)[:N+SR*4],120),35,'high')
mixd=bus['kick']*.92+(bus['low']+flt(rum,110)*.25)*sc[:,None]+(bus['mid']+wet*.30)*(.35+.65*sc[:,None])+bus['top']*(.5+.5*sc[:,None])+bus['fx']*.8
x=mixd[:N]; x=flt(x,28,'high'); x=np.tanh(x/np.percentile(abs(x),99.7)*1.15)*.89; f=int(.10*SR); x[-f:]*=np.linspace(1,0,f)[:,None]**1.5; x[:48]*=np.linspace(0,1,48)[:,None]
wavfile.write(sys.argv[1],SR,(x*32767).astype(np.int16))
