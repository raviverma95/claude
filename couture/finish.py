"""python finish.py EXR_DIR MUSIC.wav OUT.mp4 [WIDTH]  : grade + type + encode"""
import sys,os,glob,subprocess,tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np,cv2
import grade,motion as M
src,wav,out=sys.argv[1:4]; W=int(sys.argv[4]) if len(sys.argv)>4 else 1920; H=W*9//16
have=sorted(int(os.path.basename(p)[:4]) for p in glob.glob(src+'/[0-9]*.exr'))
def source(f):
    """the static hero is rendered every third frame; in-betweens are motion-interpolated"""
    if f in have: return grade.load(f'{src}/{f:04d}.exr')
    lo=[h for h in have if h<f]; hi=[h for h in have if h>f]; assert lo and hi,f'missing frame {f}'; a,b=lo[-1],hi[0]; assert M.shot_of(a)==M.shot_of(b) and b-a<=3,f'gap {a}-{b}'
    A,B=(grade.load(f'{src}/{x:04d}.exr') for x in(a,b)); k=(f-a)/(b-a); g=lambda x:(np.clip(x[...,1]*2.2,0,1)**.45*255).astype(np.uint8)
    d=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); fl=np.clip(d.calc(g(A),g(B),None),-6,6); h,w=fl.shape[:2]; y,x=np.mgrid[0:h,0:w].astype(np.float32)
    wa=cv2.remap(A,x-fl[...,0]*k,y-fl[...,1]*k,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE); wb=cv2.remap(B,x+fl[...,0]*(1-k),y+fl[...,1]*(1-k),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    return np.maximum(wa*(1-k)+wb*k,0)
def one(a):
    f,d=a; cv2.setNumThreads(1); grade.rng=np.random.default_rng(1000+f); cv2.imwrite(f'{d}/{f:04d}.png',grade.grade(source(f),f,(W,H)))
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        with ProcessPoolExecutor(4) as ex: list(ex.map(one,[(f,d) for f in range(M.TOTAL)]))
        subprocess.check_call(['ffmpeg','-v','error','-y','-framerate','25','-i',f'{d}/%04d.png','-i',wav,'-c:v','libx264','-preset','slow','-crf','15','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
          '-af','volume=-4.3dB','-c:a','aac','-b:a','320k','-t','10','-movflags','+faststart',out])
