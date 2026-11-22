"""Actual toolbar switches, zoom, original actions and project reopen."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from atlas import desktop
from atlas.catalog import Catalog

project=Path(".atlas-work/semantic/project").resolve()
output=Path(".atlas-work/folder-ui")
output.mkdir(parents=True,exist_ok=True)
with Catalog(project) as catalog:
    catalog.set_meta("view_mode","similarity");catalog.db.commit()
    before=[tuple(r) for r in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]

def forbidden_encoder(*args,**kwargs):
    raise AssertionError("View switch attempted to load KI")
desktop.SiglipEncoder=forbidden_encoder
opened=[]
desktop.open_original=lambda path:opened.append(str(path))
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
window=desktop.Window(project)
window.show()
state={"phase":"initial"}
started=time.monotonic()
exit_code=[1]
saved_folder_revision=[None]

def finish(error=None):
    state["error"]=error;state["seconds"]=time.monotonic()-started
    state["passed"]=not error
    exit_code[0]=0 if not error else 1
    (output/"result.json").write_text(json.dumps(state,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(state,indent=2,ensure_ascii=False),flush=True)
    with Catalog(project) as catalog:
        catalog.set_meta("view_mode","similarity");catalog.db.commit()
    window.close();app.quit()

def checked(raw):
    global window
    data=json.loads(raw) if raw else {}
    if time.monotonic()-started>90:
        finish("Folder UI probe timed out");return
    if data.get("loaded") and not data.get("animating"):
        phase=state["phase"]
        if phase=="initial" and data.get("view")=="similarity":
            if not state.get("keyboard_commands"):
                state["phase"]="checking_commands"
                window.page.runJavaScript("""(() => {
                  const v=viewer.viewport,c=v.getCenter(),z=v.getZoom();
                  const step=v.deltaPointsFromPixels(new OpenSeadragon.Point(80,0),true).x;
                  handleAtlasKey({key:'ArrowRight',shiftKey:true});
                  const fast=Math.abs(v.getCenter().x-c.x-3*step)<1e-7;
                  handleAtlasKey({key:'+'});const plus=Math.abs(v.getZoom()-z*1.4)<1e-7;
                  handleAtlasKey({key:'-'});const minus=Math.abs(v.getZoom()-z)<1e-7;
                  const input=document.createElement('input');
                  const before=v.getCenter().x;
                  const editing=!handleAtlasKey({key:'ArrowRight',target:input}) && v.getCenter().x===before;
                  handleAtlasKey({key:'Home'});const home=Math.abs(v.getZoom()-v.getHomeZoom())<1e-7;
                  v.zoomTo(z,null,true);v.panTo(c,true);
                  return JSON.stringify({fast,plus,minus,editing,home});
                })()""",checked_commands)
                return
            state["similarity_start_center"]=data["centerX"]
            state["phase"]="similarity_keyboard"
            window.web.setFocus()
            QTest.keyClick(window.web.focusProxy() or window.web,Qt.Key.Key_Right)
        elif phase=="similarity_keyboard" and data.get("centerX",0)>state["similarity_start_center"]+1e-5:
            assert abs(data["centerX"]-state["similarity_start_center"]-data["stepX"])<1e-6
            state["similarity_arrow_pan"]=True
            state["similarity_zoom"]=data["zoom"]
            state["similarity_center"]=data["centerX"]
            state["phase"]="folders"
            window.view_buttons["folders"].click()
        elif phase=="folders" and data.get("view")=="folders" and data.get("labels",0)>0 and not window.busy():
            state["overview"]=data
            window.grab().save(str(output/"overview.png"))
            with Catalog(project) as catalog:
                assert [tuple(r) for r in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]==before
                row=catalog.db.execute("SELECT * FROM folder_positions ORDER BY id LIMIT 1").fetchone()
                saved_folder_revision[0]=catalog.meta("folder_revision")
            state["folder_start_center"]=data["centerX"]
            state["phase"]="folder_keyboard"
            QTest.keyClick(window.web.focusProxy() or window.web,Qt.Key.Key_Right)
        elif phase=="folder_keyboard" and data.get("centerX",0)>state["folder_start_center"]+1e-5:
            assert abs(data["centerX"]-state["folder_start_center"]-data["stepX"])<1e-6
            state["folder_arrow_pan"]=True
            with Catalog(project) as catalog:
                row=catalog.db.execute("SELECT * FROM folder_positions ORDER BY id LIMIT 1").fetchone()
            state["phase"]="detail"
            window.page.runJavaScript(f"""(() => {{
              const p=viewer.viewport.imageToViewportCoordinates(
                ({row['x']}+{row['width']}/2-info.offsetX)*info.nativeScale,
                ({row['y']}+{row['height']}/2-info.offsetY)*info.nativeScale);
              viewer.viewport.panTo(p,true);
              viewer.viewport.zoomTo(viewer.viewport.imageToViewportZoom(1),p,true);
            }})()""")
        elif phase=="detail" and data.get("view")=="folders" and data.get("nativeZoom",0)>.9:
            state["detail"]=data
            window.grab().save(str(output/"detail.png"))
            state["phase"]="opening"
            window.page.runJavaScript("identify(new OpenSeadragon.Point(viewer.container.clientWidth/2,viewer.container.clientHeight/2),'open')")
        elif phase=="opening" and opened:
            state["original_action"]=True
            state["phase"]="similarity"
            window.view_buttons["similarity"].click()
        elif phase=="similarity" and data.get("view")=="similarity":
            assert abs(data["zoom"]-state["similarity_zoom"])<1e-7
            assert abs(data["centerX"]-state["similarity_center"])<1e-7
            state["view_position_restored"]=True
            state["returned_to_similarity"]=True
            state["phase"]="before_reopen"
            window.view_buttons["folders"].click()
        elif phase=="before_reopen" and data.get("view")=="folders" and not window.busy():
            window.close()
            window=desktop.Window(project);window.show()
            state["phase"]="reopened"
        elif phase=="reopened" and data.get("view")=="folders" and data.get("labels",0)>0:
            with Catalog(project) as catalog:
                assert catalog.meta("folder_revision")==saved_folder_revision[0]
                assert [tuple(r) for r in catalog.db.execute("SELECT id,x,y,model,vector FROM images ORDER BY id")]==before
            assert window.encoder_cache is None and not window.busy()
            state["persisted_without_rebuild"]=True
            finish();return
    QTimer.singleShot(250,poll)

def poll():
    window.page.runJavaScript("""(() => JSON.stringify({
      view:typeof info!=='undefined' && info?.view,
      loaded:typeof viewer!=='undefined' && !!viewer && viewer.world.getItemCount()>0 && viewer.world.getItemAt(0).getFullyLoaded(),
      labels:document.querySelectorAll('.folder-label').length,
      drawer:typeof viewer!=='undefined' && viewer?.drawer?.getType?.(),
      nativeZoom:typeof viewer!=='undefined' && !!viewer && viewer.viewport.viewportToImageZoom(viewer.viewport.getZoom()),
      centerX:typeof viewer!=='undefined' && viewer?.viewport.getCenter().x,
      zoom:typeof viewer!=='undefined' && viewer?.viewport.getZoom(),
      stepX:typeof viewer!=='undefined' && !!viewer && viewer.viewport.deltaPointsFromPixels(new OpenSeadragon.Point(80,0),true).x,
      animating:typeof viewer!=='undefined' && viewer?.isAnimating?.(),
      notice:document.getElementById('notice')?.textContent
    }))()""",checked)

def checked_commands(raw):
    commands=json.loads(raw) if raw else {}
    if not commands or not all(commands.values()):
        finish(f"Keyboard commands failed: {commands}")
        return
    state["keyboard_commands"]=commands
    state["phase"]="initial"
    QTimer.singleShot(250,poll)

QTimer.singleShot(1000,poll)
app.exec()
raise SystemExit(exit_code[0])
