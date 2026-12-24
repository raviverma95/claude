"""Choreography, cameras and secondary physics. Pure numpy, no Blender.
25 fps at 150 BPM: one beat is exactly 10 frames, so every cut is on the grid."""
import numpy as np
FPS=25; H=2.3; BEAT=0.4
# (name, first frame, length in frames)
SHOTS=[('icon',0,20),('adjust',20,15),('runway',35,25),('macro',60,15),('spin',75,20),('glow',95,20),
       ('dance',115,25),('paparazzi',140,15),('star',155,15),('lean',170,15),('couture',185,20),('hero',205,45)]
TOTAL=250
S_GLASS=1.56/H; S_SH=1.24/H
def shot_of(f):
    for n,a,l in SHOTS:
        if a<=f<a+l: return n,a,l
    return SHOTS[-1]
def ss(a,b,x):
    x=np.clip((x-a)/(b-a),0,1); return x*x*x*(x*(6*x-15)+10)
def snap(x,sharp=0.16):
    """fast attack, long settle: the fashion-pose hit"""
    x=np.clip(x,0,None); return 1-np.exp(-x/sharp)*(1+x/sharp)
def lerp(a,b,k): return a+(b-a)*k
ARM_REST=dict(hand=(.20,-.10,-.80),pole=(.6,.0,-.1))
ARM_HIP =dict(hand=(.14,-.34,-.50),pole=(1.,.1,.1))
ARM_UP  =dict(hand=(.42,-.12,.80),pole=(1.,0,.1))
ARM_OUT =dict(hand=(.88,-.14,.22),pole=(.2,0,-1.))
ARM_GLS =dict(gls=1.,hand=(.145,-.33,.30),pole=(1.,-.25,-.45))
ARM_HIGH=dict(hand=(.70,-.10,.62),pole=(1.,0,-.6))
def arm(a,b,k): return dict(gls=lerp(a.get('gls',0.),b.get('gls',0.),k),hand=lerp(np.array(a['hand']),np.array(b['hand']),k),pole=lerp(np.array(a['pole']),np.array(b['pole']),k))
def base(): return dict(yaw=0.,twist=0.,lx=0.,ly=0.,hip=0.,chest=0.,dx=0.,dy=0.,dz=0.,L=ARM_REST,R=ARM_REST,
        gz=0.,gr=0.,gp=0.,light=0.,star=None,gifts=False,key=1.,flash=0.)
def mix(A,B,k):
    o=dict(B)
    for q in('yaw','twist','lx','ly','hip','chest','dx','dy','dz','gz','gr','gp'): o[q]=lerp(A[q],B[q],k)
    for q in'LR': o[q]=arm(A[q],B[q],k)
    return o
