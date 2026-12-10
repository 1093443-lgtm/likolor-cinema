from pathlib import Path
import base64,json
root=Path(__file__).resolve().parents[1]
def data(p,mime):return 'data:'+mime+';base64,'+base64.b64encode(p.read_bytes()).decode()
paths=sorted((root/'master-frames').glob('*.webp'))
frames=[data(p,'image/webp') for p in paths]
template=(root/'source/index.template.html').read_text()
stills=[root/'material-0.25.jpg',root/'material-1.80.jpg',root/'material-3.60.jpg']
def build(frames,video,labframes,labvideo):return template.replace('__FRAME0__',frames[0]).replace('__FRAMES__',json.dumps(frames)).replace('__VIDEO__',json.dumps(video)).replace('__LAB_POSTER__',labframes[0]).replace('__LAB_STILLS__',json.dumps(labframes)).replace('__LAB_VIDEO__',json.dumps(labvideo))
html=build(frames,data(root/'assets/vulkany-integrated-film.mp4','video/mp4'),[data(p,'image/jpeg') for p in stills],data(root/'assets/ceramic-3d-study.mp4','video/mp4'))
html=html.replace('__ARCH_POSTER__',data(root/'architecture-preview.jpg','image/jpeg')).replace('__ARCH_VIDEO__',data(root/'assets/architecture-concept.mp4','video/mp4'))
(root/'index.html').write_text(html)
web=build([str(p.relative_to(root)) for p in paths],'assets/vulkany-integrated-film.mp4',[p.name for p in stills],'assets/ceramic-3d-study.mp4')
web=web.replace('__ARCH_POSTER__','architecture-preview.jpg').replace('__ARCH_VIDEO__','assets/architecture-concept.mp4')
(root/'index.web.html').write_text(web)
print('offline bytes',len(html.encode()),'web bytes',len(web.encode()))
