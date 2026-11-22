"""Validated, per-project controls for projection and free arrangement."""
from .i18n import tr
import math

DEFAULTS = {"neighbors":30,"min_dist":.15,"spread":2.0,"gap":16,"scale":1.0}
PROJECTION_KEYS = ("neighbors","min_dist","spread")


def normalize(values=None):
    result={**DEFAULTS,**(values or {})}
    if set(result)!=set(DEFAULTS):
        raise ValueError(tr('Unbekannte Karteneinstellung'))
    for key,value in result.items():
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError(tr('Ungültiger Wert für {p0}', p0=(key)))
    if int(result["neighbors"])!=result["neighbors"] or not 2<=result["neighbors"]<=200:
        raise ValueError(tr('Die Anzahl der Vergleichsbilder muss zwischen 2 und 200 liegen.'))
    if not 0<=result["min_dist"]<=1 or not .1<=result["spread"]<=10 or result["min_dist"]>result["spread"]:
        raise ValueError(tr('Auflockerung: 0–1; Streuung: 0,1–10. Die Auflockerung darf die Streuung nicht überschreiten.'))
    if int(result["gap"])!=result["gap"] or not 0<=result["gap"]<=128 or not .25<=result["scale"]<=8:
        raise ValueError(tr('Bildabstand muss 0–128 und Kartenmaßstab 0,25–8 sein.'))
    result["neighbors"]=int(result["neighbors"])
    result["gap"]=int(result["gap"])
    return result


def read(catalog):
    return normalize(catalog.meta("layout_settings"))


def projection_changed(before,after):
    return any(before[k]!=after[k] for k in PROJECTION_KEYS)
