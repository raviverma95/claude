"""BuyTech "Wowffer" reel: 1080x1920, 30 s. Slow, voice-led; tree + iPhone Duo + iPhone 18 Pro.
python wowffer.py STILLS_ROOT AUDIO.wav OUT.mp4 [frame ...]"""
import sys,os,subprocess,tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np,cv2
from PIL import Image
import grade,reel
from reel import Layer,W,H,GREEN,INK,HERE
FPS=25; TOTAL=750; HIT=23.4
# ---- edit these when the offer changes ----
PRICE_DUO='From Dhs. 8,499'; PRICE_PRO='From Dhs. 4,899'
NOTE='Prices for the 256GB models and colours shown. Subject to availability.'
A={}
def ss(a,b,x): x=np.clip((x-a)/(b-a),0,1); return x*x*(3-2*x)
def out(a,b,x): x=np.clip((x-a)/(b-a),0,1); return 1-(1-x)**4
def dev(p):
    x=grade.load(p); return reel.develop(np.maximum(cv2.resize(x,(W,H),interpolation=cv2.INTER_CUBIC),0)).astype(np.float32)
def prod(n):
    i=np.asarray(Image.open(f'{HERE}/products/{n}.png'),np.float32)/255; a=i[...,3:]; return np.dstack([i[...,2::-1]*a,a])
def init(root):
    cv2.setNumThreads(1)
    A.update(lit=dev(f'{root}/f_lit/0200.exr'),dark=dev(f'{root}/f_dark/0200.exr'),lens=dev(f'{root}/f_lens/0235.exr'),podA=dev(f'{root}/f_podA/0235.exr'),podB=dev(f'{root}/f_podB/0235.exr'),hero=dev(f'{root}/rs/0235.exr'))
    A['soft']=cv2.GaussianBlur(A['podB'],(0,0),42)*.62
    for n in('duo-back','duo-open','pro-pair','pro-camera'): A[n]=prod(n)
    g=np.random.default_rng(4); A['dust']=np.stack([g.random(70)*W,g.random(70)*H,g.random(70),g.random(70)*6.28],1); A['conf']=np.stack([g.normal(size=110),g.random(110),g.random(110),g.random(110)*6.28],1)
