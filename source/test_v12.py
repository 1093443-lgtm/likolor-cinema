from pathlib import Path
from playwright.sync_api import sync_playwright
import json,subprocess,hashlib,trimesh
R=Path(__file__).resolve().parents[1]
results={}
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required']);
 for name,size in [('desktop',{'width':1440,'height':900}),('mobile',{'width':393,'height':852})]:
  page=b.new_page(viewport=size,reduced_motion='no-preference',is_mobile=name=='mobile',has_touch=name=='mobile');errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
  page.set_content((R/'index.html').read_text(),wait_until='load',timeout=30000);page.wait_for_function("document.querySelector('#film').readyState>=2",timeout=15000)
  if name=='desktop':page.screenshot(path=str(R/'preview-hero.png'))
  main_states=[]
  for n,t in enumerate([.5,9.3,12.5,19.5]):
   page.locator('#seek').evaluate(f"e=>{{e.value='{round(t/24*1000)}';e.dispatchEvent(new Event('input',{{bubbles:true}}))}}")
   page.wait_for_function(f"Math.abs(document.querySelector('#film').currentTime-{t})<.25 && !document.querySelector('#film').seeking",timeout=5000)
   page.wait_for_timeout(350)
   main_states.append(page.evaluate("()=>({time:document.querySelector('#film').currentTime,phase:document.body.dataset.phase,title:document.querySelector('#title').innerText,width:innerWidth,scrollWidth:document.documentElement.scrollWidth})"))
   page.screenshot(path=str(R/f'preview-main-{name}-{n+1}.png'))
  page.evaluate("document.querySelector('#material-lab').scrollIntoView({behavior:'instant'})");page.wait_for_function("document.querySelector('#labVideo').readyState>=2",timeout=15000);page.wait_for_timeout(200)
  def get():return page.evaluate("""()=>({time:document.querySelector('#labVideo').currentTime,phase:document.querySelector('#labPhase').innerText,seek:document.querySelector('#labSeek').value,width:innerWidth,scrollWidth:document.documentElement.scrollWidth,copyBottom:document.querySelector('.labcopy').getBoundingClientRect().bottom,visualTop:document.querySelector('.labvisual').getBoundingClientRect().top,visualBottom:document.querySelector('.labvisual').getBoundingClientRect().bottom,controlsTop:document.querySelector('.labcontrols').getBoundingClientRect().top})""")
  states=[]
  for n,t in enumerate([.35,2.4,5.8]):
   page.locator('#labSeek').evaluate(f"e=>{{e.value='{round(t/8*1000)}';e.dispatchEvent(new Event('input',{{bubbles:true}}))}}")
   page.wait_for_timeout(350);page.wait_for_function(f"Math.abs(document.querySelector('#labVideo').currentTime-{t})<.2",timeout=5000);states.append(get());page.screenshot(path=str(R/f'preview-lab-{name}-{n+1}.png'))
  page.locator('#labPlay').click();page.wait_for_timeout(600);playing=page.evaluate("!document.querySelector('#labVideo').paused");page.locator('#labPlay').click();paused=page.evaluate("document.querySelector('#labVideo').paused");page.locator('#labMotion').click();off=page.evaluate("({motion:document.querySelector('#material-lab').dataset.motion,videoVisible:document.querySelector('#labVideo').classList.contains('loaded')})");page.locator('#labMotion').click()
  results[name]={'main_states':main_states,'states':states,'playing':playing,'paused':paused,'reduced_motion_toggle':off,'errors':errors};assert not errors,errors;assert playing and paused;assert all(x['width']==x['scrollWidth'] for x in main_states+states);page.close()
 b.close()
for file in ['ceramic-brick.glb','ceramic-fragments.glb']:
 scene=trimesh.load(R/'assets'/file,force='scene');results[file]={'meshes':len(scene.geometry),'watertight':all(m.is_watertight for m in scene.geometry.values()),'triangles':sum(len(m.faces) for m in scene.geometry.values())}
for f in ['vulkany-reference-film.mp4','ceramic-3d-study.mp4','vulkany-integrated-film.mp4']:
 info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,nb_frames','-show_entries','format=duration','-of','json',str(R/'assets'/f)]));subprocess.run(['ffmpeg','-v','error','-i',str(R/'assets'/f),'-f','null','-'],check=True);results[f]={'probe':info,'full_decode_ok':True}
for f in ['catalog.html','media-register.csv','assets/vulkany-reference-film.mp4']:
 old=R.parent/'likolor-cinema-v10'/f;results[f+'_unchanged']=hashlib.sha256((R/f).read_bytes()).digest()==hashlib.sha256(old.read_bytes()).digest()
(R/'TESTS-v12.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps(results,ensure_ascii=False,indent=2))
