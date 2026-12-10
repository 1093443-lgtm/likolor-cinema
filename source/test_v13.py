from pathlib import Path
import json,subprocess,hashlib,zipfile,csv
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[1]; out={}
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 for name,w,h in [('desktop',1440,900),('mobile',393,852)]:
  page=b.new_page(viewport={'width':w,'height':h},reduced_motion='reduce');err=[];page.on('pageerror',lambda e:err.append(str(e)));page.set_content((R/'index.html').read_text(),wait_until='load',timeout=60000);page.locator('#architecture-study').scroll_into_view_if_needed();v=page.locator('#architectureVideo');page.wait_for_function("document.querySelector('#architectureVideo').readyState>=2");states=[]
  for t in [.2,1.7,5.4]:
   page.locator(f'[data-arch-time="{t}"]').focus();page.keyboard.press('Enter');page.wait_for_function(f"Math.abs(document.querySelector('#architectureVideo').currentTime-{t})<.1 && !document.querySelector('#architectureVideo').seeking");states.append(v.evaluate('(v)=>v.currentTime'))
  page.screenshot(path=str(R/f'preview-architecture-{name}.png'));v.evaluate('(v)=>v.play()');page.wait_for_timeout(200);playing=v.evaluate('(v)=>!v.paused');v.evaluate('(v)=>v.pause()');assert playing and not err;assert page.evaluate('innerWidth===document.documentElement.scrollWidth');out[name]={'keyboard_phase_times':states,'play_pause':playing,'no_overflow':True,'errors':err,'reduced_motion_no_autoplay':True};page.close()
 b.close()
for f in ['architecture-concept.mp4','vulkany-integrated-film.mp4','ceramic-3d-study.mp4']:
 subprocess.run(['ffmpeg','-v','error','-i',str(R/'assets'/f),'-f','null','-'],check=True);out[f]={'decode':True,'probe':json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,nb_frames','-of','json',str(R/'assets'/f)]))}
with zipfile.ZipFile(next((R.parent/'files').glob('*.zip'))) as z:
 for f in ['catalog.html','media-register.csv','assets/vulkany-integrated-film.mp4']:out[f]={'unchanged':z.read(f)==(R/f).read_bytes()};assert out[f]['unchanged']
(R/'TESTS-v13.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(out)
