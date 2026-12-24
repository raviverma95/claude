"""Voice placement + original slow score (75 BPM) for the 30 s Wowffer reel.
python wowffer_audio.py VO.mp3 VO.json OUT.wav"""
import sys,json,subprocess,numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io import wavfile
SR=48000; D=30; N=SR*D; r=np.random.default_rng(3); CUES=[.9,4.5,8.3,14.2,21.3,23.4,25.7]; HIT=23.4
def t_(d): return np.arange(int(d*SR))/SR
def flt(x,f,k='low',o=2): return sosfilt(butter(o,f,k,fs=SR,output='sos'),x,axis=0)
raw=subprocess.run(['ffmpeg','-v','error','-i',sys.argv[1],'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True,check=True).stdout; v=np.frombuffer(raw,np.float32); al=json.load(open(sys.argv[2])); vo=np.zeros(N)
for i,((a,b,_),c) in enumerate(zip(al,CUES)):
    lo=(al[i-1][1]+a)/2 if i else 0; hi=(b+al[i+1][0])/2 if i+1<len(al) else len(v)/SR; lo=max(lo,a-.12); hi=min(hi,b+.30); s=v[int(lo*SR):int(hi*SR)].copy(); f=int(.025*SR); s[:f]*=np.linspace(0,1,f); s[-f:]*=np.linspace(1,0,f); p=int((c-(a-lo))*SR); vo[p:p+len(s)]+=s[:N-p]
vo=flt(vo,70,'high'); vo+=.16*flt(vo,170); vo=vo/np.percentile(abs(vo[abs(vo)>.01]),98); vo=np.tanh(vo*.95)*.62
mus=np.zeros((N+SR*3,2))
def put(x,t,g,pan=0):
    i=int(t*SR); x=x if x.ndim==2 else np.stack([x*np.cos((pan+1)*np.pi/4),x*np.sin((pan+1)*np.pi/4)],1)*1.414; e=min(len(mus),i+len(x)); mus[i:e]+=x[:e-i]*g
hz=lambda m:440*2**((m-69)/12); B=.8
CH=[(45,[57,60,64,71]),(41,[57,60,65,67]),(48,[55,60,64,67]),(43,[55,59,62,69])]         # Am9  Fmaj  C  G
def pad(ns,d):
    t=t_(d+.9); o=np.zeros((len(t),2))
    for n in ns:
        for c in(0,1):
            for dt in(-.08,.05): p=hz(n+dt*(1 if c else -1))*t+r.random(); o[:,c]+=2*(p%1)-1
    o=flt(o,900); o=flt(o,1500); return o/len(ns)*(np.minimum(1,t/.7)*np.minimum(1,(d+.9-t)/.9))[:,None]
def bell(f,d=2.6): t=t_(d); return sum(a*np.sin(2*np.pi*f*k*t)*np.exp(-t*q) for k,a,q in((1,1,2.1),(2,.35,3.4),(3.01,.12,6),(5.1,.05,11)))*np.minimum(1,t*300)
def boom(): t=t_(2.2); return np.tanh(1.5*np.sin(2*np.pi*np.cumsum(34+58*np.exp(-t*8))/SR)*np.exp(-t*2.2)+.2*flt(r.normal(size=len(t)),900)*np.exp(-t*8))
def kick(): t=t_(.42); return np.sin(2*np.pi*np.cumsum(43+70*np.exp(-t*30))/SR)*np.exp(-t*8)
def snap(): t=t_(.3); return flt(flt(r.normal(size=len(t)),1300,'high'),6000)*np.exp(-t*26)
def swell(d): t=t_(d); return flt(flt(r.normal(size=len(t)),500,'high'),5200)*(t/d)**3
for k in range(10):
    b,ns=CH[k%4]; t0=k*3.2
    if t0>=D: break
    put(pad(ns,3.2),t0,.20 if k<2 else .27); t=t_(3.3); put(np.tanh(1.6*np.sin(2*np.pi*hz(b-12)*t))*np.minimum(1,t*8)*np.minimum(1,(3.3-t)*6),t0,.13 if k<2 else .22)
for i in range(int(D/(B/2))):
    t=i*B/2; b,ns=CH[int(t/3.2)%4]; seq=[0,2,1,3,2,1,3,2]
    if t<29 and (t>=4 or i%2==0): put(bell(hz(ns[seq[i%8]]+12)),t,.050+.02*r.random(),(-.5,.5)[i%2])
for i in range(int(D/B)):
    t=i*B
    if 7.9<t<22.6 or HIT-.01<t<28.6:
        if i%2==0 or t>HIT: put(kick(),t,.50)
        if i%2==1: put(snap(),t,.11)
        for q in(.5,.75): put(snap()[:int(.06*SR)],t+q*B,.05,.3)
for c in(0,7.6,13.6): put(boom(),c,.42)
put(swell(1.6),6.0,.12); put(swell(1.4),12.2,.11); put(swell(1.7),HIT-1.72,.24); put(boom(),HIT,.85)
for i,m in enumerate((69,72,76,81,84)): put(bell(hz(m+12)),HIT+i*.06,.13,(i-2)*.3)
put(boom(),25.3,.35); [put(bell(hz(m)),27.6,.10) for m in(69,76,81)]
ir=r.normal(size=(int(SR*2),2))*np.exp(-t_(2)*2.6)[:,None]; ir=flt(flt(ir,250,'high'),5000); ir/=np.sqrt((ir**2).sum(0)); mus=mus+.22*fftconvolve(mus,ir,axes=0)[:len(mus)]; mus=flt(mus[:N],28,'high')
env=np.sqrt(np.maximum(flt(vo**2,5,o=1),0)); a=np.clip(env/.07,0,1); k=np.exp(-1/(SR*.30)); 
h=a[::48].copy(); kk=np.exp(-48/(SR*.35))
for i in range(1,len(h)): h[i]=max(h[i],h[i-1]*kk)
duck=1-.62*np.interp(np.arange(N),np.arange(len(h))*48,h)
mus=mus/np.percentile(abs(mus),99.8)*.55; x=mus*duck[:,None]+vo[:,None]; f=int(1.3*SR); x[-f:]*=(np.linspace(1,0,f)**1.4)[:,None]; x=np.tanh(x*1.05)*.93
wavfile.write(sys.argv[3],SR,(x*32767).astype(np.int16)); wavfile.write(sys.argv[3][:-4]+'-vo.wav',SR,(vo*32767).astype(np.int16)); on=env>.03; print('voice/music dB while speaking',round(20*np.log10(np.sqrt((vo[on]**2).mean())/np.sqrt((((mus*duck[:,None])[on])**2).mean())),1))
