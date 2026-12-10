"""Offline geometric material study. Mesa/EGL OpenGL, marching cubes closed meshes,
Voronoi fracture, microdisplaced surface and triplanar texture. Artistic geometry;
not a measured product model or physically solved fracture. No network required."""
from pathlib import Path
import os, ctypes as C, math, sys, json, subprocess
import numpy as np, cv2
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes
import trimesh
from PIL import Image
R=Path(__file__).resolve().parents[1]; A=R/'assets'; A.mkdir(exist_ok=True)
os.environ.setdefault('EGL_PLATFORM','surfaceless');os.environ.setdefault('LP_NUM_THREADS','4')
W,H=1280,720; FPS=24; D=8
rng=np.random.default_rng(20261210)
# Isotropic grid, real 3D relief and irregular edges. A rounded brick is a scalar field.
spacing=.018; coords=[np.arange(-h,h+spacing*.5,spacing,dtype=np.float32) for h in (1.38,.49,.73)]
x,y,z=np.meshgrid(*coords,indexing='ij'); dims=np.array([1.23,.325,.575],np.float32)
q=np.stack([abs(x),abs(y),abs(z)],-1)-(dims-.06)
base=np.linalg.norm(np.maximum(q,0),axis=-1)+np.minimum(np.max(q,axis=-1),0)-.06
noise=np.zeros_like(base)
for scale,amp in [(10,.007),(25,.005),(60,.003)]:
 small=rng.standard_normal(tuple(max(3,int(n/scale*3)) for n in base.shape)).astype(np.float32)
 from scipy.ndimage import zoom
 res=zoom(small,np.array(base.shape)/small.shape,order=3)
 noise+=amp*np.clip(res[:base.shape[0],:base.shape[1],:base.shape[2]],-2.2,2.2)
# coherent smaller surface pits, not random displacement per triangle
noise+=.003*np.sin(x*63+np.sin(z*27)*2)*np.sin(y*71+np.sin(x*19))*np.sin(z*57)
field=base+noise
origin=np.array([c[0] for c in coords]); grid=np.stack([x,y,z],-1)
def mesh_from(f):
 v,faces,_,_=marching_cubes(f,0,spacing=(spacing,)*3,allow_degenerate=False);v+=origin
 m=trimesh.Trimesh(vertices=v,faces=faces,process=True);m.fix_normals();return m
whole=mesh_from(field)
seeds=[]
for j in range(2):
 for k in range(2):
  for i in range(3):seeds.append(np.array([-.82+i*.82,(-.17+j*.34),(-.28+k*.56)])+rng.uniform(-.12,.12,3))
seeds=np.array(seeds,np.float32); warp=grid+np.stack([.023*np.sin(y*31+z*13)+.011*np.sin(z*61),.018*np.sin(z*28+x*17)+.008*np.sin(x*63),.020*np.sin(x*24+y*19)+.010*np.sin(y*57)],-1); dist=np.stack([np.sum((warp-s)**2,axis=-1) for s in seeds]); pieces=[]
for i in range(len(seeds)):
 others=np.min(np.delete(dist,i,axis=0),axis=0)
 # zero of max is intersection of brick and Voronoi cell; narrow gap for visual separation
 f=np.maximum(field,(dist[i]-others)/1.4+.002)
 m=mesh_from(f); pieces.append(m)
# texture from prior artistic material frame, rectified top surface then color-normalized.
img=cv2.imread(str(R/'master-frames/03-material.webp'))
quad=np.float32([[503,236],[799,171],[798,296],[504,380]])
tex=cv2.warpPerspective(img,cv2.getPerspectiveTransform(quad,np.float32([[0,0],[511,0],[511,511],[0,511]])),(512,512),borderMode=cv2.BORDER_REFLECT101)
gray=cv2.cvtColor(tex,cv2.COLOR_BGR2GRAY).astype(np.float32)/255
local=gray-cv2.GaussianBlur(gray,(0,0),13); detail=np.clip(.36+local*1.75+(gray-gray.mean())*.30,.055,.69)
col=np.clip(np.stack([detail*.59,detail*.73,detail*.98],-1)*255,0,255).astype(np.uint8)
# neutralized copper/brown albedo with microrelief map, art reference not measured
cv2.imwrite(str(A/'ceramic-albedo.png'),col)
height=np.clip(.50+local*1.55,0,1);gy,gx=np.gradient(height);norm=np.dstack([-gx*8,-gy*8,np.ones_like(gx)]);norm/=np.linalg.norm(norm,axis=-1,keepdims=True)
normal=np.uint8(np.clip((norm*.5+.5)*255,0,255));Image.fromarray(normal).save(A/'ceramic-normal.png')
# Export genuinely volumetric mesh geometry. The GLB material has a UV-mapped albedo.
def export_mesh(m):
 vv=np.asarray(m.vertices); nn=np.asarray(m.vertex_normals); ax=np.argmax(abs(nn),axis=1);uv=np.zeros((len(vv),2));
 for i in range(3):
  ids=ax==i; a,b=[j for j in range(3) if j!=i];uv[ids]=vv[ids][:,[a,b]]*.8+.5
 # Texture sampler repeats in glTF; roughness non-metal dielectric.
 mat=trimesh.visual.material.PBRMaterial(name='Artistic ceramic',baseColorTexture=Image.open(A/'ceramic-albedo.png'),metallicFactor=0,roughnessFactor=.83)
 m.visual=trimesh.visual.texture.TextureVisuals(uv=uv,material=mat);return m
