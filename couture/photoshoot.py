"""Photo-shoot cut: 19 sharp stills, animated in the edit on the same beat grid, titles and music as the film.
python photoshoot.py STILLS_DIR DARK_DIR MUSIC.wav OUT.mp4"""
import sys,subprocess,tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np,cv2
import grade,motion as M
W,H=1920,1080
# first frame, still, mirrored, zoom from -> to, focus point (0..1), flash on the cut
EDIT=[(0,19,0,1.75,1.0,(.5,.55),0),(20,29,0,1.30,1.05,(.45,.45),0),(28,29,0,1.42,1.55,(.33,.55),0),
 (35,43,0,1.22,1.05,(.5,.45),1),(44,51,0,1.22,1.05,(.5,.45),1),(53,59,0,1.22,1.05,(.5,.45),1),
 (60,63,0,1.25,1.03,(.5,.5),0),(68,63,1,1.35,1.50,(.5,.45),0),
 (75,81,0,1.18,1.05,(.5,.45),1),(80,89,0,1.18,1.05,(.5,.45),1),(85,81,1,1.18,1.05,(.5,.45),1),(90,89,1,1.18,1.05,(.5,.45),1),
 (95,113,0,1.05,1.0,(.5,.5),0),
 (115,120,0,1.18,1.06,(.5,.5),1),(120,127,0,1.18,1.06,(.5,.5),0),(125,120,1,1.18,1.06,(.5,.5),1),(130,127,1,1.18,1.06,(.5,.5),0),(135,120,0,1.34,1.22,(.5,.35),1),
 (140,142,0,1.12,1.03,(.5,.4),0),(145,147,0,1.12,1.03,(.5,.5),0),(150,152,0,1.12,1.03,(.5,.4),0),
 (155,165,0,1.45,1.03,(.5,.0),0),(170,178,0,1.02,1.22,(.5,.55),0),(185,200,0,1.05,1.0,(.5,.5),0),(205,235,0,1.0,1.0,(.5,.5),0)]
def frame(a):
    f,d,src,dark=a; cv2.setNumThreads(1); k=max(i for i,e in enumerate(EDIT) if e[0]<=f); s,st,mir,z0,z1,c,fl=EDIT[k]
    n=(EDIT[k+1][0] if k+1<len(EDIT) else M.TOTAL)-s; i=f-s
    x=grade.load(f'{src}/{st:04d}.exr'); h,w=x.shape[:2]
    if st==113:                                    # fairy lights climb the tree, bottom to top
        o=grade.load(f'{dark}/{st:04d}.exr'); edge=1.12-1.30*np.clip((i-1)/14,0,1); m=np.clip((np.linspace(0,1,h)-edge)/.09,0,1)[:,None,None]; x=o*(1-m)+x*m
    if mir: x=x[:,::-1]
    # each shot hits fast, then keeps drifting: averaged over the shutter for real zoom blur
    acc=0; S=6 if i<5 and abs(z0-z1)>.02 else 1
    for j in range(S):
        t=max(0,i+(j/S-.5)*.7 if S>1 else i); e=1-np.exp(-t/1.9) if z0>z1 else t/n; z=z0+(z1-z0)*(.94*e+.06*min(1,t/n))
        cy=c[1]; q=W/w*z; sh=10*np.exp(-t/1.6)*np.sin(t*2.6)*(z-1>.02)
        tx=(W-W*z)*(1-c[0] if mir else c[0])+sh; ty=(H-H*z)*cy+sh*.6
        tx=float(np.clip(tx,W-W*z,0)); ty=float(np.clip(ty,H-H*z,0))
        A=np.float32([[q,0,tx+q/2-.5],[0,q,ty+q/2-.5]]); acc=acc+cv2.warpAffine(x,A,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    x=np.maximum(acc/S,0)
    if fl: x=x*(1+[.9,.3,.08][i] if i<3 else 1)
    grade.rng=np.random.default_rng(1000+f); cv2.imwrite(f'{d}/{f:04d}.png',grade.grade(x,f))
if __name__=='__main__':
    src,dark,wav,out=sys.argv[1:5]
    with tempfile.TemporaryDirectory() as d:
        with ProcessPoolExecutor(4) as ex: list(ex.map(frame,[(f,d,src,dark) for f in range(M.TOTAL)]))
        subprocess.check_call(['ffmpeg','-v','error','-y','-framerate','25','-i',f'{d}/%04d.png','-i',wav,'-c:v','libx264','-preset','slow','-crf','15','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
          '-af','volume=-4.8dB','-c:a','aac','-b:a','320k','-t','10','-movflags','+faststart',out])
