"""Persistent count-weighted treemap; independent of the similarity layout."""
from __future__ import annotations
from .i18n import tr

import bisect
import colorsys
import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path

from filelock import FileLock

from .catalog import Catalog
from .progress import PhaseProgress

VERSION = 1


@dataclass
class Node:
    path: str
    label: str
    children: dict = field(default_factory=dict)
    images: list = field(default_factory=list)
    count: int = 0


def current(catalog):
    return (catalog.meta("folder_layout_version") == VERSION and
            catalog.meta("folder_source_revision") == catalog.meta("revision", 0) and
            catalog.meta("folder_roots") == [str(p) for p in catalog.roots()])


def _partition(groups, rectangle):
    """Balanced binary treemap, O(k log k), with longest-side splits."""
    prefix = [0]
    for _, count in groups:
        prefix.append(prefix[-1] + count)
    stack = [(0, len(groups), rectangle)]
    while stack:
        start,end,(x,y,w,h) = stack.pop()
        if end-start == 1:
            yield groups[start][0], (x,y,w,h)
            continue
        total = prefix[end] - prefix[start]
        middle = bisect.bisect_left(prefix, prefix[start] + total/2, start+1, end)
        middle = min(end-1, max(start+1, middle))
        if middle > start+1 and abs(prefix[middle-1]-prefix[start]-total/2) < abs(prefix[middle]-prefix[start]-total/2):
            middle -= 1
        ratio = (prefix[middle] - prefix[start]) / total
        if w >= h:
            left,right = (x,y,w*ratio,h), (x+w*ratio,y,w*(1-ratio),h)
        else:
            left,right = (x,y,w,h*ratio), (x,y+h*ratio,w,h*(1-ratio))
        stack.append((middle,end,right))
        stack.append((start,middle,left))


def _color(path):
    hue = int(hashlib.sha256(path.encode()).hexdigest()[:8],16) / 2**32
    rgb = colorsys.hsv_to_rgb(hue, .48, .78)
    return "#" + "".join(f"{int(v*255):02x}" for v in rgb)


