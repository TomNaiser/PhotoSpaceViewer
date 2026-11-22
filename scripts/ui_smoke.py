r"""Exercise the actual embedded viewer, capture overview/detail, then exit.

Run from repo root: .venv\Scripts\python.exe scripts\ui_smoke.py
This is a UI smoke test, not a claim about sustained screen FPS.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from atlas.catalog import Catalog
from atlas.desktop import Window

project = Path(sys.argv[1] if len(sys.argv) > 1 else ".atlas-work/demo/project").resolve()
output = Path(".atlas-work/ui")
output.mkdir(parents=True, exist_ok=True)
app = QApplication([])
window = Window(project)
window.show()
state = {"started": time.monotonic(), "phase": "overview", "polls": 0}
status = [1]


def finish(error=None):
    if error:
        state["error"] = error
    state["seconds"] = time.monotonic() - state["started"]
    (output / "result.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps(state, indent=2), flush=True)
    window.close()
    app.quit()


def inspect(value):
    if not value:
        QTimer.singleShot(300, poll)
        return
    result = json.loads(value)
    if result.get("error"):
        finish(result["error"])
        return
    if not result.get("loaded") or not result.get("bridge"):
        QTimer.singleShot(300, poll)
        return
    if state["phase"] == "overview":
        window.grab().save(str(output / "overview.png"))
        state["overview"] = result
        with Catalog(project, readonly=True) as catalog:
            row = catalog.db.execute("SELECT id,x,y FROM images WHERE active=1 AND x IS NOT NULL ORDER BY id LIMIT 1").fetchone()
        state["phase"] = "detail"
        # Same map, deep zoom around one picture; no separate detail overlay.
        script = f"""(() => {{
          const center=viewer.viewport.imageToViewportCoordinates(
            ({row['x']}+128-info.offsetX)*info.nativeScale,
            ({row['y']}+96-info.offsetY)*info.nativeScale);
          viewer.viewport.panTo(center,true);
          viewer.viewport.zoomTo(viewer.viewport.imageToViewportZoom(1),center,true);
        }})()"""
        window.page.runJavaScript(script)
        QTimer.singleShot(1500, poll)
    else:
        window.grab().save(str(output / "detail.png"))
        state["detail"] = result
        status[0] = 0
        finish()


def poll():
    state["polls"] += 1
    if time.monotonic() - state["started"] > 75:
        finish("Viewer timeout")
        return
    window.page.runJavaScript("""(() => JSON.stringify({
      viewer: typeof viewer!=='undefined' && !!viewer,
      loaded: typeof viewer!=='undefined' && !!viewer && viewer.world.getItemCount()>0 && viewer.world.getItemAt(0).getFullyLoaded(),
      bridge: typeof bridge!=='undefined' && !!bridge,
      notice: document.getElementById('notice')?.textContent,
      drawer: typeof viewer!=='undefined' && viewer?.drawer?.getType?.(),
      tiles: performance.getEntriesByType('resource').filter(r=>r.name.includes('/tile/')).length,
      mode: document.getElementById('mode')?.textContent
    }))()""", inspect)


QTimer.singleShot(1000, poll)
app.exec()
raise SystemExit(status[0])