def cam(x,z,cx=.5,cy=.5): return x if abs(z-1)<1e-4 else cv2.warpAffine(x,np.float32([[z,0,(W-W*z)*cx],[0,z,(H-H*z)*cy]]),(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
def place(p,cx,base,sx,sy=None,rot=0,anchor=1.):
    """product layer (premultiplied) standing with its base centre at cx, base"""
    sy=sx if sy is None else sy; h,w=p.shape[:2]; c,s=np.cos(np.deg2rad(rot)),np.sin(np.deg2rad(rot)); M=np.float32([[sx*c,-sy*s,0],[sx*s,sy*c,0]]); M[:,2]=np.array([cx,base])-M[:,:2]@np.array([w/2,h*anchor]); return cv2.warpAffine(p,M,(W,H),flags=cv2.INTER_AREA if sx<1 else cv2.INTER_CUBIC)
def over(y,l,al=1.): return y*(1-l[...,3:]*al)+l[...,:3]*al
def stand(y,name,cx,base,s,al=1.,sweep=None,sx=None):
    """product on the podium: contact shadow, faded mirror image, travelling highlight"""
    p=A[name]; w=p.shape[1]*(sx or s); l=place(p,cx,base,sx or s,s); r=place(p[::-1],cx,base+p.shape[0]*s-3,sx or s,s); yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    y=y*(1-.62*al*np.exp(-(((xx-cx)/(w*.46))**4+((yy-base-2)/20)**2))[...,None]); fade=(.20*np.clip(1-(yy-base)/115,0,1)*(yy>=base-3))[...,None]; y=over(y,r*fade,al)
    if sweep is not None:
        b=np.exp(-(((xx+.45*yy)-(sweep*(w+900)+cx-w/2+.45*(base-p.shape[0]*s)-250))/70)**2)[...,None]; l=l.copy(); l[...,:3]+=b*.30*l[...,3:]
    return over(y,np.clip(l,0,1),al)
_T={}
def title(key,draw):
    if key not in _T:
        l=Layer(); draw(l); a=np.asarray(l.im.resize((W,H),Image.LANCZOS),np.float32)/255; al=a[...,3:]; sh=cv2.GaussianBlur(a[...,3],(0,0),16)[...,None]; _T[key]=(np.dstack([a[...,2::-1]*al,al]),sh)
    return _T[key]
def put(y,key,draw,a,dy=0,shadow=.42):
    if a<=.003: return y
    l,sh=title(key,draw)
    if abs(dy)>.3: M=np.float32([[1,0,0],[0,1,dy]]); l=cv2.warpAffine(l,M,(W,H)); sh=cv2.warpAffine(sh,M,(W,H))[...,None]
    return over(y*(1-shadow*a*sh),l,a)
def txt(*rows): return lambda l:[l.text(t,W/2,yy,sz,c,wt,tr=tr) for t,yy,sz,c,wt,tr in rows]
WH=(255,255,255)
def pill(t,cx,cy,sz,hw):
    def d(l): l.d.rounded_rectangle([(cx-hw)*2,(cy-sz*.92)*2,(cx+hw)*2,(cy+sz*.92)*2],int(sz*.62),fill=(*GREEN,255)); l.text(t,cx,cy+sz*.36,sz,WH,800,tr=-.01)
    return d
def scrim(y,k=.55,h=640): return y*(1-k*np.clip(1-np.arange(H)/h,0,1)**1.3)[:,None,None]
def dust(y,t,k=1.):
    m=np.zeros((H,W),np.float32)
    for x,yy,s,p in A['dust']: cv2.circle(m,(int((x+26*np.sin(t*.5+p))%W),int((yy+t*(16+34*s))%H)),int(2+5*s),float((.25+.75*s)*(.6+.4*np.sin(t*1.7+p))),-1,cv2.LINE_AA)
    m=cv2.GaussianBlur(m,(0,0),2.4)[...,None]*.42*k; return y+m*np.array([.80,.92,1.],np.float32)*(1-y)
def shot_star(t):
    u=ss(1.2,3.5,t); yy=np.linspace(0,1,H); m=np.clip((yy-(.93-.90*u))/.10,0,1)[:,None,None]*(u>0); y=A['dark']*(1-m)+A['lit']*m; y=cam(y,1.16-.12*ss(-1,5,t),.5,.42)
    return put(y,'a',txt(('ONE STAR',250,104,WH,900,-.03),('steals the show.',334,66,WH,600,-.02)),ss(1.7,2.4,t),18*(1-out(1.7,2.6,t)))
LENS=[(322,1018,-9.),(772,946,-9.)]
def shot_lens(t):
    y=A['lens'].copy(); al=ss(5.1,6.2,t)
    if al>0:
        for (cx,cy,rot),n,s in zip(LENS,('duo-open','pro-pair'),(.215,.175)):
            l=place(A[n],cx+10*(t-6),cy,s*(1+.02*(t-5)),None,rot,.5); msk=cv2.ellipse(np.zeros((H,W),np.float32),((cx,cy),(330,200),rot),1.,-1,cv2.LINE_AA); l=cv2.GaussianBlur(l,(0,0),.8)*cv2.GaussianBlur(msk,(0,0),5)[...,None]; y=1-(1-y)*(1-l[...,:3]*.86*al)
    y=cam(y,1.0+.30*ss(4.0,8.4,t),.5,.51); return put(y,'b',txt(('This year,',300,66,WH,600,-.02),('IT HAS COMPANY.',395,104,WH,900,-.03)),ss(4.7,5.3,t),18*(1-out(4.7,5.6,t)))
def head(y,k,name,sub,t0,t): y=scrim(y); return put(y,k,txt((name,312,132,WH,900,-.035),(sub,392,46,WH,600,-.005)),ss(t0,t0+.6,t),22*(1-out(t0,t0+.9,t)))
OPEN=9.95
def shot_duo(t):
    y=cam(A['podA'],1.0+.05*(t-7.7)/6.2,.5,.78); r=out(7.8,8.9,t)
    if t<OPEN: y=stand(y,'duo-back',540,1478+70*(1-r),.80,ss(7.8,8.4,t),(t-8.6)/1.3)
    else:
        k=out(OPEN,OPEN+.8,t); y=stand(y,'duo-open',540,1478,.92+.012*(t-OPEN),1.,(t-OPEN-.5)/1.5,sx=(.92+.012*(t-OPEN))*(.55+.45*k)); y=y+(1-y)*.55*np.exp(-(t-OPEN)*7)
    y=head(y,'duo','iPhone Duo','Apple’s first foldable iPhone',8.3,t); return put(y,'pd',pill(PRICE_DUO,540,1572,50,262),ss(11.6,12.1,t),20*(1-out(11.6,12.4,t)))
CLOSE=17.95
def shot_pro(t):
    if t<CLOSE:
        y=cam(A['podB'],1.0+.05*(t-13.9)/4,.4,.78); r=out(14.0,15.1,t); y=stand(y,'pro-pair',600,1482+70*(1-r),.80+.008*(t-14),ss(14.0,14.6,t),(t-14.9)/1.6); y=head(y,'pro','iPhone 18 Pro','in Burgundy',14.5,t); return put(y,'pp',pill(PRICE_PRO,600,1576,50,262),ss(16.2,16.7,t),20*(1-out(16.2,17,t)))
    u=(t-CLOSE)/3; y=A['soft']; l=place(A['pro-camera'],560-22*u,H+30,1.55+.09*u); yy,xx=np.mgrid[0:H,0:W].astype(np.float32); b=np.exp(-(((xx+.5*yy)-(u*1900+350))/95)**2)[...,None]; l[...,:3]+=.22*b*l[...,3:]; y=over(y*(1-.45*cv2.GaussianBlur(l[...,3],(0,0),30)[...,None]),np.clip(l,0,1))
    y=y+(1-y)*.45*np.exp(-(t-CLOSE)*7); return put(y,'cl',txt(('READY FOR ITS',254,72,WH,600,-.01),('CLOSE-UP.',385,142,WH,900,-.035)),ss(18.3,18.9,t),20*(1-out(18.3,19.2,t)))
def shot_both(t):
    y=cam(A['podA'],1.08-.04*(t-20.9)/2.5,.5,.78); e=out(20.9,21.9,t); y=stand(y,'duo-open',322-60*(1-e),1470,.56,ss(20.9,21.4,t),(t-21.6)/1.4); y=stand(y,'pro-pair',806+60*(1-e),1488,.56,ss(21.0,21.5,t),(t-21.9)/1.4)
    y=put(y,'p1',pill(PRICE_DUO,300,1580,40,212),ss(21.5,21.9,t)); y=put(y,'p2',pill(PRICE_PRO,790,1580,40,212),ss(21.7,22.1,t)); y=scrim(y); return put(y,'no',txt(('NOT JUST AN OFFER.',320,86,WH,900,-.03)),ss(21.3,21.8,t),18*(1-out(21.3,22.1,t)))
def shot_wow(t):
    u=t-HIT; y=cam(A['hero'],1.10-.07*out(0,1.0,u)+.02*u,.5,.6); sh=16*np.exp(-u*6)*np.sin(u*55); l,sd=title('wow',txt(("IT’S A",246,92,WH,900,-.02),('WOWFFER!',408,162,WH,900,-.045))); z=1+.75*np.exp(-u*11); M=np.float32([[z,0,W/2*(1-z)+sh],[0,z,380*(1-z)+sh*.6]]); l=cv2.warpAffine(l,M,(W,H)); sd=cv2.warpAffine(sd,M,(W,H))[...,None]; y=over(y*(1-.45*sd),l)
    C=np.zeros((H,W,4),np.float32); COL=[(1,1,1),(.32,.62,.08),(.45,.86,1.)]
    for k,(vx,a,b,p) in enumerate(A['conf']):
        x=W/2+vx*430*(1-np.exp(-u*2.6)); yy=470-(520*b+80)*(1-np.exp(-u*3.4))+330*u*u*(.5+a)+120*u; s=7+10*a; bx=cv2.boxPoints(((float(x),float(yy)),(s*2,s*(.25+abs(np.cos(p+u*7)))),np.degrees(p+u*4))); cv2.fillConvexPoly(C,bx.astype(np.int32),(*COL[k%3],1.),cv2.LINE_AA)
    y=over(y,C,.95*ss(0,.05,u)); return y+(1-y)*.8*np.exp(-u*9)
END=25.24
def endcard(t):
    i=(t-END)*FPS; key=lambda k:out(k/FPS,(k+14)/FPS,t-END); y=np.ones((H,W,3),np.float32); yy,xx=np.mgrid[0:H,0:W].astype(np.float32); e=out(0,.6,t-END); m=np.clip((470*e-np.hypot(xx-W/2,yy-770))/2,0,1)[...,None]; y=y*(1-m)+np.array([.955,.975,.945],np.float32)*m
    l=Layer(); l.d.arc([(W/2-500)*2,(770-500)*2,(W/2+500)*2,(770+500)*2],-60,-60+70*e,fill=(*GREEN,255),width=16); y=l.over(y)
    def logo(l): g=Image.open(HERE+'/logo-crop.png').convert('RGBA'); g=g.resize((1240,int(1240*g.height/g.width)),Image.LANCZOS); l.im.alpha_composite(g,(W-620,int(1010-g.height/2)))
    y=put(y,'lg',logo,key(1),24*(1-key(1)),0); y=put(y,'e1',lambda l:l.text([('The ',INK),('Wowffer',GREEN),(' is on.',INK)],W/2,720,86,wt=800),key(7),24*(1-key(7)),0)
    k=key(12); y=stand(y,'duo-open',372,1058+24*(1-k),.40,k,(t-26.6)/1.3); y=stand(y,'pro-pair',760,1066+24*(1-k),.30,k,(t-26.9)/1.3)
    def btn(l): l.d.rounded_rectangle([540,(1190-58)*2,1620,(1190+58)*2],36,fill=(*GREEN,255)); l.text('Shop iPhone',W/2-34,1206,46,WH,800,tr=-.01); l.line([(706,1190),(752,1190)],(255,)*4,5); l.line([(735,1174),(752,1190),(735,1206)],(255,)*4,5)
    y=put(y,'bt',btn,key(20),24*(1-key(20)),0); y=put(y,'ur',txt(('buytech.ae',1330,54,INK,800,-.01)),key(26),24*(1-key(26)),0); y=put(y,'fd',txt(('Free UAE delivery  ·  12-month warranty',1406,34,(70,76,74),600,0)),key(30),0,0); return put(y,'nt',txt((NOTE,1462,25,(105,110,108),600,0)),key(34),0,0)
SEQ=[(0,shot_star),(4.2,shot_lens),(7.7,shot_duo),(13.9,shot_pro),(20.9,shot_both),(HIT,shot_wow),(END,endcard)]; XF={4.2:.5,7.7:.36,13.9:.45,20.9:.4,END:.24}
def frame(f):
    t=f/FPS; k=max(i for i,(a,_) in enumerate(SEQ) if a<=t+1e-6); y=SEQ[k][1](t); a=SEQ[k][0]; x=XF.get(a,0)
    if x and t-a<x: s=ss(0,x,t-a+.02); y=SEQ[k-1][1](t)*(1-s)+y*s
    if t<END: y=dust(y,t)
    if t<.6: y=y*ss(-.05,.6,t)
    g=cv2.GaussianBlur(np.random.default_rng(f).normal(size=(H,W)).astype(np.float32),(0,0),.6)*(.003 if t>=END else .011); return (np.clip(y+g[...,None]*(1-.7*y),0,1)*255+.5).astype(np.uint8)
def job(a): cv2.imwrite(f'{a[1]}/{a[0]:04d}.png',frame(a[0]),[cv2.IMWRITE_PNG_COMPRESSION,1])
if __name__=='__main__':
    root,wav,o=sys.argv[1:4]
    if sys.argv[4:]:
        os.makedirs(o,exist_ok=True); init(root); [job((int(f),o)) for f in sys.argv[4:]]; sys.exit()
    with tempfile.TemporaryDirectory() as d:
        with ProcessPoolExecutor(4,initializer=init,initargs=(root,)) as ex: list(ex.map(job,[(f,d) for f in range(TOTAL)],chunksize=6))
        subprocess.check_call(['ffmpeg','-v','error','-y','-framerate','25','-i',f'{d}/%04d.png','-i',wav,'-c:v','libx264','-preset','medium','-crf','18','-maxrate','16M','-bufsize','24M','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-af','loudnorm=I=-14:TP=-1.5:LRA=11','-ar','48000','-c:a','aac','-b:a','256k','-t','30','-movflags','+faststart',o])