export_mesh(whole.copy()).export(A/'ceramic-brick.glb')
scene=trimesh.Scene();
for i,m in enumerate(pieces):scene.add_geometry(export_mesh(m.copy()),node_name=f'fracture_{i+1:02d}',geom_name=f'fracture_{i+1:02d}')
scene.export(A/'ceramic-fragments.glb')
print('geometry',len(whole.vertices),len(whole.faces),'pieces',len(pieces), 'watertight',all(m.is_watertight for m in pieces),flush=True)
# EGL setup
E=C.CDLL('libEGL.so.1');G=C.CDLL('libGL.so.1');I=C.c_int;U=C.c_uint;F=C.c_float;P=C.c_void_p

def bind(lib,name,restype,args):
 f=getattr(lib,name);f.restype=restype;f.argtypes=args;return f

def ef(n,r,*a):return bind(E,n,r,a)
def gl(n,r,*a):return bind(G,n,r,a)
Dpy=ef('eglGetDisplay',P,P)(None);a=I();b=I();assert ef('eglInitialize',I,P,C.POINTER(I),C.POINTER(I))(Dpy,C.byref(a),C.byref(b));assert ef('eglBindAPI',I,U)(0x30A2)
cfg=P();num=I();attrs=(I*13)(0x3033,1,0x3040,8,0x3024,8,0x3023,8,0x3022,8,0x3025,24,0x3038);assert ef('eglChooseConfig',I,P,C.POINTER(I),C.POINTER(P),I,C.POINTER(I))(Dpy,attrs,C.byref(cfg),1,C.byref(num)) and num.value
surf=ef('eglCreatePbufferSurface',P,P,P,C.POINTER(I))(Dpy,cfg,(I*5)(0x3057,W,0x3056,H,0x3038));ctx=ef('eglCreateContext',P,P,P,P,C.POINTER(I))(Dpy,cfg,None,(I*1)(0x3038));assert ef('eglMakeCurrent',I,P,P,P,P)(Dpy,surf,surf,ctx)
renderer=gl('glGetString',C.c_char_p,U)(0x1F01).decode();print(renderer,flush=True)
create=gl('glCreateShader',U,U);source=gl('glShaderSource',None,U,I,C.POINTER(C.c_char_p),P);compile_=gl('glCompileShader',None,U);get=gl('glGetShaderiv',None,U,U,C.POINTER(I));log=gl('glGetShaderInfoLog',None,U,I,P,P)
def shader(kind,s):
 q=create(kind);ss=C.c_char_p(s.encode());source(q,1,C.byref(ss),None);compile_(q);i=I();get(q,0x8B81,C.byref(i));
 if not i.value:
  buf=C.create_string_buffer(8192);log(q,8192,None,buf);raise RuntimeError(buf.value.decode())
 return q
