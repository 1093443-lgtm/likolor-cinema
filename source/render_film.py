"""Offline cinematic composite. Textured photographic billboards on 3D trajectories,
not a volumetric fluid/solid simulation. All pictures are artistic concepts."""
from pathlib import Path
import cv2,numpy as np,math,subprocess
root=Path(__file__).resolve().parents[1]
W,H,FPS,D=1280,720,24,24
cv2.setNumThreads(2)
frames=[cv2.resize(cv2.imread(str(p)),(W,H),interpolation=cv2.INTER_CUBIC) for p in sorted((root/'master-frames').glob('*.webp'))]
assert len(frames)==4
x,y=np.meshgrid(np.arange(W,dtype=np.float32),np.arange(H,dtype=np.float32)); rng=np.random.default_rng(591)
noise0=cv2.resize(rng.random((42,75),dtype=np.float32),(W,H),interpolation=cv2.INTER_CUBIC);noise0=np.clip(noise0,0,1)
noise1=cv2.resize(rng.random((14,24),dtype=np.float32),(W,H),interpolation=cv2.INTER_CUBIC);noise1=np.clip(noise1,0,1)
heat=[]
for im in frames:
 b,g,r=cv2.split(im.astype(np.float32)/255);heat.append(cv2.GaussianBlur(np.clip((r-g)*3,0,1)*np.clip((r-b)*2.5,0,1)*np.clip((r-.32)*2.2,0,1),(0,0),7))
def sm(v):
 v=np.clip(v,0,1);return v*v*(3-2*v)
def ease(v): return float(sm(v))
def mix(a,b,m): return np.clip(a.astype(np.float32)*(1-m)+b.astype(np.float32)*m,0,255).astype(np.uint8)
def camera(i,u,t,extra=0,focus=None):
 p=ease(u);z=[1.035+.13*p,1.04+.12*p,1.14-.09*p,1.12-.09*p][i]+extra
 cx,cy=focus or (W*[.69,.71,.72,.72][i],H*[.48,.46,.54,.50][i]);
 dx=[-12,9,-7,-13][i]*p;dy=[-6,4,0,4][i]*p
 M=np.float32([[z,0,(1-z)*cx+dx],[0,z,(1-z)*cy+dy]])
 im=cv2.warpAffine(frames[i],M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT101)
 if i<2:
  m=cv2.warpAffine(heat[i],M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT101)
  hot=m*(.6+1.9*math.sin(t*1.1)**2);smoke=(np.clip((.65-y/H)*2,0,1)*(.35+noise1)) if i==0 else .18*noise1
  mx=x+hot*np.sin(y*.055+t*3.1)+smoke*3.2*np.sin(y*.021+t*.61)
  my=y+hot*.5*np.cos(x*.044+t*2.7)+smoke*2.5*np.cos(x*.014+t*.5)
  im=cv2.remap(im,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT101)
  glow=(m*(.035+.025*math.sin(t*2.7)+.015*math.sin(t*5.2)))[:,:,None]
  im=np.clip(im.astype(np.float32)+glow*np.array([25,85,180],np.float32),0,255).astype(np.uint8)
 return im
# Isolate actual textured fragments from the artwork, retaining their silhouettes.
raw=cv2.imread(str(root/'master-frames/02-matter.webp'))
polys=[[(481,147),(497,113),(524,90),(538,63),(563,72),(589,84),(615,100),(644,124),(685,147),(726,177),(755,210),(759,242),(733,274),(699,304),(665,324),(638,337),(602,324),(578,293),(549,274),(524,240),(503,207),(484,181)],[(357,129),(367,111),(396,91),(421,85),(438,104),(456,129),(441,144),(415,157),(380,172),(365,154)],[(420,276),(436,264),(459,261),(475,270),(482,286),(468,304),(449,310),(428,303),(413,291)],[(510,366),(521,355),(539,352),(555,358),(564,371),(559,386),(544,397),(526,397),(511,386)]]
rocks=[]
for poly in polys:
 mask=np.zeros(raw.shape[:2],np.uint8);cv2.fillPoly(mask,[np.array(poly,np.int32)],255);mask=cv2.GaussianBlur(mask,(3,3),.65);bx,by,bw,bh=cv2.boundingRect(np.array(poly,np.int32));pad=3;bx=max(0,bx-pad);by=max(0,by-pad);bw=min(raw.shape[1]-bx,bw+2*pad);bh=min(raw.shape[0]-by,bh+2*pad)
 rocks.append(np.dstack([raw[by:by+bh,bx:bx+bw],mask[by:by+bh,bx:bx+bw]]))
