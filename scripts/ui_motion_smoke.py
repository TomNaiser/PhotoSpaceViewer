"""Synthetic 100k-map requestAnimationFrame motion probe; not physical screen FPS."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from atlas.desktop import Window

project = Path(sys.argv[1] if len(sys.argv)>1 else ".atlas-work/benchmark-rtree/project")
app = QApplication([])
window = Window(project)
window.show()
started = time.monotonic()
phase = ["load"]
result = {}
status = [1]

def finish(error=None):
    if error:
        result["error"] = error
    result["scope"] = "100k synthetic catalogue; Qt WebEngine rAF callback cadence during scripted pan/zoom; NOT physical screen FPS"
    result["seconds"] = time.monotonic() - started
    result["view"]=window.view_mode
    target={"folders":".atlas-work/folder-motion-result.json","free":".atlas-work/free-motion-result.json"}.get(window.view_mode,".atlas-work/motion-result.json")
    Path(target).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)
    window.close(); app.quit()

def checked(payload):
    value = json.loads(payload) if payload else {}
    if phase[0] == "load" and value.get("ready"):
        phase[0] = "motion"
        window.page.runJavaScript("""(() => {
          window.motionResult=null;
          let tileErrors=0;
          viewer.addHandler('tile-load-failed',()=>{tileErrors++;});
          const home=viewer.viewport.getHomeZoom(), center=viewer.viewport.getCenter(), deltas=[];
          let previous=null;
          function tick(now) {
            if(previous!==null) deltas.push(now-previous); previous=now;
            const t=deltas.length/35;
            viewer.viewport.panTo(new OpenSeadragon.Point(center.x+Math.sin(t)*.04,center.y+Math.cos(t)*.025),true);
            viewer.viewport.zoomTo(home*(1.35+.25*Math.sin(t*.7)),null,true);
            if(deltas.length<240) requestAnimationFrame(tick);
            else {
              const sorted=[...deltas].sort((a,b)=>a-b);
              window.motionResult={frames:deltas.length,raf_fps:1000*deltas.length/deltas.reduce((a,b)=>a+b,0),
                frame_ms_p95:sorted[Math.floor(sorted.length*.95)],frame_ms_max:sorted.at(-1),
                drawer:viewer.drawer.getType(),tile_errors:tileErrors,
                tiles:performance.getEntriesByType('resource').filter(r=>r.name.includes('/tile/')).length};
            }
          }
          requestAnimationFrame(tick);
        })()""")
    elif phase[0] == "motion" and value.get("motion"):
        result.update(value["motion"])
        status[0] = 0 if not result.get("tile_errors") else 1
        finish()
        return
    QTimer.singleShot(250, poll)

def poll():
    if time.monotonic()-started > 60:
        finish("Motion probe timed out")
        return
    window.page.runJavaScript("""(() => JSON.stringify({
      ready:typeof viewer!=='undefined' && !!viewer && viewer.world.getItemCount()>0 && viewer.world.getItemAt(0).getFullyLoaded(),
      motion:window.motionResult
    }))()""", checked)

QTimer.singleShot(1000, poll)
app.exec()
raise SystemExit(status[0])