V='''#version 330 core
layout(location=0) in vec3 position; layout(location=1) in vec3 normal;
uniform mat4 model, vp; out vec3 world, obj, N;
void main(){ vec4 w=model*vec4(position,1); world=w.xyz; obj=position;N=mat3(model)*normal;gl_Position=vp*w; }'''
FS='''#version 330 core
in vec3 world,obj,N;out vec4 frag;uniform sampler2D albedo,heightmap;uniform vec3 eye;uniform float heat;uniform int ground;uniform int broken;uniform mat4 lightVP;uniform sampler2D shadowTex;
vec3 tonemap(vec3 v){return pow(clamp((v*(2.51*v+.03))/(v*(2.43*v+.59)+.14),0.,1.),vec3(1./2.2));}
float hash(vec3 p){return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453);}
float noise(vec3 p){vec3 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);}
vec3 sampletri(sampler2D tex,vec3 p,vec3 n){vec3 w=pow(abs(n),vec3(5));w/=max(dot(w,vec3(1)),.001);return texture(tex,p.yz*1.4).rgb*w.x+texture(tex,p.xz*1.4).rgb*w.y+texture(tex,p.xy*1.4).rgb*w.z;}
vec3 light(vec3 base,vec3 n,vec3 v,vec3 l,vec3 radiance,float rough){vec3 h=normalize(l+v);float nl=max(dot(n,l),0.),nv=max(dot(n,v),.001),nh=max(dot(n,h),.001),vh=max(dot(v,h),0.);float a=rough*rough,a2=a*a;float d=a2/(3.14159*pow(nh*nh*(a2-1.)+1.,2.));float k=pow(rough+1.,2.)/8.;float g=nv/(nv*(1.-k)+k)*nl/(nl*(1.-k)+k);vec3 f=vec3(.04)+.96*pow(1.-vh,5.);return radiance*nl*(base*(1.-f)/3.14159+d*g*f/(4.*nv*max(nl,.001)));}
float shadow(vec3 p,vec3 n){vec4 clip=lightVP*vec4(p,1);vec3 uv=clip.xyz/clip.w*.5+.5;if(uv.x<0.||uv.x>1.||uv.y<0.||uv.y>1.||uv.z>1.)return 1.;float bias=max(.00065,.002*(1.-max(0.,dot(n,normalize(vec3(-.6,.9,1.25))))));float a=0.;for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){float z=texture(shadowTex,uv.xy+vec2(i,j)/1536.).r;a+=step(uv.z-bias,z);}return mix(.24,1.,a/9.);}
void main(){if(ground==1){float r=length((world.xz-vec2(.8,0))*vec2(.46,.78));float soft=exp(-r*r*2.7);float gr=noise(world*8.)*.005;vec3 c=mix(vec3(.006,.007,.008),vec3(.024,.018,.014),exp(-r*r*.27));c*=1.-soft*.83;frag=vec4(tonemap(c+gr),1);return;}
vec3 n=normalize(N),v=normalize(eye-world);vec3 o=normalize(cross(dFdx(obj),dFdy(obj)));vec3 base=pow(sampletri(albedo,obj,abs(o)),vec3(2.2));float h=sampletri(heightmap,obj,abs(o)).r;float hx=dFdx(h),hy=dFdy(h);vec3 dpdx=dFdx(world),dpdy=dFdy(world);vec3 r1=cross(dpdy,n),r2=cross(n,dpdx);float det=dot(dpdx,r1);vec3 pert=normalize(abs(det)*n-sign(det)*(hx*r1+hy*r2)*.025);n=normalize(mix(n,pert,.8));float pit=noise(obj*74.);float r=noise(obj*8.);base*=mix(.60,1.30,r)*mix(.73,1.08,pit);float rough=.83+.12*pit;
float sh=shadow(world,n);vec3 c=base*vec3(.17,.20,.25);c+=sh*light(base,n,v,normalize(vec3(-.6,.9,1.25)),vec3(3.7,3.25,2.85),rough);c+=light(base,n,v,normalize(vec3(1.0,.48,-.9)),vec3(5.9,1.8,.58),rough);c+=light(base,n,v,normalize(vec3(.4,.1,1.)),vec3(.45,.55,.72),rough);c*=.62+.38*smoothstep(.15,.55,h);
vec3 q=abs(obj)-vec3(1.17,.265,.515);float sd=length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-.06;float inside=1.-smoothstep(-.075,-.018,sd);float hot=heat*float(broken)*inside;float ember=pow(max(0.,noise(obj*19.)*.7+noise(obj*61.)*.3),2.);float fiss=1.-smoothstep(.028,.115,abs(noise(obj*10.+2.8*vec3(noise(obj*29.),noise(obj*31.+4.),noise(obj*37.+9.)))-.5));c*=mix(1.,.52,inside*float(broken));c+=hot*(vec3(3.6,.38,.018)*fiss*.62+vec3(1.7,.30,.035)*ember*.30);
float rim=pow(1.-max(dot(n,v),0.),3.0);c+=heat*vec3(.32,.048,.009)*pow(max(0.,.74-h),2.)*(.25+rim);frag=vec4(tonemap(c),1.); }'''
vs=shader(0x8B31,V);fs=shader(0x8B30,FS);program=gl('glCreateProgram',U)();attach=gl('glAttachShader',None,U,U);attach(program,vs);attach(program,fs);gl('glLinkProgram',None,U)(program);gl('glUseProgram',None,U)(program)
loc=gl('glGetUniformLocation',I,U,C.c_char_p);locs={k:loc(program,k.encode()) for k in ['model','vp','eye','heat','ground','albedo','heightmap','broken','lightVP','shadowTex']};unim=gl('glUniformMatrix4fv',None,I,I,C.c_ubyte,P);uni1=gl('glUniform1f',None,I,F);unii=gl('glUniform1i',None,I,I);uni3=gl('glUniform3f',None,I,F,F,F)
def mat(k,m):m=np.ascontiguousarray(m.T,dtype=np.float32);unim(locs[k],1,0,m.ctypes.data)
def texunit(pix,unit):
 pix=np.ascontiguousarray(pix);tid=U();gl('glGenTextures',None,I,C.POINTER(U))(1,C.byref(tid));gl('glActiveTexture',None,U)(0x84C0+unit);gl('glBindTexture',None,U,U)(0x0DE1,tid);gl('glTexImage2D',None,U,I,I,I,I,I,U,U,P)(0x0DE1,0,0x8051,pix.shape[1],pix.shape[0],0,0x1907,0x1401,pix.ctypes.data);par=gl('glTexParameteri',None,U,U,I);par(0x0DE1,0x2801,0x2703);par(0x0DE1,0x2800,0x2601);gl('glGenerateMipmap',None,U)(0x0DE1);return tid