(root/'assets/fragment-textures').mkdir(exist_ok=True)
for i,r in enumerate(rocks):cv2.imwrite(str(root/f'assets/fragment-textures/rock-{i}.png'),r)
# Premultiplied-alpha textured plane compositing. Each piece moves on its own 3D trajectory.
def sprite(im,tex,cx,cy,diam,angle,alpha=1,blur=0,grade=1):
 if diam<3 or alpha<=.005:return
 th,tw=tex.shape[:2];s=diam/max(tw,th);side=int(min(2500,math.ceil(diam*1.45)))+8
 M=cv2.getRotationMatrix2D((tw*.5,th*.5),angle,s);M[:,2]+=(side*.5-tw*.5,side*.5-th*.5)
 a=tex[:,:,3].astype(np.float32)/255;pm=np.dstack([tex[:,:,:3].astype(np.float32)*a[:,:,None],a]);v=cv2.warpAffine(pm,M,(side,side),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
 if blur>.3:v=cv2.GaussianBlur(v,(0,0),min(blur,8))
 ox=int(cx-side/2);oy=int(cy-side/2);x0=max(0,ox);x1=min(W,ox+side);y0=max(0,oy);y1=min(H,oy+side)
 if x1<=x0 or y1<=y0:return
 v=v[y0-oy:y1-oy,x0-ox:x1-ox];m=np.clip(v[:,:,3:4]*alpha,0,1);im[y0:y1,x0:x1]=np.clip(im[y0:y1,x0:x1].astype(np.float32)*(1-m)+v[:,:,:3]*alpha*grade,0,255).astype(np.uint8)
# Birth offsets, independent xyz velocities, angular momentum and depth.
frags=[]
for k in range(32):
 frags.append((k%4,float(rng.uniform(-.72,.8)),float(rng.uniform(-.48,.4)),float(rng.uniform(1.7,4.9)),float(rng.uniform(-.4,.65)),float(rng.uniform(-.34,.15)),float(rng.uniform(.25,.9)),float(rng.uniform(18,73)),float(rng.uniform(-180,180)),float(rng.uniform(-48,48)),float(rng.uniform(0,1))))
embers=rng.uniform(0,1,(170,6))
def particles(im,t,strength):
 if strength<.005:return
 layer=np.zeros_like(im)
 for a,b,c,d,e,f in embers:
  life=(t*(.22+.25*c)+f)%1; fade=math.sin(math.pi*life)**1.4*strength
  z=1.6+3.8*d-.65*life; q=2.7/z;px=W*(.63+(a-.51)*.65*q+(.05+e*.07)*life);py=H*(.63+(b-.45)*.55*q-(.13+c*.2)*life)
  if 0<=px<W and 0<=py<H:
   v=int(180*fade);rr=max(1,int(q*(.5+c*1.1)));pt=(int(px),int(py));cv2.line(layer,pt,(int(px-2*q),int(py+3*q)),(int(v*.24),int(v*.57),v),rr,cv2.LINE_AA)
 glow=cv2.GaussianBlur(layer,(0,0),2.6);cv2.add(im,cv2.addWeighted(layer,.85,glow,.65,0),dst=im)
def fragments(im,t,strength):
 if strength<.005:return
 zsorted=[]
 for k,(idx,xx,yy,zz,vx,vy,vz,size,angle,spin,delay) in enumerate(frags):
  u=max(0,t-delay*.6);z=max(.75,zz-vz*u*.41);dx=xx+vx*u*.26;dy=yy+vy*u*.26+.045*u*u
  q=2.6/z;cx=W*(.68+dx*q*.37);cy=H*(.47+dy*q*.55);diam=size*q*1.5
  a=strength*ease(u/.6)*(1-ease((u-5.0)/1.4))
  zsorted.append((z,idx,cx,cy,diam,angle+spin*u,a))
 for z,idx,cx,cy,diam,ang,a in sorted(zsorted,reverse=True):sprite(im,rocks[idx],cx,cy,diam,ang,a,blur=max(0,abs(z-2.8)*.9),grade=.88)
def occlusion(a,b,f,t):
 # A dark, textured rock passes the lens. Scene changes only under its cover.
 f=ease(f);m=sm((f-(x/W*.30+.32+noise1*.12))*8)[:,:,None]
 im=mix(a,b,m)
 # foreground focus pull; subdued illumination, no artificial black cube.
 strength=math.sin(math.pi*f)**1.5
 sprite(im,rocks[0],W*(1.72-1.6*f),H*(.49+.10*f),W*(.54+1.05*strength),-15-38*f,strength*.98,blur=9*strength,grade=.48)
 return im
def render(t):
 i=min(3,int(t//6));u=(t-i*6)/6
 if i==0:
  im=camera(0,u,t)
  particles(im,t,.47)
  if u>.77:
   f=(u-.77)/.23;im=occlusion(im,camera(1,0,t),f,t);particles(im,t,math.sin(math.pi*f)*.65)
 elif i==1:
  im=camera(1,u,t)
  fragments(im,t-6,.64*(1-ease((u-.72)/.25)));particles(im,t,.72*(1-ease((u-.7)/.3)))
  if u>.70:
   f=(u-.70)/.30
   # Approach heated material, then reveal a cool ceramic surface through ash and light.
   a=camera(1,u,t,extra=.34*ease(f),focus=(W*(.71+.06*ease(f)),H*(.46+.08*ease(f))));b=camera(2,0,t,extra=.17*(1-ease(f)))
   mask=sm((f-(.27+.38*noise1+.15*(1-x/W)))*6)[:,:,None]
   im=mix(a,b,mask)
   shroud=math.sin(math.pi*f)*.15;fog=(noise0*.65+noise1*.35)*shroud;im=np.clip(im.astype(np.float32)*(1-fog[:,:,None])+np.array([55,61,73])*fog[:,:,None],0,255).astype(np.uint8)
   fragments(im,t-6,.64*(1-ease(f))+.16*math.sin(math.pi*f));particles(im,t,.72*(1-ease(f)))
 elif i==2:
  im=camera(2,u,t)
  if u>.62:
   f=(u-.62)/.38;v=ease(f)
   # Focus coordinates, focal length and the endpoint all match adjacent shots.
   a=camera(2,u,t,extra=.64*v,focus=(W*(.72+.05*v),H*(.54+.11*v)));b=camera(3,0,t,extra=.29*(1-v),focus=(W*(.72+.14*(1-v)),H*(.50-.05*(1-v))))
   m=sm((f-.28)/.58);im=mix(a,b,m)
   if .25<f<.85:im=cv2.GaussianBlur(im,(0,0),math.sin(math.pi*sm((f-.25)/.60))*1.6+.05)
 else:im=camera(3,u,t)
 # restrained film grain, vignette and highlight rolloff
 return im
out=root/'assets/vulkany-reference-film.mp4'
cmd=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','20','-g','6','-keyint_min','6','-sc_threshold','0','-pix_fmt','yuv420p','-movflags','+faststart','-threads','3',str(out)]
if __name__=='__main__':
 import sys
 if '--stills' in sys.argv:
  for t in (3,5.3,7.8,10.6,11.3,12.4,17.2,19.5):cv2.imwrite(str(root/f'frame-{t:.1f}.jpg'),render(t),[cv2.IMWRITE_JPEG_QUALITY,94])
 else:
  p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
  for k in range(D*FPS):p.stdin.write(render(k/FPS).tobytes())
  p.stdin.close();assert p.wait()==0;print(out,out.stat().st_size)
