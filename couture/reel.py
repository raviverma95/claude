"""BuyTech "Great shots" reel, 1080x1920, 12 s: the tree is the model, we look through the camera.
python reel.py STILLS_DIR DARK_DIR MUSIC.wav OUT.mp4 [frame ...]   (frames given: write PNG proofs to OUT/)"""
import sys,os,json,subprocess,tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
import grade,motion as M
HERE=os.path.dirname(os.path.abspath(__file__)); W,H=1080,1920; TOTAL=300; END=250
GREEN=(0,129,64); INK=(17,16,16); LIME=(64,214,120)
EDIT=[(0,19,0,1.7,1.0,(.5,.55),0),(20,29,0,1.22,1.0,(.5,.45),0),(28,29,0,1.25,1.36,(.45,.45),0),
 (35,43,0,1.2,1.04,(.5,.4),1),(44,51,0,1.2,1.0,(.5,.4),1),(53,59,0,1.2,1.0,(.5,.4),1),
 (60,63,0,1.3,1.05,(.5,.48),0),(68,63,1,1.35,1.5,(.5,.48),0),
 (75,81,0,1.15,1.03,(.5,.4),1),(80,89,0,1.15,1.03,(.5,.4),1),(85,81,1,1.15,1.03,(.5,.4),1),(90,89,1,1.15,1.03,(.5,.4),1),
 (95,113,0,1.05,1.0,(.5,.5),0),
 (115,120,0,1.15,1.03,(.5,.4),1),(120,127,0,1.15,1.03,(.5,.4),0),(125,120,1,1.15,1.03,(.5,.4),1),(130,127,1,1.15,1.03,(.5,.4),0),(135,120,0,1.4,1.28,(.5,.32),1),
 (140,142,0,1.,1.,(.5,.4),0),(145,147,0,1.,1.,(.5,.4),0),(150,152,0,1.,1.,(.5,.4),0),
 (155,165,0,1.45,1.0,(.5,.1),0),(170,178,0,1.0,1.16,(.5,.55),0),(185,200,0,1.05,1.0,(.5,.5),0),(205,235,0,1.05,1.0,(.5,.6),0)]
def F(sz,w=900): return ImageFont.truetype(f'{HERE}/fonts/Montserrat-{w}.ttf',int(round(sz)))
def back(x): x=min(max(x,0),1); return 1-(1-x)**4
class Layer:
    """2x supersampled RGBA drawing in 1080x1920 coordinates"""
    def __init__(s): s.im=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); s.d=ImageDraw.Draw(s.im); s.shadow=False
    def text(s,t,x,y,sz,col=(255,255,255),wt=900,an='m',tr=-.03,al=1):
        if al<=0: return
        runs=t if isinstance(t,list) else [(t,col)]; f=F(sz*2,wt); L=[(c,k,f.getlength(c)+tr*sz*2) for r_,k in runs for c in r_]; tot=sum(a for _,_,a in L)-tr*sz*2; px=x*2-(tot/2 if an=='m' else tot if an=='r' else 0)
        T=Image.new('RGBA',s.im.size,(0,0,0,0)); d=ImageDraw.Draw(T)
        for c,k,a in L: d.text((px,y*2),c,font=f,fill=(*k,int(255*al)),anchor='ls'); px+=a
        s.im.alpha_composite(T); return tot/2
    def line(s,pts,col,w): s.d.line([(x*2,y*2) for x,y in pts],fill=col,width=int(w*2),joint='curve')
    def over(s,y):
        a=np.asarray(s.im.resize((W,H),Image.LANCZOS),np.float32)/255; m=a[...,3:]
        if s.shadow: y=y*(1-.62*np.clip(cv2.GaussianBlur(a[...,3],(0,0),9)*2.2,0,1)[...,None])
        return y*(1-m)+a[...,2::-1]*m
def corners(l,x0,y0,x1,y1,n,col,w):
    for x,y,sx,sy in((x0,y0,1,1),(x1,y0,-1,1),(x0,y1,1,-1),(x1,y1,-1,-1)): l.line([(x,y+sy*n),(x,y),(x+sx*n,y)],col,w)