texunit(cv2.cvtColor(col,cv2.COLOR_BGR2RGB),0);texunit(np.repeat(np.uint8(height*255)[:,:,None],3,2),1);unii(locs['albedo'],0);unii(locs['heightmap'],1)
bindvao=gl('glBindVertexArray',None,U);bindbuf=gl('glBindBuffer',None,U,U);bufdata=gl('glBufferData',None,U,C.c_ssize_t,P,U);attrib=gl('glVertexAttribPointer',None,U,I,U,C.c_ubyte,I,P);enableattr=gl('glEnableVertexAttribArray',None,U)
def gpu_mesh(v,n,f):
 arr=np.ascontiguousarray(np.hstack([v,n]),np.float32);ix=np.ascontiguousarray(f,np.uint32).ravel();vao=U();gl('glGenVertexArrays',None,I,C.POINTER(U))(1,C.byref(vao));bindvao(vao);bb=(U*2)();gl('glGenBuffers',None,I,C.POINTER(U))(2,bb);bindbuf(0x8892,bb[0]);bufdata(0x8892,arr.nbytes,arr.ctypes.data,0x88E4);attrib(0,3,0x1406,0,24,None);attrib(1,3,0x1406,0,24,P(12));enableattr(0);enableattr(1);bindbuf(0x8893,bb[1]);bufdata(0x8893,ix.nbytes,ix.ctypes.data,0x88E4);return vao,len(ix)
