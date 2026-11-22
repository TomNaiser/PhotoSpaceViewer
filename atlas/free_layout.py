"""Persistent, continuous similarity layout without image overlaps."""
from .i18n import tr
from pathlib import Path

import numpy as np
from filelock import FileLock

from .catalog import Catalog
from .layout import ensure_projection_points,arrange
from .layout_settings import read,normalize,projection_changed
from .packing import Placement,map_scale
from .progress import PhaseProgress

VERSION=3


def current(catalog):
    settings=read(catalog)
    return (catalog.meta("free_version")==VERSION and
            catalog.meta("free_source_revision")==catalog.meta("revision",0) and
            catalog.meta("free_generation")==catalog.meta("projection_generation",0) and
            catalog.meta("free_parameters")==[settings["gap"],settings["scale"]])


def arrange_free(catalog,cancel=lambda:False,progress=lambda message:None,
                 metrics=lambda update:None,settings=None,force=False):
    settings=normalize(settings) if settings is not None else read(catalog)
    if not force and settings==read(catalog) and current(catalog):
        return 0
    ensure_projection_points(catalog,cancel,progress,metrics)
    if cancel():
        return 0
    rows=catalog.db.execute("""SELECT p.id,p.x,p.y FROM projection_points p JOIN images i ON i.id=p.id
        WHERE i.active=1 AND i.vector IS NOT NULL AND i.model=? ORDER BY p.id""",(catalog.meta("model"),)).fetchall()
    full=(force or catalog.meta("free_version")!=VERSION or
          catalog.meta("free_generation")!=catalog.meta("projection_generation",0) or
          catalog.meta("free_parameters")!=[settings["gap"],settings["scale"]])
    old=[] if full else catalog.db.execute("SELECT id,x,y FROM free_positions ORDER BY id").fetchall()
    placed_ids={row[0] for row in old}
    pending=[row for row in rows if row[0] not in placed_ids]
    if full:
        metrics(PhaseProgress("spacing",tr('UMAP-Abstände für die freie Karte skalieren'),unit=""))
        points=np.array([(r[1],r[2]) for r in rows],dtype=np.float64).reshape(-1,2)
        scale=map_scale(points,settings["gap"])*settings["scale"]
    else:
        scale=catalog.meta("free_scale_factor",1.0)
    placement=Placement(settings["gap"])
    for index,row in enumerate(old):
        if index%1024==0 and cancel():
            return 0
        placement.reserve(row[1],row[2])
    updates=[]
    progress(tr('Bilder frei anordnen und Überlappungen vermeiden …'))
    metrics(PhaseProgress("free_placement",tr('Freie Karte ohne Überlappung platzieren'),0,len(pending)))
    for index,row in enumerate(pending):
        if index%128==0 and cancel():
            return 0
        position=placement.place((row[1]*scale,row[2]*scale),cancel)
        if position is None:
            return 0
        updates.append((row[0],*position))
        if (index+1)%1024==0 or index+1==len(pending):
            metrics(PhaseProgress("free_placement",tr('Freie Karte ohne Überlappung platzieren'),index+1,len(pending)))
    if cancel():
        return 0
    metrics(PhaseProgress("saving",tr('Freie Ähnlichkeitskarte speichern'),unit=""))
    try:
        if full:
            catalog.db.execute("DELETE FROM free_positions")
        catalog.db.executemany("INSERT OR REPLACE INTO free_positions VALUES (?,?,?)",updates)
        catalog.db.execute("DELETE FROM free_bounds")
        catalog.db.execute("""INSERT INTO free_bounds SELECT p.id,
            p.x+(256-256.0*i.width/max(i.width,i.height))/2,
            p.x+(256+256.0*i.width/max(i.width,i.height))/2,
            p.y+(256-256.0*i.height/max(i.width,i.height))/2,
            p.y+(256+256.0*i.height/max(i.width,i.height))/2
            FROM free_positions p JOIN images i ON i.id=p.id WHERE i.active=1 AND i.width>0 AND i.height>0""")
        catalog.set_meta("layout_settings",settings)
        catalog.set_meta("free_version",VERSION)
        catalog.set_meta("free_parameters",[settings["gap"],settings["scale"]])
        catalog.set_meta("free_scale_factor",scale)
        catalog.set_meta("free_generation",catalog.meta("projection_generation",0))
        catalog.set_meta("free_source_revision",catalog.meta("revision",0))
        catalog.set_meta("free_revision",catalog.meta("free_revision",0)+1)
        catalog.db.commit()
    except Exception:
        catalog.db.rollback()
        raise
    return len(updates)


def prepare_free_view(project,cancel=lambda:False,progress=lambda message:None,
                      metrics=lambda update:None,settings=None,rebuild=False):
    with FileLock(str(Path(project)/"import.lock"),timeout=0), Catalog(project) as catalog:
        old=read(catalog)
        requested=normalize(settings) if settings is not None else old
        refit=rebuild or projection_changed(old,requested)
        if refit:
            old_revision=catalog.meta("revision",0)
            folder_current=catalog.meta("folder_source_revision")==old_revision
            progress(tr('Karte aus gespeicherten Bildmerkmalen neu berechnen …'))
            arrange(catalog,cancel,progress,rebuild=True,metrics=metrics,settings=requested)
            if folder_current:
                catalog.set_meta("folder_source_revision",catalog.meta("revision",0))
                catalog.db.commit()
        if cancel():
            return {"cancelled":True}
        arranged=arrange_free(catalog,cancel,progress,metrics,settings=requested)
        return {"cancelled":cancel(),"placed":arranged,"refit":refit,
                "message":"Abgebrochen." if cancel() else (
                    tr('Ähnlichkeitskarten aus gespeicherten Merkmalen neu angeordnet') if refit else
                    tr('Ähnlichkeitskarte gespeichert'))}
