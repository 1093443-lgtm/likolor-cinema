"""Concept pavilion, actual 3D geometry, offline EGL rasterization. Not a real building."""
from pathlib import Path
import os, ctypes as C, math, sys, subprocess
import numpy as np, cv2, trimesh
R=Path(__file__).resolve().parents[1]; A=R/'assets'; W,H=1280,720
os.environ.setdefault('EGL_PLATFORM','surfaceless');os.environ.setdefault('LP_NUM_THREADS','4')
# Reuse the tested low-level EGL and mesh upload functions without executing material generator.
s=(R/'source/render_material_3d.py').read_text();exec(s[s.index('# EGL setup'):s.index("V='''")]);exec(s[s.index('bindvao='):s.index('objs=')]);exec(s[s.index('def norm('):s.index('def rot(')])
V='''#version 330 core
layout(location=0) in vec3 position;layout(location=1) in vec3 normal;uniform mat4 vp;out vec3 p,n;void main(){p=position;n=normal;gl_Position=vp*vec4(p,1);}'''
FS='''#version 330 core
in vec3 p,n;out vec4 frag;uniform vec3 eye;uniform int kind;uniform float reveal;float h(vec3 q){return fract(sin(dot(q,vec3(127.1,311.7,74.7)))*43758.5453);}void main(){vec3 N=normalize(n),V=normalize(eye-p),L=normalize(vec3(-.6,.9,.45));float d=max(dot(N,L),0.);float grain=h(floor(p*180.));vec3 c; if(kind==0){if(p.y>reveal)discard;float row=floor(p.y/.31);float brick=h(vec3(floor((p.x+mod(row,2.)*.55)/1.1),row,floor(p.z/.55)));c=mix(vec3(.095,.083,.075),vec3(.20,.15,.12),brick)*(.90+.10*grain);c*=.48+.85*d;}else if(kind==1){c=vec3(.15,.16,.15)*(.5+d*.65);}else if(kind==2){float f=pow(1.-abs(dot(N,V)),3.);c=mix(vec3(.065,.085,.09),vec3(.37,.45,.48),f);c+=vec3(.19,.12,.065)*smoothstep(.0,.8,sin(p.x*1.1+p.y*.4))*.45;}else if(kind==3){c=vec3(.12,.115,.105)*(.65+.25*grain);c*=.7+.3*smoothstep(0.,2.,max(abs(p.x)-7.,abs(p.z)-4.));}else{c=vec3(.32,.34,.33)*(.65+.35*d);}float fog=1.-exp(-length(eye-p)*.014);c=mix(c,vec3(.24,.28,.30),fog*.45);frag=vec4(pow(c,vec3(.75)),1.);}'''
program=gl('glCreateProgram',U)();attach=gl('glAttachShader',None,U,U);attach(program,shader(0x8B31,V));attach(program,shader(0x8B30,FS));gl('glLinkProgram',None,U)(program);gl('glUseProgram',None,U)(program);loc=gl('glGetUniformLocation',I,U,C.c_char_p);u={k:loc(program,k.encode()) for k in ['vp','eye','kind','reveal']};unim=gl('glUniformMatrix4fv',None,I,I,C.c_ubyte,P);uni3=gl('glUniform3f',None,I,F,F,F);unii=gl('glUniform1i',None,I,I);uni1=gl('glUniform1f',None,I,F)
# Staggered masonry with real individual units and recessed joints. Openings deliberately omitted from masonry.
groups=[[] for _ in range(5)]
def box(k,center,size):
 m=trimesh.creation.box(extents=size);m.apply_translation(center);groups[k].append(m)
for row in range(16):
 y=.155+row*.31
 for j in range(15):
  x=-7.7+j*1.1+(row%2)*.55
  if -3.4<x<3.4 and row<12:continue
  a=max(-7.93,x-.5375);b=min(7.93,x+.5375)
  if b>a:box(0,[(a+b)/2,y,3.8],[b-a,.284,.46])
 for side in [-1,1]:
  for j in range(8):
   z=-3.6+j*1.05+(row%2)*.52;a=max(-3.55,z-.5125);b=min(3.55,z+.5125)
   if b>a:box(0,[side*7.7,y,(a+b)/2],[.46,.284,b-a])
for row in range(16):
 for j in range(15):
  x=-7.7+j*1.1+(row%2)*.55;a=max(-7.93,x-.5375);b=min(7.93,x+.5375)
  if b>a:box(0,[(a+b)/2,.155+row*.31,-3.8],[b-a,.284,.46])
box(1,[0,5.02,0],[16.4,.36,8.5]);box(1,[0,.06,0],[16.8,.12,8.8]);box(2,[0,1.87,3.56],[6.8,3.72,.10]);
for x in np.linspace(-3.4,3.4,7):box(1,[x,1.87,3.65],[.07,3.74,.16])
for y in [0.12,2.4,3.72]:box(1,[0,y,3.65],[6.85,.075,.16])
box(3,[0,-.17,0],[100,.2,100]);box(4,[0,-.04,5.8],[20,.10,3.7]);
scene=trimesh.Scene();gpu=[]
for k,g in enumerate(groups):
 m=trimesh.util.concatenate(g);m.visual.face_colors=np.tile([[90,64,50,255],[80,85,84,255],[90,115,125,255],[100,95,85,255],[150,150,145,255]][k],(len(m.faces),1));scene.add_geometry(m,node_name=f'material_{k}');gpu.append(gpu_mesh(m.vertices,m.vertex_normals,m.faces))
scene.export(A/'architecture-concept.glb');print('masonry units',len(groups[0]),flush=True)
gl('glEnable',None,U)(0x0B71);gl('glViewport',None,I,I,I,I)(0,0,W,H);draw=gl('glDrawElements',None,U,I,U,P);read=gl('glReadPixels',None,I,I,I,I,U,U,P);im=np.empty((H,W,3),np.uint8)
def frame(t):
 q=min(1,t/5);q=q*q*(3-2*q);eye=np.array([10+5*q,3.2+3*q,10+12*q]);target=np.array([0,2.2,0]);vp=np.ascontiguousarray((perspective(45)@look(eye,target)).T,np.float32);unim(u['vp'],1,0,vp.ctypes.data);uni3(u['eye'],*eye);uni1(u['reveal'],.5+5.0*min(1,t/3));gl('glClearColor',None,F,F,F,F)(.35,.40,.43,1);gl('glClear',None,U)(0x4100)
 for k,(vao,n) in enumerate(gpu):
  if k in [1,2] and t<2.8:continue
  unii(u['kind'],k);bindvao(vao);draw(4,n,0x1405,None)
 read(0,0,W,H,0x1907,0x1401,im.ctypes.data);return np.ascontiguousarray(im[::-1])
if '--preview' in sys.argv:
 cv2.imwrite(str(R/'architecture-preview.jpg'),cv2.cvtColor(frame(5),cv2.COLOR_RGB2BGR));sys.exit()
p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','24','-i','-','-c:v','libx264','-preset','veryfast','-crf','19','-g','6','-pix_fmt','yuv420p','-movflags','+faststart',str(A/'architecture-concept.mp4')],stdin=subprocess.PIPE)
for i in range(144):p.stdin.write(frame(i/24).tobytes())
p.stdin.close();assert p.wait()==0
