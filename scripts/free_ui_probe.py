"""Exercise free layout, expert defaults/refit, keyboard and persistence in Qt."""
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
from atlas.layout_settings import DEFAULTS

project=Path('.atlas-work/semantic/project').resolve()
output=Path('.atlas-work/free-ui');output.mkdir(parents=True,exist_ok=True)
with Catalog(project) as c:
    c.set_meta('view_mode','similarity');c.db.commit()
    original=[tuple(r) for r in c.db.execute('SELECT id,x,y,vector FROM images ORDER BY id')]
    vectors=[tuple(r) for r in c.db.execute('SELECT id,vector FROM images ORDER BY id')]
    initial_generation=c.meta('projection_generation',0)
    test_distance=.35 if c.meta('layout_settings',DEFAULTS)['min_dist']==.25 else .25

def forbidden(*a,**k):
    raise AssertionError('Free view or parameter apply loaded the AI model')
desktop.SiglipEncoder=forbidden
opened=[]
desktop.open_original=lambda path:opened.append(str(path))
app=QApplication([]);app.setQuitOnLastWindowClosed(False)
window=desktop.Window(project);window.show()
started=time.monotonic();state={'phase':'initial'};exit_code=[1]

def finish(error=None):
    state.update(error=error,passed=error is None,seconds=time.monotonic()-started)
    (output/'result.json').write_text(json.dumps(state,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(state,indent=2,ensure_ascii=False),flush=True)
    exit_code[0]=int(error is not None);window.close();app.quit()

def checked(raw):
    global window
    try:
        data=json.loads(raw) if raw else {}
        if time.monotonic()-started>180:
            raise AssertionError('Probe timed out: '+str(state))
        phase=state['phase']
        if data.get('loaded') and not data.get('animating') and not window.busy() and window.apply_expert_button.isEnabled():
            if phase=='initial':
                state['phase']='free';window.view_buttons['free'].click()
            elif phase=='free' and data.get('view')=='free':
                with Catalog(project) as c:
                    assert original==[tuple(r) for r in c.db.execute('SELECT id,x,y,vector FROM images ORDER BY id')]
                state['switch_without_model_or_grid_change']=True
                window.expert_toggle.click()
                assert window.expert_dock.isVisible()
                state['start_center']=data['centerX'];state['phase']='keyboard'
                window.web.setFocus();QTest.keyClick(window.web.focusProxy() or window.web,Qt.Key.Key_Right)
            elif phase=='keyboard' and data['centerX']>state['start_center']+1e-7:
                state['arrow_pan']=True
                window.expert_fields['gap'].setValue(40)
                window.expert_fields['scale'].setValue(1.5)
                state['phase']='spacing';window.apply_expert_button.click()
            elif phase=='spacing':
                with Catalog(project) as c:
                    assert c.meta('layout_settings')['gap']==40
                    assert original==[tuple(r) for r in c.db.execute('SELECT id,x,y,vector FROM images ORDER BY id')]
                state['spacing_preserves_grid_features']=True
                window.defaults_button.click()
                assert {k:f.value() for k,f in window.expert_fields.items()}==DEFAULTS
                state['defaults_button']=True
                # Actual UMAP refit of 180 cached real SigLIP embeddings.
                window.expert_fields['min_dist'].setValue(test_distance)
                state['phase']='refit';window.apply_expert_button.click()
            elif phase=='refit':
                with Catalog(project) as c:
                    assert c.meta('layout_settings')['min_dist']==test_distance
                    assert c.meta('projection_generation')==initial_generation+1
                    assert vectors==[tuple(r) for r in c.db.execute('SELECT id,vector FROM images ORDER BY id')]
                state['umap_refit_uses_cached_features']=True
                window.defaults_button.click();window.apply_expert_button.click();state['phase']='defaults_applied'
            elif phase=='defaults_applied':
                with Catalog(project) as c:
                    assert c.meta('layout_settings')==DEFAULTS
                    state['before_rebuild_generation']=c.meta('projection_generation')
                state['phase']='rebuild';window.start_job('rebuild')
            elif phase=='rebuild':
                with Catalog(project) as c:
                    assert c.meta('projection_generation')==state['before_rebuild_generation']+1
                    assert vectors==[tuple(r) for r in c.db.execute('SELECT id,vector FROM images ORDER BY id')]
                    row=c.db.execute('SELECT * FROM free_positions ORDER BY id LIMIT 1').fetchone()
                    state['saved_revision']=c.meta('free_revision')
                state['rebuild_without_model_or_inference']=True
                window.grab().save(str(output/'overview.png'))
                state['phase']='detail'
                window.page.runJavaScript(f"""(() => {{
                  const p=viewer.viewport.imageToViewportCoordinates(
                    ({row['x']}+128-info.offsetX)*info.nativeScale,
                    ({row['y']}+128-info.offsetY)*info.nativeScale);
                  viewer.viewport.panTo(p,true);
                  viewer.viewport.zoomTo(viewer.viewport.imageToViewportZoom(1),p,true);
                }})()""")
            elif phase=='detail' and data['nativeZoom']>.9:
                state['native_zoom']=data['nativeZoom'];state['drawer']=data['drawer']
                window.grab().save(str(output/'detail.png'))
                state['phase']='opening'
                window.page.runJavaScript("identify(new OpenSeadragon.Point(viewer.container.clientWidth/2,viewer.container.clientHeight/2),'open')")
            elif phase=='opening' and opened:
                state['original_action']=True
                window.close();window=desktop.Window(project);window.show();state['phase']='reopened'
            elif phase=='reopened' and data.get('view')=='free':
                with Catalog(project) as c:
                    assert c.meta('free_revision')==state['saved_revision']
                assert window.encoder_cache is None
                assert {k:f.value() for k,f in window.expert_fields.items()}==DEFAULTS
                state['reopened_without_rebuild_or_model']=True
                finish();return
        QTimer.singleShot(250,poll)
    except Exception as e:
        finish(repr(e))

def poll():
    window.page.runJavaScript("""(() => JSON.stringify({
      view:typeof info!=='undefined' && info?.view,
      loaded:typeof viewer!=='undefined' && !!viewer && viewer.world.getItemCount()>0 && viewer.world.getItemAt(0).getFullyLoaded(),
      centerX:typeof viewer!=='undefined' && viewer?.viewport.getCenter().x,
      nativeZoom:typeof viewer!=='undefined' && !!viewer && viewer.viewport.viewportToImageZoom(viewer.viewport.getZoom()),
      animating:typeof viewer!=='undefined' && viewer?.isAnimating?.(),
      drawer:typeof viewer!=='undefined' && viewer?.drawer?.getType?.()
    }))()""",checked)
QTimer.singleShot(1000,poll)
app.exec();raise SystemExit(exit_code[0])
