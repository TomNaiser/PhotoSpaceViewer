"""Actual GUI/pipeline probe for image counts, UMAP progress and saving."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from atlas.catalog import Catalog
from atlas.desktop import Window

project = Path(".atlas-work/progress-ui/project").resolve()
source = Path(".atlas-work/demo/images").resolve()
with Catalog(project) as catalog:
    catalog.add_root(source)
app = QApplication([])
window = Window(project)
from scripts.verification_support import SyntheticEncoder
window.get_encoder = lambda device, download=False: SyntheticEncoder()
window.show()
started = time.monotonic()
events = []
status = [1]
captured = [False]
output = Path(".atlas-work/progress-ui")


def capture(update):
    events.append({"stage": update.stage, "done": update.completed, "total": update.total,
                   "bar": window.progress.value(), "label": window.phase_label.text()})
    if not captured[0] and update.stage == "optimization" and update.completed > 0:
        captured[0] = True
        window.grab().save(str(output / "kartierung.png"))


def finish(payload, error):
    analysis = [event for event in events if event["stage"] == "embedding"]
    optimization = [event for event in events if event["stage"] == "optimization"]
    good = bool(not error and analysis and optimization and
                optimization[-1]["done"] == optimization[-1]["total"] and
                events[-1]["stage"] == "done" and window.progress.value() == 100)
    status[0] = 0 if good else 1
    result = {"passed": good, "seconds": time.monotonic()-started,
              "error": error, "events": events,
              "final_details": window.progress_details.text()}
    (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    QTimer.singleShot(100, window.close)
    QTimer.singleShot(300, app.quit)


window.events.metrics.connect(capture)
window.events.finished.connect(finish)
QTimer.singleShot(500, lambda: window.start_job("rebuild"))
QTimer.singleShot(90_000, lambda: (print("MAPPING PROGRESS TIMEOUT", flush=True), app.exit(1)))
app.exec()
raise SystemExit(status[0])
