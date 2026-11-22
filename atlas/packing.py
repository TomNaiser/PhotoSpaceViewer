"""Continuous positions with guaranteed collision checks and bounded storage."""
from .i18n import tr
import math
from collections import defaultdict

import numpy as np

SIDE=256.0
GOLDEN_ANGLE=math.pi*(3-math.sqrt(5))


def map_scale(points,gap=16):
    """One uniform scale; sampling keeps global UMAP distances proportional."""
    from scipy.spatial import cKDTree

    points=np.asarray(points,dtype=np.float64)
    if len(points)<2:
        return 1.0
    unique,counts=np.unique(points,axis=0,return_counts=True)
    if len(unique)<2:
        return 1.0
    sample=np.linspace(0,len(unique)-1,min(8192,len(unique)),dtype=int)
    distances,indices=cKDTree(unique).query(unique[sample],k=2)
    d=distances[:,1]
    valid=d>1e-8
    if not valid.any():
        return 1.0
    sizes=.75*(np.sqrt(counts[sample])+np.sqrt(counts[indices[:,1]]))*(SIDE+gap)
    local=float(np.quantile(sizes[valid]/d[valid],.75))
    # Extremely tight islands otherwise turn every overview into tiny dots.
    # Cap only the uniform scale; collision handling still enforces spacing.
    extent=float(np.ptp(unique,axis=0).max())
    overview=4*math.sqrt(len(points))*(SIDE+gap)/extent
    return min(local,overview)


class Placement:
    """Reserve squares so aspect-ratio changes can never introduce overlap.

    Exact target centres are retained when free. Collisions alone use a
    continuous golden-angle search, with shared cursors for dense areas.
    """

    def __init__(self,gap=16):
        self.gap=float(gap)
        self.cell=SIDE+self.gap
        self.rectangles=[]
        self.buckets=defaultdict(list)
        self.cursors={}

    def _cells(self,box):
        x0,y0,x1,y1=box
        for ix in range(math.floor(x0/self.cell),math.floor(x1/self.cell)+1):
            for iy in range(math.floor(y0/self.cell),math.floor(y1/self.cell)+1):
                yield ix,iy

    def _box(self,x,y):
        half=self.gap/2
        return x-half,y-half,x+SIDE+half,y+SIDE+half

    def _free(self,x,y):
        a=self._box(x,y)
        seen=set()
        for cell in self._cells(a):
            for index in self.buckets.get(cell,()):
                if index in seen:
                    continue
                seen.add(index)
                b=self.rectangles[index]
                if a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]:
                    return False
        return True

    def reserve(self,x,y):
        box=self._box(x,y)
        index=len(self.rectangles)
        self.rectangles.append(box)
        for cell in self._cells(box):
            self.buckets[cell].append(index)

    def place(self,target,cancel=lambda:False):
        cx,cy=map(float,target)
        if not math.isfinite(cx) or not math.isfinite(cy):
            raise ValueError(tr('Nicht endliche Projektionskoordinaten'))
        x,y=cx-SIDE/2,cy-SIDE/2
        if self._free(x,y):
            self.reserve(x,y)
            return x,y
        key=(math.floor(cx/self.cell),math.floor(cy/self.cell))
        cursor=self.cursors.setdefault(key,[cx,cy,0])
        attempts=0
        while True:
            if attempts%128==0 and cancel():
                return None
            if attempts and attempts%16==0:
                hint=max((self.cursors.get((key[0]+dx,key[1]+dy),[0,0,0])[2]
                          for dx in (-1,0,1) for dy in (-1,0,1)),default=0)
                # Skip a fully congested inner ring after repeated failures.
                # Without this, many nearby distinct targets each rescan the
                # dense core in tiny radius increments (quadratic behaviour).
                jump=math.ceil((math.sqrt(cursor[2])+1/.60)**2)
                cursor[2]=max(jump,hint)
            cursor[2]+=1
            radius=self.cell*.60*math.sqrt(cursor[2])
            angle=cursor[2]*GOLDEN_ANGLE
            x=cursor[0]+radius*math.cos(angle)-SIDE/2
            y=cursor[1]+radius*math.sin(angle)-SIDE/2
            if self._free(x,y):
                self.reserve(x,y)
                return x,y
            attempts+=1