def arrange_folders(catalog, cancel=lambda: False, progress=lambda message: None,
                    metrics=lambda update: None, force=False):
    if not force and current(catalog):
        return 0
    metrics(PhaseProgress("folder_tree", tr('3/4 · Ordnerstruktur gruppieren'), unit=""))
    progress(tr('Ordnerstruktur aus dem gespeicherten Bildkatalog aufbauen …'))
    roots = catalog.roots()
    tree = Node("", tr('Projekt'))
    for root in roots:
        tree.children[str(root)] = Node(str(root), root.name or str(root))
    rows = catalog.db.execute("""SELECT id,path,width,height FROM images WHERE active=1
        AND thumb IS NOT NULL AND width>0 AND height>0 ORDER BY path""").fetchall()
    for i,row in enumerate(rows):
        if i % 1024 == 0 and cancel():
            return 0
        if i % 2048 == 0:
            metrics(PhaseProgress("folder_tree",tr('3/4 · Ordnerstruktur aus dem Katalog lesen'),i,len(rows)))
        path = Path(row["path"])
        root = next((r for r in roots if path.is_relative_to(r)), None)
        if root is None:
            key = str(path.parent)
            node = tree.children.setdefault(key, Node(key, path.parent.name or key))
            parts = ()
        else:
            node = tree.children[str(root)]
            parts = path.parent.relative_to(root).parts
        folder = Path(node.path)
        for part in parts:
            folder = folder / part
            node = node.children.setdefault(part, Node(str(folder), part))
        node.images.append(row)
    stack, nodes = [tree], []
    while stack:
        node = stack.pop()
        nodes.append(node)
        stack.extend(node.children.values())
    for node in reversed(nodes):
        node.count = len(node.images) + sum(c.count for c in node.children.values())
        node.children = {k:c for k,c in node.children.items() if c.count}
    total = tree.count
    side = max(768, math.sqrt(total)*340)
    stack = [(tree, (0.,0.,side*1.25,side*.8), 0)] if total else []
    positions, regions = [], []
    reported = 0
    while stack:
        if cancel():
            return 0
        node,(x,y,w,h),depth = stack.pop()
        label = node.label
        # A chain without branches contributes no grouping information. Collapse
        # it into one breadcrumb instead of shrinking deep paths into nothing.
        while node is not tree and not node.images and len(node.children) == 1:
            child = next(iter(node.children.values()))
            label += " / " + child.label
            node = child
        if node is not tree:
            regions.append((len(regions)+1,node.path,label,depth,x,y,w,h,node.count,_color(node.path)))
            margin = min(16., min(w,h)*.012)
            header = min(40., h*.06)
            x,y,w,h = x+margin,y+header,w-2*margin,h-header-margin
        children = sorted(node.children.values(), key=lambda n:(-n.count,n.path.casefold()))
        groups = [(child,child.count) for child in children]
        if node.images:
            groups.append((None,len(node.images)))
        for child,rect in _partition(groups,(x,y,w,h)):
            if child is not None:
                stack.append((child,rect,depth+1))
                continue
            cx,cy,cw,ch = rect
            count = len(node.images)
            cols = min(count,max(1,math.ceil(math.sqrt(count*cw/ch))))
            lines = math.ceil(count/cols)
            cellw,cellh = cw/cols,ch/lines
            gap = min(cellw,cellh)*.055
            for index,row in enumerate(node.images):
                if len(positions) % 1024 == 0 and cancel():
                    return 0
                factor = min((cellw-2*gap)/row["width"],(cellh-2*gap)/row["height"])
                iw,ih = row["width"]*factor,row["height"]*factor
                px = cx+(index%cols)*cellw+(cellw-iw)/2
                py = cy+(index//cols)*cellh+(cellh-ih)/2
                positions.append((row["id"],px,py,iw,ih))
            if len(positions)-reported>=1024 or len(positions)==total:
                metrics(PhaseProgress("folder_placement", tr('3/4 · Bilder nach Ordnern platzieren'),len(positions),total))
                reported=len(positions)
    if cancel():
        return 0
    metrics(PhaseProgress("saving", tr('4/4 · Ordnerkarte speichern'), unit=""))
    try:
        catalog.db.execute("DELETE FROM folder_positions")
        catalog.db.execute("DELETE FROM folder_bounds")
        catalog.db.execute("DELETE FROM folders")
        catalog.db.execute("DELETE FROM folder_regions")
        catalog.db.executemany("INSERT INTO folder_positions VALUES (?,?,?,?,?)",positions)
        catalog.db.executemany("INSERT INTO folder_bounds VALUES (?,?,?,?,?)",[(i,x,x+w,y,y+h) for i,x,y,w,h in positions])
        catalog.db.executemany("INSERT INTO folders VALUES (?,?,?,?,?,?,?,?,?,?)",regions)
        catalog.db.executemany("INSERT INTO folder_regions VALUES (?,?,?,?,?)",[(i,x,x+w,y,y+h) for i,_,_,_,x,y,w,h,_,_ in regions])
        catalog.set_meta("folder_layout_version",VERSION)
        catalog.set_meta("folder_source_revision",catalog.meta("revision",0))
        catalog.set_meta("folder_roots",[str(p) for p in roots])
        catalog.set_meta("folder_revision",catalog.meta("folder_revision",0)+1)
        catalog.db.commit()
    except Exception:
        catalog.db.rollback()
        raise
    progress(tr('Ordnerkarte gespeichert: {p0:,} Bilder', p0=(total)))
    return len(positions)


def prepare_folder_view(project, cancel=lambda: False, progress=lambda message: None,
                        metrics=lambda update: None):
    with FileLock(str(Path(project)/"import.lock"),timeout=0), Catalog(project) as catalog:
        placed = arrange_folders(catalog,cancel,progress,metrics)
        return {"placed":placed,"cancelled":cancel(),"message":tr('Ordneransicht bereit') if not cancel() else "Abgebrochen."}
