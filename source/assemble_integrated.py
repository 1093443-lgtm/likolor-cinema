"""24-second director cut with a real geometry insert. Original v10 plate remains unchanged."""
from pathlib import Path
import cv2,subprocess,math,numpy as np
R=Path(__file__).resolve().parents[1];A=R/'assets';W,H,F=1280,720,24
old=cv2.VideoCapture(str(A/'vulkany-reference-film.mp4'));lab=cv2.VideoCapture(str(A/'ceramic-3d-study.mp4'))
p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(F),'-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','19','-g','6','-pix_fmt','yuv420p','-movflags','+faststart','-threads','2',str(A/'vulkany-integrated-film.mp4')],stdin=subprocess.PIPE)
# Insert the full 8-second sequence over original matter/material chapters. Use 1.25s dissolves.
# Retain a true photographic master shot at the end of the material chapter.
def smooth(x):x=max(0,min(1,x));return x*x*(3-2*x)
for i in range(576):
 ok,a=old.read();assert ok, i
 if 180<=i<372:
  ok,b=lab.read();assert ok,i
  t=(i-180)/24;alpha=min(smooth(t/1.2),smooth((8-t)/1.35))
  # Brief optical match: warm light and blur at the cut, not a purported simulated morph.
  a=cv2.addWeighted(a,1-alpha,b,alpha,0)
 p.stdin.write(a.tobytes())
p.stdin.close();assert p.wait()==0;old.release();lab.release()