objs=[gpu_mesh(m.vertices,m.vertex_normals,m.faces) for m in [whole,*pieces]];plane=gpu_mesh(np.array([[-100,-.65,-100],[100,-.65,-100],[100,-.65,100],[-100,-.65,100]]),np.tile([0,1,0],(4,1)),[[0,1,2],[0,2,3]])
# Directional shadow map: independent depth pass, PCF sampling in ceramic BRDF.
sv=shader(0x8B31,"#version 330 core\nlayout(location=0) in vec3 position;uniform mat4 model, lightVP;void main(){gl_Position=lightVP*model*vec4(position,1.);}")
sf=shader(0x8B30,"#version 330 core\nvoid main(){}")
shadow_program=gl('glCreateProgram',U)();attach(shadow_program,sv);attach(shadow_program,sf);gl('glLinkProgram',None,U)(shadow_program)
shadow_model=loc(shadow_program,b'model');shadow_vp=loc(shadow_program,b'lightVP');shadow_size=1536
shadow_tex=U();gl('glGenTextures',None,I,C.POINTER(U))(1,C.byref(shadow_tex));gl('glActiveTexture',None,U)(0x84C2);gl('glBindTexture',None,U,U)(0x0DE1,shadow_tex)
gl('glTexImage2D',None,U,I,I,I,I,I,U,U,P)(0x0DE1,0,0x81A6,shadow_size,shadow_size,0,0x1902,0x1406,None)
par=gl('glTexParameteri',None,U,U,I);par(0x0DE1,0x2801,0x2600);par(0x0DE1,0x2800,0x2600);par(0x0DE1,0x2802,0x812F);par(0x0DE1,0x2803,0x812F)
fbo=U();gl('glGenFramebuffers',None,I,C.POINTER(U))(1,C.byref(fbo));bf=gl('glBindFramebuffer',None,U,U);bf(0x8D40,fbo);gl('glFramebufferTexture2D',None,U,U,U,U,I)(0x8D40,0x8D00,0x0DE1,shadow_tex,0);gl('glDrawBuffer',None,U)(0);gl('glReadBuffer',None,U)(0);assert gl('glCheckFramebufferStatus',U,U)(0x8D40)==0x8CD5;bf(0x8D40,0)
gl('glUseProgram',None,U)(program);unii(locs['shadowTex'],2)
use=gl('glUseProgram',None,U);viewport=gl('glViewport',None,I,I,I,I)
def matrix_at(k,m):m=np.ascontiguousarray(m.T,dtype=np.float32);unim(k,1,0,m.ctypes.data)
draw=gl('glDrawElements',None,U,I,U,P);clear=gl('glClear',None,U);clearcolor=gl('glClearColor',None,F,F,F,F);gl('glEnable',None,U)(0x0B71);gl('glViewport',None,I,I,I,I)(0,0,W,H);read=gl('glReadPixels',None,I,I,I,I,U,U,P);image=np.empty((H,W,3),np.uint8)
def norm(a):return a/np.linalg.norm(a)
def look(eye,target):
 f=norm(target-eye);s=norm(np.cross(f,[0,1,0]));u=np.cross(s,f);m=np.eye(4);m[:3,:3]=np.array([s,u,-f]);m[:3,3]=-m[:3,:3]@eye;return m
def perspective(fov):
 z=1/math.tan(math.radians(fov)/2);m=np.zeros((4,4));m[0,0]=z/(W/H);m[1,1]=z;m[2,2]=-1.002;m[2,3]=-.2;m[3,2]=-1;return m
def rot(ax,ay,az):
 x,y,z=map(math.radians,[ax,ay,az]);a=np.array([[1,0,0],[0,math.cos(x),-math.sin(x)],[0,math.sin(x),math.cos(x)]]);b=np.array([[math.cos(y),0,math.sin(y)],[0,1,0],[-math.sin(y),0,math.cos(y)]]);c=np.array([[math.cos(z),-math.sin(z),0],[math.sin(z),math.cos(z),0],[0,0,1]]);return c@b@a
def smooth(x):x=max(0,min(1,x));return x*x*(3-2*x)
axes=rng.uniform(-1,1,(len(pieces),3)); offsets=np.array([norm(s+np.array([0,.05,.01])) for s in seeds])*rng.uniform(.34,.78,(len(pieces),1));
# Artistic environment plate with separated atmospheric layers and emissive bloom.
bg=cv2.imread(str(R/'master-frames/02-matter.webp'));bg=cv2.resize(bg,(W,H));bg=cv2.GaussianBlur(bg,(0,0),24).astype(np.float32)/255.;bg*=.29
Y,X=np.mgrid[0:H,0:W].astype(np.float32);X/=W;Y/=H
vign=np.clip(1.-.85*((X-.55)**2+(Y-.48)**2),.5,1.);bg*=vign[:,:,None]
fog_rng=np.random.default_rng(42);fog=[]
for i in range(3):
 f=cv2.resize(fog_rng.random((10+i*7,18+i*9)).astype(np.float32),(W,H),interpolation=cv2.INTER_CUBIC);fog.append(np.maximum(f-.38,0.)**2)
