"""Linear EXR -> graded, typeset 8-bit frames."""
import os
import OpenEXR,cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
import motion as M
HERE=os.path.dirname(os.path.abspath(__file__))
def F(sz,w=900): return ImageFont.truetype(f'{HERE}/fonts/InterTight-{w}.ttf',sz)
def tone(x):  # soft-shoulder curve, per channel so the red stays saturated
    x=np.maximum(x,0)*1.12; a=.72; y=np.where(x<a,x,a+(1-a)*(1-np.exp(-(x-a)/(1-a)))); y=np.clip(y,0,1)
    y=np.where(y<=.0031308,12.92*y,1.055*y**(1/2.4)-.055); return y+ .055*np.sin(2*np.pi*(y-.5))*-1*-.9*(y*(1-y)*4)
def bloom(x):
    h,w=x.shape[:2]; b=np.clip(x-1.75,0,14); o=x.copy()
    for s,g in((w*.0016,.22),(w*.008,.16),(w*.03,.11)): o+=g*cv2.GaussianBlur(b,(0,0),s)
    return o
def text(W,H,items):
    """items: (string,size/1080,weight,x,y,anchor,tracking,alpha) coordinates in 1920x1080 space, 2x supersampled"""
    k=W/1920*2; im=Image.new('L',(W*2,H*2),0); d=ImageDraw.Draw(im)
    for s,sz,wt,x,y,an,tr,al in items:
        if al<=0: continue
        f=F(int(sz*k),wt); adv=[f.getlength(c)+tr*sz*k for c in s]; tot=sum(adv)-tr*sz*k; px=x*k-(tot/2 if an=='m' else 0)
        for c,a in zip(s,adv): d.text((px,y*k),c,font=f,fill=int(255*al),anchor='ls'); px+=a
    return np.asarray(im.resize((W,H),Image.LANCZOS),np.float32)/255
def back(x): x=min(max(x,0),1); return 1-(1-x)**4
def overlay(f,W,H):
    n,a,l=M.shot_of(f); i=f-a
    if n=='macro':
        e=back((i-4)/4); sz=640+(1-e)*170+i*2.2
        return text(W,H,[('FULL.',sz,900,960,540+sz*.363,'m',-.035,1 if i>4 else .0)])
    if n=='couture' and i>=4:
        e=back((i-3)/4); return text(W,H,[('COUTURE.',366,900,960,985+(1-e)*110,'m',-.035,1)])
    if n=='hero':
        L=['NOT JUST','A TREE.','THE STAR OF','CHRISTMAS.']; it=[]
        for j,s in enumerate(L):
            e=back((i-j*2+2)/5); it.append((s,132,900,118,(330,452,604,726)[j]+(1-e)*36,'l',-.03,e))
        return text(W,H,it)
    return None
def shop(img,f,W,H):
    n,a,l=M.shot_of(f); i=f-a
    if n!='hero' or i<10: return img
    e=back((i-9)/5); k=W/1920; x0,y0,w,h=122,800,336,92; ov=Image.new('L',(W*2,H*2),0); d=ImageDraw.Draw(ov)
    d.rounded_rectangle([x0*k*2,(y0+(1-e)*24)*k*2,(x0+w)*k*2,(y0+h+(1-e)*24)*k*2],h*k,fill=int(255*e)); m=np.asarray(ov.resize((W,H),Image.LANCZOS),np.float32)[...,None]/255
    img=img*(1-m)+m*np.array([.985,.985,.985],np.float32)
    t=text(W,H,[('SHOP NOW.',44,900,x0+w/2,y0+62+(1-e)*24,'m',.02,e)])[...,None]; return img*(1-t)+t*np.array([.055,.02,.60],np.float32)
def load(p):
    c=OpenEXR.File(p,separate_channels=True).channels(); g={k.split('.')[-1]:v.pixels for k,v in c.items()}
    return np.stack([g['B'],g['G'],g['R']],-1).astype(np.float32)
rng=np.random.default_rng(5)
def grade(path,f,size=None):
    x=load(path) if isinstance(path,str) else path
    if size and size[0]!=x.shape[1]: x=np.maximum(cv2.resize(x,size,interpolation=cv2.INTER_LANCZOS4 if size[0]>x.shape[1] else cv2.INTER_AREA),0)
    H,W=x.shape[:2]; x=bloom(x); yy,xx=np.mgrid[0:H,0:W]; v=1-.26*np.clip((((xx-W/2)/(W/2))**2+((yy-H/2)/(H/2))**2)/2,0,1)**1.4; x*=v[...,None]
    n,a,l=M.shot_of(f)
    if n=='paparazzi': x=x*(1+[.35,.08,0,0,0][(f-a)%5])+[.04,.01,0,0,0][(f-a)%5]
    y=tone(x).astype(np.float32); s=cv2.GaussianBlur(y,(0,0),W/1920*1.1); y=y+.38*(y-s)
    t=overlay(f,W,H)
    if t is not None:
        if n!='hero' : y=y*(1-.0*t[...,None])
        y=y*(1-t[...,None])+t[...,None]*.99
    y=shop(y,f,W,H); g=cv2.GaussianBlur(rng.normal(size=(H,W)).astype(np.float32),(0,0),.6)*.016; y=y+g[...,None]*(1-.7*y)
    return (np.clip(y,0,1)*255+.5).astype(np.uint8)
