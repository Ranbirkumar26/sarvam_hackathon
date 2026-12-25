import sys,subprocess
from playwright.sync_api import sync_playwright as P
ARGS=["--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"]
def page(p):
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=ARGS);g=b.new_page(viewport={"width":1920,"height":1080})
    g.on("pageerror",lambda e:print("ERR",e));g.on("console",lambda m:print("LOG",m.text[:200]) if m.type=="error" and "404" not in m.text else None)
    g.goto("http://127.0.0.1:8200/film/film.html");g.wait_for_function("window.ready",timeout=60000);return g
if sys.argv[1]=='sheet':
    with P() as p:
        g=page(p);n=0
        for t in map(float,sys.argv[3:]):
            g.evaluate(f"seek({t})");g.screenshot(path=f"/tmp/s{n:03}.jpg",type="jpeg",quality=88);n+=1
    subprocess.run(['ffmpeg','-y','-v','error','-start_number','0','-i','/tmp/s%03d.jpg','-frames:v','1','-vf',f'scale=800:-1,tile=3x{-(-n//3)}:padding=6',sys.argv[2]])
else:
    a,b,o=int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
    f=subprocess.Popen(['ffmpeg','-y','-v','error','-f','image2pipe','-c:v','mjpeg','-framerate','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf','17','-preset','veryfast','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',o],stdin=subprocess.PIPE)
    with P() as p:
        g=page(p)
        for n in range(a,b):
            g.evaluate(f"seek({n/30})");f.stdin.write(g.screenshot(type="jpeg",quality=92))
    f.stdin.close();sys.exit(f.wait())
