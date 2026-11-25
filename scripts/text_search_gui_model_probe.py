"""Run after text_search_model_probe.py: real Qt search, GPU worker and heartbeat."""
import json
import os
from pathlib import Path
import socket
import sys
import time
import faulthandler
faulthandler.dump_traceback_later(40, repeat=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PIL import Image
from atlas import desktop, i18n
from atlas.catalog import Catalog
from atlas.embedding import MODEL_KEY
from atlas.imaging import thumbnail
from atlas.recent_projects import RecentProjects

root=Path('.atlas-work/text-model-probe').resolve()
desktop.RecentProjects=lambda: RecentProjects(root/'recent-projects.ini')
project=root/'project'
os.environ['HF_HUB_OFFLINE']='1'
os.environ['BILDERATLAS_MODEL_CACHE']=str(Path('.atlas-work/text-models').resolve())
with Catalog(project) as c:
    rows=c.db.execute('SELECT id,path FROM images ORDER BY id').fetchall()
    assert len(rows)==9
    (project/'thumbs').mkdir(exist_ok=True)
    for row in rows:
        name=f'thumbs/{row["id"]}.jpg'
        with Image.open(row['path']) as image:
            thumbnail(image,project/name)
        index=row['id']-1
        c.db.execute('UPDATE images SET width=256,height=256,x=?,y=?,thumb=? WHERE id=?',
            ((index%3)*256,(index//3)*256,name,row['id']))
    c.set_meta('model',MODEL_KEY)
    c.refresh_bounds()
    c.bump_revision()
    before=[tuple(row) for row in c.db.execute('SELECT id,vector,x,y FROM images ORDER BY id')]
def offline(*args,**kwargs):
    raise AssertionError('Unexpected external network')
real_connect=socket.socket.connect
def local(sock,address):
    if isinstance(address,tuple) and address[0] not in ('127.0.0.1','::1','localhost'):
        return offline()
    return real_connect(sock,address)
socket.socket.connect=local
desktop.SiglipEncoder=offline
app=QApplication([])
i18n.configure('de')
window=desktop.Window(project)
window.show()
window.search_toggle.click()
gaps=[]
previous=[time.monotonic()]
def heartbeat():
    current=time.monotonic()
    gaps.append(current-previous[0])
    previous[0]=current
timer=QTimer()
timer.timeout.connect(heartbeat)
timer.start(50)
def wait(predicate,timeout=180):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        app.processEvents()
        if predicate():return
        QTest.qWait(20)
    raise AssertionError('Timed out: '+window.status.text())
results=[]
cached=None
for query in ('ein roter Kreis auf weißem Hintergrund','a red circle on a white background'):
    wait(lambda: window.search_dock.search.isEnabled())
    window.search_dock.clear_results()
    window.search_dock.query.setText(query)
    started=time.monotonic()
    window.search_dock.search.click()
    wait(lambda: not window.busy() and window.search_dock.results.count()==9)
    item=window.search_dock.results.item(0)
    assert item.data(Qt.ItemDataRole.UserRole)==1,(query,item.text())
    results.append({'query':query,'seconds':time.monotonic()-started,'first':item.text()})
    if cached is not None:assert window.text_encoder_cache is cached
    cached=window.text_encoder_cache
QTest.qWait(500)
window.grab().save(str(root/'real-gui.png'))
with Catalog(project,readonly=True) as c:
    assert [tuple(row) for row in c.db.execute('SELECT id,vector,x,y FROM images ORDER BY id')]==before
report={'passed':True,'scope':'real Qt, real model, generated shape corpus, DE/EN, offline, image inference forbidden',
    'queries':results,'heartbeat_max_ms':max(gaps)*1000,'device':cached[1].device}
(root/'real-gui.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
faulthandler.cancel_dump_traceback_later()
window.close()