def P(**k): d=base(); d.update(k); return d
POSE_A=P(hip=.15,lx=-.05,chest=.035,yaw=.30,twist=-.25,L=ARM_HIP,R=ARM_REST)
POSE_B=P(hip=-.17,lx=.07,chest=-.035,yaw=-.35,twist=.3,L=ARM_OUT,R=ARM_HIP)
POSE_C=P(hip=.17,lx=-.09,chest=.05,yaw=.12,twist=.15,L=ARM_HIP,R=ARM_UP)
SIGN=P(hip=.19,lx=-.10,chest=.05,yaw=.22,twist=-.18,L=ARM_HIP,R=ARM_GLS)
HERO=P(hip=.09,lx=-.035,chest=.02,yaw=.10,twist=-.08,L=ARM_HIP,R=ARM_REST,light=1.,star=1.,gifts=True,key=.8)
def pose(name,u):
    """u = seconds since the cut (may be negative during physics pre-roll)"""
    b=u/BEAT
    if name=='icon':
        return mix(P(hip=.05),P(hip=.12,lx=-.03,yaw=.12,L=ARM_HIP),ss(.2,1.8,b))
    if name=='adjust':
        k=ss(-.5,.55,b); p=mix(P(hip=.08,yaw=.1,R=ARM_OUT),P(hip=.10,yaw=.16,R=ARM_GLS),k)
        push=np.sin(np.pi*np.clip((b-.55)/.75,0,1))
        p['gz']=.026*push; p['gr']=-.075*push; p['gp']=.10*push
        h=np.array(p['R']['hand'],float); h[2]+=.03*push; p['R']=dict(p['R'],hand=h); return p
    if name=='runway':
        p=mix(P(hip=-.06,yaw=-.2),POSE_A,snap(b+.35))
        p=mix(p,POSE_B,snap(b-.9)); p=mix(p,POSE_C,snap(b-1.75))
        p['dy']=-.16*b; p['dz']=.022*abs(np.sin(np.pi*b)); return p
    if name=='macro': 
        return P(hip=.012*np.sin(np.pi*b*1.3),yaw=.02*np.sin(np.pi*b))
    if name=='spin':
        x=np.clip(b/2,0,1); k=ss(.12,.92,x)*.94+.06*x
        op=np.sin(np.pi*np.clip(x,0,1))**.8
        return P(yaw=-1.0+2*np.pi*k,twist=-.55*np.sin(2*np.pi*x),hip=.05*np.sin(2*np.pi*x),L=arm(ARM_REST,ARM_OUT,op),R=arm(ARM_REST,ARM_HIGH,op))
    if name=='glow':
        p=mix(P(hip=-.04),P(hip=.10,lx=-.03,yaw=.12,L=ARM_HIP),ss(.2,1.9,b))
        p['light']=float(np.clip((b-.12)/1.35,0,1)); p['key']=.26; return p
    if name=='dance':
        w=np.pi*b                       # hips land left/right on alternate beats
        s=np.sin(w+.5); s=np.sign(s)*abs(s)**.6; c=np.sin(w-.3)
        a=.5+.5*np.sin(w+.25); a2=.5-.5*np.sin(w+.25)
        return P(hip=.17*s,lx=-.07*c,chest=.05*np.sin(w*2),yaw=.38*np.sin(w-.1),twist=-.45*np.sin(w-.7),
          dx=.05*s,dz=.045*abs(np.sin(w+.2)),L=arm(ARM_HIP,ARM_UP,a),R=arm(ARM_HIP,ARM_HIGH,a2),light=1.,key=.75)
    if name=='paparazzi':
        i=int(np.clip(b//.5,0,2)); v=(b-.5*i)
        A=[POSE_C,P(hip=-.18,lx=.08,chest=-.04,yaw=.42,twist=.2,L=ARM_HIP,R=ARM_GLS),P(hip=.12,lx=-.14,ly=.08,yaw=.3,twist=-.25,L=ARM_HIGH,R=ARM_HIP)][i]
        p=mix(base(),A,.90+.10*snap(v+.06,.07)); p.update(light=1.,key=.8,flash=float(np.exp(-max(v,0)/.13)) if u>=0 else 0); return p
    if name=='star':
        k=np.clip(b/1.0,0,1); land=1-(1-k)**2.6
        hit=np.exp(-max(b-.95,0)*3.2)*np.sin(max(b-.95,0)*9) 
        return P(hip=.06,yaw=.06,L=ARM_HIP,light=1.,key=.75,star=float(land),dz=-.012*hit,lx=.014*hit)
    if name=='lean':
        k=ss(.0,.85,b); G=dict(ARM_GLS,pole=(1.,-.15,.25)); p=mix(P(hip=.06,L=ARM_HIP,R=ARM_OUT),P(hip=.10,ly=.235,lx=-.03,yaw=.10,L=ARM_HIP,R=G),k)
        push=np.sin(np.pi*np.clip((b-.7)/.7,0,1)); p['gz']=-.035*push; p['gp']=-.20*push; p['gr']=.05*push
        h=np.array(p['R']['hand'],float); h[2]-=.03*push; p['R']=dict(p['R'],hand=h)
        p.update(light=1.,key=.8,star=1.); return p
    if name=='couture':
        p=mix(P(hip=-.05,yaw=-.15,R=ARM_OUT),SIGN,snap(b+.12,.2)); p.update(light=1.,key=.85,star=1.); return p
    k=snap(b+.6,.22); p=mix(P(hip=-.02,yaw=-.1),HERO,k); p['light']=1.; p['hip']+=.004*np.sin(u*2.2); return p

def spine(p,s):
    """centre-line position and frame at normalised height s (array)"""
    s=np.asarray(s,float); pi=np.pi
    def X(l,h,c): return H*l*s**2+h*np.sin(pi*s)+c*np.sin(2*pi*s), 2*l*s+(h*pi*np.cos(pi*s)+2*pi*c*np.cos(2*pi*s))/H
    # keep the root planted: hips ease in from the stand
    e=ss(0,.22,s); x,dx=X(p['lx'],p['hip'],p['chest']); y,dy=X(-p['ly'],0,0); x=x*(.35+.65*e); dx=dx*e
    z=H*s*(1-.5*(p['lx']**2+p['ly']**2)*s**2)
    C=np.stack([x+p['dx'],y+p['dy'],z+p['dz']],-1)
    n=np.stack([dx,dy,np.ones_like(dx)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
    # minimal rotation z -> n
    a,b,c=n[...,0],n[...,1],n[...,2]; k=1/(1+c)
    R=np.stack([np.stack([1-a*a*k,-a*b*k,a],-1),np.stack([-a*b*k,1-b*b*k,b],-1),np.stack([-a,-b,c],-1)],-2)
    y=p['yaw']+p['twist']*s; cy,sy=np.cos(y),np.sin(y); o=np.zeros_like(cy); i=np.ones_like(cy)
    Z=np.stack([np.stack([cy,-sy,o],-1),np.stack([sy,cy,o],-1),np.stack([o,o,i],-1)],-2)
    return C,R@Z

def arm_curve(p,side,t):
    """points/tangents of a posable branch. side=+1 is the +x branch. 't' in 0..1"""
    a=p['L'] if side>0 else p['R']; S=np.array([.23*side,-.05,0.])
    m=np.array([side,1,1.]); T=S+np.array(a['hand'])*m; pole=np.array(a['pole'])*m
    C,R=spine(p,np.array([S_SH]))
    if a.get('gls',0)>0:   # grip the real temple corner, wherever the bend has carried it
        Cg,Rg=spine(p,np.array([S_GLASS])); gx=.345*side; W=Cg[0]+Rg[0]@np.array([gx,-.345,p['gz']-.035-p['gr']*gx]); T=T+(R[0].T@(W-C[0])-T)*a['gls']
    U,Lw=.50,.50; d=T-S; D=np.linalg.norm(d); D2=min(D,(U+Lw)*.985); d=d/max(D,1e-6); T=S+d*D2
    pole=pole-d*np.dot(pole,d); pole/=np.linalg.norm(pole)+1e-9
    ca=(U*U+D2*D2-Lw*Lw)/(2*U*D2); E=S+d*U*ca+pole*U*np.sqrt(max(0,1-ca*ca))
    # smooth, branch-like bow through the elbow
    t=np.asarray(t)[:,None]; Q=2*E-.5*(S+T); Q=E+(Q-E)*.78
    pt=(1-t)**2*S+2*t*(1-t)*Q+t*t*T; tg=2*(1-t)*(Q-S)+2*t*(T-Q); tg/=np.linalg.norm(tg,axis=1,keepdims=True)
    return C[0]+pt@R[0].T, tg@R[0].T

class Physics:
    """Per-shot damped-spring limbs and pendulum ornaments, integrated at 200 Hz
    from the real acceleration of their attachment points."""
    DT=1/200; PRE=.6
    def __init__(s,limb_s,limb_tip,orn_limb,orn_len,seed=3):
        s.ls=limb_s; s.lt=limb_tip; s.ol=orn_limb; s.oL=orn_len; s.cache={}
        r=np.random.default_rng(seed); n=len(limb_s); L=np.linalg.norm(limb_tip[:,:2],axis=1)
        s.w=2*np.pi*(1.7+1.1*r.random(n))*np.clip(.55/np.clip(L,.12,1),.8,2.0)**.5; s.L=L
        s.az=np.arctan2(limb_tip[:,1],limb_tip[:,0])
    def run(s,name,dur):
        if name in s.cache: return s.cache[name]
        n=int((dur+s.PRE+.1)/s.DT); q=np.zeros((2,len(s.ls))); v=q.copy()
        out=np.zeros((n,2,len(s.ls))); tips=np.zeros((n,len(s.ls),3)); Rs=np.zeros((n,len(s.ls),3,3))
        for i in range(n):
            C,R=spine(pose(name,i*s.DT-s.PRE),s.ls); Rs[i]=R; tips[i]=C+np.einsum('nij,nj->ni',R,s.lt)
        a=np.zeros_like(tips); a[1:-1]=(tips[2:]-2*tips[1:-1]+tips[:-2])/s.DT**2
        a=np.clip(a,-90,90)
        up=np.array([0,0,1.]); tan=np.stack([-np.sin(s.az),np.cos(s.az),0*s.az],-1); rad=np.stack([np.cos(s.az),np.sin(s.az),0*s.az],-1)
        # a paparazzi cut is a jump, not a movement
        cut=np.zeros(n,bool)
        if name=='paparazzi':
            for c in(0,.2,.4): j=int((c+s.PRE)/s.DT); cut[j-2:j+3]=True
        for i in range(n):
            al=np.einsum('nji,nj->ni',Rs[i],a[i]); 
            if cut[i]: al=al*0
            f=np.stack([-(al@up)-.35*(al*rad).sum(1)*-1*-1,-(al*tan).sum(1)])/np.clip(s.L,.2,1)*.30
            v+=(-s.w**2*q-2*.17*s.w*v+f)*s.DT; q+=v*s.DT; out[i]=.34*np.tanh(q/.34)
        # ornaments: small-angle pendulums in world xy
        an=tips[:,s.ol]; aa=a[:,s.ol].copy(); aa[cut]=0
        p=np.zeros((len(s.ol),2)); pv=p.copy(); po=np.zeros((n,len(s.ol),2)); L=s.oL[:,None]
        for i in range(n):
            pv+=(-(9.81/L)*p-2*.075*np.sqrt(9.81/L)*pv-aa[i,:,:2]/L*.55)*s.DT; p+=pv*s.DT
            m=np.linalg.norm(p,axis=1,keepdims=True)+1e-9; po[i]=p/m*1.05*np.tanh(m/1.05)
        s.cache[name]=(out,po); return s.cache[name]
    def at(s,name,dur,u):
        o,p=s.run(name,dur); x=np.clip((u+s.PRE)/s.DT,0,len(o)-1.001); i=int(x); f=x-i
        return o[i]*(1-f)+o[i+1]*f, p[i]*(1-f)+p[i+1]*f

def sph(az,el,d,t):
    return np.array([t[0]+d*np.sin(az)*np.cos(el),t[1]-d*np.cos(az)*np.cos(el),t[2]+d*np.sin(el)])
MACRO=[np.array([-.27,-.48,.99]),np.array([.30,-.50,.73])]
def camera(name,u,dur):
    """position, target, lens mm, roll, f-stop, focus distance override"""
    b=u/BEAT; x=np.clip(u/dur,0,1); J=lambda s,a:a*np.array([np.sin(u*9+s),0,np.sin(u*7.3+2*s)])
    if name=='icon':
        k=1-(1-x)**3.2; k=.93*k+.07*x
        c=np.array([lerp(.95,.10,k),lerp(-1.75,-2.55,k),lerp(.10,1.50,k)]); return c,np.array([lerp(.05,.03,k),0,lerp(1.05,1.72,k)]),lerp(24,31,k),lerp(.12,0,k),4.,None
    if name=='adjust':
        return np.array([-.62+.16*x,-1.55-.0*x,1.50+.05*x])+J(1,.006),np.array([-.03,-.25,1.57]),lerp(50,56,x),-.05+.03*x,2.4,None
    if name=='runway':
        i=0 if b<.9 else(1 if b<1.75 else 2); v=[b,b-.9,b-1.75][i]; push=.35*(1-np.exp(-v*3))
        c=[np.array([.55,-4.6+push,.62]),np.array([-1.5,-4.1+push,1.0]),np.array([.2,-4.35+push,.38])][i]
        return c+J(2,.012),np.array([0.02,-.1-.1*b,1.17]),[36,36,33][i],[.03,-.06,0][i],4.,None
    if name=='macro':
        if b<.75: k=b/.75; return np.array([-.52+.14*k,-1.20,1.06+.05*k]),np.array([-.285+.035*k,-.48,.99]),122,.06,25.,'orn'
        k=(b-.75)/.75; return np.array([.60-.12*k,-1.05+.05*k,.70]),np.array([.33-.035*k,-.5,.745]),96,-.08,25.,'orn'
    if name=='spin':
        k=ss(.10,.92,x); az=.45-1.55*k; t=np.array([0,0,1.18]); d=4.5-.9*np.sin(np.pi*x)
        return sph(az,lerp(-.12,.10,k),d,t),t,33,lerp(-.10,.05,k),5.6,None
    if name=='glow':
        k=ss(0,1,x); return np.array([-.35+.3*k,-4.45+.35*k,lerp(.45,1.45,k)]),np.array([0,0,lerp(1.10,1.24,k)]),32,0,3.2,None
    if name=='dance':
        k=x; hit=.10*np.exp(-(b%1)*4); return sph(-.38+.76*k,-.10,4.35-hit,np.array([0,0,1.2]))+J(3,.015),np.array([0,0,1.2]),32,.05*np.sin(np.pi*b),4.,None
    if name=='paparazzi':
        i=int(np.clip(b//.5,0,2)); v=b-.5*i
        return [np.array([-1.9,-3.0,.55]),np.array([1.55,-1.9,1.75]),np.array([.25,-3.3,2.65])][i]*(1-.05*v),[np.array([0,0,1.25]),np.array([.0,-.1,1.52]),np.array([.0,0,1.25])][i],[38,44,34][i],[-.10,.09,-.05][i],4.,None
    if name=='star':
        k=ss(0,.75,x); return np.array([.55-.15*k,-2.15,1.75+.12*k]),np.array([.0,0,lerp(2.42,2.16,k)]),40,.04*(1-k),2.8,None
    if name=='lean':
        k=ss(0,.8,x); return np.array([.42-.2*k,-2.85+.25*k,1.42]),np.array([0,lerp(0,-.35,k),lerp(1.62,1.60,k)]),lerp(31,36,k),-.04,2.8,None
    if name=='couture':
        k=ss(-.15,1.1,x); return sph(-.62+.86*k,-.075,4.6-.25*k,np.array([0,0,1.30])),np.array([0,0,1.30]),29,0,4.,None
    return np.array([-.95,-5.1,1.02]),np.array([-.95,0,1.20]),33,0,5.6,None
