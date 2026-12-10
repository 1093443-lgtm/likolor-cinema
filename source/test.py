from pathlib import Path
from playwright.sync_api import sync_playwright
import json, time, threading, functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
root=Path(__file__).resolve().parents[1]
results={}
server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/index.html"
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required'])
 page=b.new_page(viewport={'width':1440,'height':900},reduced_motion='no-preference');errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
 page.set_content((root/'index.html').read_text(),wait_until='load',timeout=30000);page.wait_for_function("document.querySelector('video').readyState >= 2",timeout=15000)
 page.wait_for_timeout(300);page.screenshot(path=str(root/'preview-hero.png'))
 stages=[]
 for i in range(4):
  page.locator('.card').nth(i).click();page.wait_for_function(f"document.body.dataset.phase === '{i}'");page.wait_for_function(f"Math.abs(document.querySelector('video').currentTime-{i*6+.4})<.15",timeout=10000);page.wait_for_timeout(200)
  stages.append(page.evaluate("({phase:document.body.dataset.phase,time:document.querySelector('video').currentTime,title:document.querySelector('h1').innerText,width:document.documentElement.scrollWidth})"));page.screenshot(path=str(root/f'preview-shot-{i+1}.png'))
 page.locator('.card').first.click();page.wait_for_timeout(300);page.locator('#play').click();page.wait_for_timeout(1100);playing=page.evaluate("({paused:document.querySelector('video').paused,time:document.querySelector('video').currentTime})");page.locator('#play').click();page.wait_for_timeout(200);paused=page.evaluate("document.querySelector('video').paused")
 page.locator('#motion').click();still=page.evaluate("({pressed:document.querySelector('#motion').getAttribute('aria-pressed'),videoVisible:document.querySelector('video').classList.contains('ready')})");page.locator('#motion').click();page.locator('#seek').evaluate("el=>{el.value='530';el.dispatchEvent(new Event('input',{bubbles:true}))}");page.wait_for_timeout(400);slider=page.evaluate("({phase:document.body.dataset.phase,videoTime:document.querySelector('video').currentTime})")
 # check independent physical scroll
 page.evaluate("window.scrollTo(0,document.querySelector('.story').offsetHeight*0.52)");page.wait_for_timeout(500);scroll=page.evaluate("({phase:document.body.dataset.phase,time:document.querySelector('video').currentTime})")
 results={'stages':stages,'playing':playing,'paused':paused,'motionOff':still,'slider':slider,'scroll':scroll,'desktopErrors':errors}
 mob=b.new_page(viewport={'width':393,'height':852},is_mobile=True,has_touch=True,reduced_motion='no-preference');mobile_errors=[];mob.on('pageerror',lambda e:mobile_errors.append(str(e)));mob.set_content((root/'index.html').read_text(),wait_until='load');mob.wait_for_function("document.querySelector('video').readyState>=2");mob.screenshot(path=str(root/'preview-mobile.png'));mob.locator('.card').nth(2).click();mob.wait_for_timeout(400);mob.screenshot(path=str(root/'preview-mobile-material.png'));results['mobile']=mob.evaluate("({viewport:innerWidth,scrollWidth:document.documentElement.scrollWidth,copyBottom:document.querySelector('.copy').getBoundingClientRect().bottom,bottomTop:document.querySelector('.bottom').getBoundingClientRect().top,phase:document.body.dataset.phase})");results['mobileErrors']=mobile_errors
 b.close()
(root/'TESTS-v10.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps(results,ensure_ascii=False,indent=2))