particles=np.random.default_rng(12).random((100,5));depth=np.empty((H,W),np.float32)
light_eye=np.array([-3.0,4.5,6.25]);ortho=np.eye(4);ortho[0,0]=1/3.2;ortho[1,1]=1/3.2;ortho[2,2]=-2/15.;ortho[2,3]=-1.;lightvp=ortho@look(light_eye,np.zeros(3))
def render(t):
 p=smooth(t/3.6);yaw=math.radians(26+29*smooth(t/D));eye=np.array([math.sin(yaw)*(4.9-.5*smooth(t/D)),1.6+0.15*p,math.cos(yaw)*(4.9-.5*smooth(t/D))]);target=np.array([-.10,-.02,0]);vp=perspective(32)@look(eye,target)
 global_rot=rot(-3+4*p,-9+15*p,1.5);draws=[]
 if t<3.6:
  for i,(vao,count) in enumerate(objs[1:]):
   frac=1-smooth((t-i*.045)/3.08);center=seeds[i];rr=rot(*(axes[i]*frac*65));m=np.eye(4);m[:3,:3]=global_rot@rr;m[:3,3]=global_rot@(center-rr@center+offsets[i]*frac);draws.append((vao,count,m))
 else:
  m=np.eye(4);m[:3,:3]=global_rot;draws.append((objs[0][0],objs[0][1],m))
 bf(0x8D40,fbo);viewport(0,0,shadow_size,shadow_size);use(shadow_program);clear(0x0100);matrix_at(shadow_vp,lightvp)
 for vao,count,m in draws:matrix_at(shadow_model,m);bindvao(vao);draw(4,count,0x1405,None)
 bf(0x8D40,0);viewport(0,0,W,H);use(program);mat('vp',vp);mat('lightVP',lightvp);uni3(locs['eye'],*eye);clearcolor(0,0,0,1);clear(0x4000|0x0100);unii(locs['ground'],0);unii(locs['broken'],int(t<3.6));uni1(locs['heat'],float((1-p)*1.15))
 for vao,count,m in draws:mat('model',m);bindvao(vao);draw(4,count,0x1405,None)
 read(0,0,W,H,0x1907,0x1401,image.ctypes.data);read(0,0,W,H,0x1902,0x1406,depth.ctypes.data)
 rgb=cv2.cvtColor(np.flipud(image),cv2.COLOR_RGB2BGR).astype(np.float32)/255.;mask=(np.flipud(depth)<.999999).astype(np.float32);mask=cv2.GaussianBlur(mask,(3,3),.45)
 env=bg.copy();warm=np.exp(-((X-.76)**2/.15+(Y-.48)**2/.28));env+=warm[:,:,None]*np.array([.008,.022,.045],np.float32)*(1-.55*p)
 for i,f in enumerate(fog):
  layer=np.roll(f,int(t*(9+8*i)),axis=1)*np.exp(-((Y-(.35+i*.21))/.25)**2);env+=layer[:,:,None]*np.array([.032,.04,.055],np.float32)
 result=env*(1-mask[:,:,None])+rgb*mask[:,:,None]
 emiss=np.maximum(rgb[:,:,2]-rgb[:,:,1]*1.35-.13,0)*mask;glow=cv2.GaussianBlur(emiss,(0,0),9);glow2=cv2.GaussianBlur(emiss,(0,0),28);result+=(glow*.23+glow2*.2)[:,:,None]*np.array([.09,.36,1.],np.float32)
 for u,v,sz,phase,speed in particles:
  x=int(((u+t*.018*(speed+.3))%1)*W);y=int(((v-t*.04*(speed+.25))%1)*H);fade=(1-p)*(.25+.75*math.sin(phase*6.28+t*1.4)**2);r=int(1+sz*2);colr=(.10*fade,.38*fade,.95*fade)
  if fade>.05:cv2.line(result,(x,y),(x-2-r,y+3+r),colr,1,cv2.LINE_AA)
 result*=vign[:,:,None];return np.uint8(np.clip(result*255,0,255))
if __name__=='__main__':
 for t in (0.25,1.8,3.6,6.4):cv2.imwrite(str(R/f'material-{t:.2f}.jpg'),render(t),[cv2.IMWRITE_JPEG_QUALITY,96])
 metrics={'renderer':renderer,'brick_vertices':len(whole.vertices),'brick_triangles':len(whole.faces),'watertight_brick':bool(whole.is_watertight),'fragments':len(pieces),'fragment_triangles':int(sum(len(m.faces) for m in pieces)),'watertight_fragments':sum(m.is_watertight for m in pieces),'resolution':[W,H],'fps':FPS,'duration':D,'method':'offline mesh; 1536px directional PCF shadow map; emissive interior fracture surfaces; atmospheric compositing; keyframed movement, no physics solver'};(R/'GEOMETRY-v12.json').write_text(json.dumps(metrics,indent=2));print(metrics,flush=True)
 if '--stills' not in sys.argv:
  p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','20','-g','6','-pix_fmt','yuv420p','-movflags','+faststart','-threads','2',str(A/'ceramic-3d-study.mp4')],stdin=subprocess.PIPE)
  for k in range(D*FPS):p.stdin.write(render(k/FPS).tobytes())
  p.stdin.close();assert p.wait()==0