def viewfinder(l,f,box,lock):
    l.shadow=True
    corners(l,64,250,W-64,1500,54,(255,255,255,225),4); cx,cy=W/2,960
    l.line([(cx-16,cy),(cx+16,cy)],(255,255,255,120),2); l.line([(cx,cy-16),(cx,cy+16)],(255,255,255,120),2)
    if (f//6)%2==0: l.d.ellipse([92*2,284*2,114*2,306*2],fill=(255,59,48,255))
    l.text('LIVE',126,305,27,wt=600,an='l',tr=.04)
    l.d.rounded_rectangle([(W-150)*2,282*2,(W-100)*2,307*2],10,outline=(255,255,255,235),width=5); l.d.rectangle([(W-144)*2,288*2,(W-116)*2,301*2],fill=(255,255,255,235)); l.d.rectangle([(W-98)*2,290*2,(W-94)*2,299*2],fill=(255,255,255,235))
    sh=['1/250','1/320','1/200'][f//13%3]
    for t,x in((sh,230),('F2.8',432),('ISO 400',650),('AF-C',850)): l.text(t,x,1470,30,wt=600,tr=.02)
    if box is not None:
        x0,y0,x1,y1=box; g=26+(1-lock)*90; col=(*(LIME if lock>.95 else (255,255,255)),255); x0,x1=np.clip([x0-g,x1+g],84,W-84); y0,y1=y0-g,y1+g
        corners(l,x0,y0,x1,y1,34,col,6)
def raw(f,src,dark):
    """composited linear picture and the sunglasses box in screen pixels"""
    k=max(i for i,e in enumerate(EDIT) if e[0]<=f); s,st,mir,z0,z1,c,fl=EDIT[k]; n=(EDIT[k+1][0] if k+1<len(EDIT) else END)-s; i=f-s
    x=grade.load(f'{src}/{st:04d}.exr'); h,w=x.shape[:2]; b=json.load(open(f'{src}/{st:04d}.json'))
    if st==113: o=grade.load(f'{dark}/{st:04d}.exr'); ed=.98-1.0*np.clip((i-1)/14,0,1); m=np.clip((np.linspace(0,1,h)-ed)/.07,0,1)[:,None,None]; x=o*(1-m)+x*m
    if mir: x=x[:,::-1]; b=[1-b[2],b[1],1-b[0],b[3]]
    acc=0; S=6 if i<5 and abs(z0-z1)>.02 else 1
    for j in range(S+1):
        t=float(i) if j==S else max(0,i+(j/S-.5)*.7) if S>1 else i; e=1-np.exp(-t/1.9) if z0>z1 else t/n; z=z0+(z1-z0)*(.94*e+.06*min(1,t/n)); q=W/w*z; sk=10*np.exp(-t/1.6)*np.sin(t*2.6)*(z-1>.02)
        tx=float(np.clip((W-W*z)*(1-c[0] if mir else c[0])+sk,W-W*z,0)); ty=float(np.clip((H-H*z)*c[1]+sk*.6,H-H*z,0))
        if j<S: acc=acc+cv2.warpAffine(x,np.float32([[q,0,tx+q/2-.5],[0,q,ty+q/2-.5]]),(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    x=np.maximum(acc/S,0); 
    if fl: x=x*(1+[.9,.3,.08][i] if i<3 else 1)
    return x,[b[0]*W*z+tx,b[1]*H*z+ty,b[2]*W*z+tx,b[3]*H*z+ty],i
def develop(x):
    x=grade.bloom(x); yy,xx=np.mgrid[0:H,0:W]; v=1-.24*np.clip((((xx-W/2)/(W/2))**2+((yy-H/2)/(H/2))**2)/2,0,1)**1.4; y=grade.tone(x*v[...,None]).astype(np.float32)
    return np.clip(y+.38*(y-cv2.GaussianBlur(y,(0,0),1)),0,1)
def prints(f,src,dark):
    """paparazzi: every flash freezes into a print on the pile"""
    i=f-140; base=cv2.GaussianBlur(develop(raw(139,src,dark)[0]),(0,0),26)*.42; y=base
    for j,(st,rot,cx,cy) in enumerate(((142,-7,470,770),(147,6,620,930),(152,-2.5,540,860))):
        t=i-j*5
        if t<0: break
        p=develop(np.maximum(cv2.resize(grade.load(f'{src}/{st:04d}.exr'),(W,H),interpolation=cv2.INTER_CUBIC),0)); p=p[250:1650]; ph,pw=p.shape[:2]; bd=44
        c=np.ones((ph+bd*2+70,pw+bd*2,3),np.float32)*.975; c[bd:bd+ph,bd:bd+pw]=p; e=1-np.exp(-(t+.4)/1.0); s=1.25+(.73-1.25)*e; a=np.deg2rad(rot*e); ch,cw=c.shape[:2]; ca,sa=s*np.cos(a),s*np.sin(a)
        x0=W/2+(cx-W/2)*e; y0=H/2+(cy-H/2)*e; A=np.float32([[ca,-sa,x0-ca*cw/2+sa*ch/2],[sa,ca,y0-sa*cw/2-ca*ch/2]]); m=cv2.warpAffine(np.ones((ch,cw),np.float32),A,(W,H),flags=cv2.INTER_LINEAR)[...,None]
        sh=cv2.GaussianBlur(np.roll(m[...,0],22,0),(0,0),24)[...,None]*.55; y=y*(1-sh); y=y*(1-m)+cv2.warpAffine(c,A,(W,H),flags=cv2.INTER_AREA)*m
    fl=[.85,.35,.08,0,0][i%5]; return y*(1-fl)+fl
def endcard(f):
    i=f-END; y=np.ones((H,W,3),np.float32); yy,xx=np.mgrid[0:H,0:W].astype(np.float32); e0=back((i+1)/9)
    r=np.hypot(xx-W/2,yy-770); m=np.clip((470*e0-r)/2,0,1)[...,None]; y=y*(1-m)+np.array([.945,.975,.955],np.float32)[::-1]*m
    l=Layer(); a0=-60; l.d.arc([(W/2-500)*2,(770-500)*2,(W/2+500)*2,(770+500)*2],a0,a0+70*e0,fill=(*GREEN,255),width=16)
    lg=Image.open(HERE+'/logo-crop.png').convert('RGBA'); e=back((i+1)/6); w=int(1480*(.86+.14*e)); lg=lg.resize((w,int(w*lg.height/lg.width)),Image.LANCZOS); l.im.alpha_composite(lg,(W-w//2,int(1140-lg.height/2)))
    e=back((i-5)/6); l.text('End the year',W/2,905+(1-e)*40,104,INK,800,al=e); e=back((i-8)/6); l.text([('in ',INK),('focus.',GREEN)],W/2,1022+(1-e)*40,104,wt=800,al=e)
    e=back((i-13)/6)
    if e>0:
        o=(1-e)*40; p=1+.025*np.sin(max(0,i-20)*.5)*(i>20); hw,hh=270*p,60*p; B=Layer(); B.d.rounded_rectangle([(W/2-hw)*2,(1190+o-hh)*2,(W/2+hw)*2,(1190+o+hh)*2],36,fill=(*GREEN,255)); B.text('Shop cameras',W/2-34,1206+o,46,wt=800,tr=-.01)
        x=W/2+172; Y=1190+o; B.line([(x,Y),(x+46,Y)],(255,255,255,255),5); B.line([(x+29,Y-16),(x+46,Y),(x+29,Y+16)],(255,255,255,255),5); B.im.putalpha(B.im.getchannel('A').point(lambda v:int(v*e))); l.im.alpha_composite(B.im)
    e=back((i-17)/6); l.text('buytech.ae',W/2,1346,52,INK,800,al=e,tr=-.01); e=back((i-20)/6); l.text('Free UAE delivery  ·  12-month warranty',W/2,1424,34,(80,86,84),600,al=e,tr=0)
    return l.over(y)
def frame(a):
    f,d,src,dark=a; cv2.setNumThreads(1); rng=np.random.default_rng(1000+f)
    if f>=END: y=endcard(f)
    elif 140<=f<155: y=prints(f,src,dark)
    else:
        x,box,i=raw(f,src,dark); y=develop(x); l=Layer(); u=lambda s,n=4:back((f-s+1)/n)
        if f<60: viewfinder(l,f,box if f>=5 else None,back((f-5)/8) if f<20 else back((i+1)/4))
        if 75<=f<95 or 115<=f<140: viewfinder(l,f,None if f<95 else box,back((i+1)/3))
        if 63<=f<75: l.text('FULL',W/2,860+(1-u(63))*60,372,al=u(63)); 
        if 67<=f<75: l.text('FRAME.',W/2,1130+(1-u(67))*60,258,al=u(67))
        if 95<=f<115: l.text('LOW LIGHT?',W/2,322,104,al=u(95,3))
        if 158<=f<170: l.text("EVERYONE’S",W/2,1130+(1-u(158))*50,142,al=u(158)); l.text('A STAR.',W/2,1290+(1-u(161))*50,190,al=u(161))
        if 189<=f<205: l.text('SHOTS.',W/2,1440+(1-u(189))*90,268,al=u(189))
        if 205<=f<END: l.text('MINUS THE',W/2,262+(1-u(207,5))*36,100,al=u(207,5)); l.text('BIG PRICE TAG.',W/2,372+(1-u(211,5))*36,113,al=u(211,5))
        y=l.over(y)
        if f in(19,34,59): y=y*.35+.65      # shutter click into the cut
        if f==249: y=y*.3+.7
    g=cv2.GaussianBlur(rng.normal(size=(H,W)).astype(np.float32),(0,0),.6)*(.004 if f>=END else .014); y=y+g[...,None]*(1-.7*y)
    cv2.imwrite(f'{d}/{f:04d}.png',(np.clip(y,0,1)*255+.5).astype(np.uint8))
if __name__=='__main__':
    src,dark,wav,out=sys.argv[1:5]
    if sys.argv[5:]:
        os.makedirs(out,exist_ok=True)
        for f in map(int,sys.argv[5:]): frame((f,out,src,dark))
        sys.exit()
    with tempfile.TemporaryDirectory() as d:
        with ProcessPoolExecutor(4) as ex: list(ex.map(frame,[(f,d,src,dark) for f in range(TOTAL)]))
        subprocess.check_call(['ffmpeg','-v','error','-y','-framerate','25','-i',f'{d}/%04d.png','-i',wav,'-c:v','libx264','-preset','medium','-crf','18','-maxrate','20M','-bufsize','30M','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
          '-af','volume=-4.8dB','-c:a','aac','-b:a','256k','-t','12','-movflags','+faststart',out])
