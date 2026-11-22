"""Check the real model-load UI job for responsiveness and phase feedback."""
import json
import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from atlas.desktop import Window

project = Path(sys.argv[1] if len(sys.argv) > 1 else ".atlas-work/semantic/project")
app = QApplication([])
window = Window(project)
window.show()
messages, beats = [], []
result = {"scope": "actual UI model load using existing local test weights"}
status = [1]
started = [None]
timer = QTimer()
timer.setInterval(50)
timer.timeout.connect(lambda: beats.append(time.monotonic()))
window.events.progress.connect(messages.append)


def finish(payload, error):
    timer.stop()
    result.update(seconds=time.monotonic() - started[0], messages=messages, error=error,
                  heartbeat_max_gap_ms=max([1000*(b-a) for a,b in zip(beats,beats[1:])] or [0]))
    result["ready"] = not error and "Modell bereit" in payload
    result["phase_feedback"] = len(set(messages)) >= 3
    status[0] = 0 if result["ready"] and result["phase_feedback"] else 1
    Path(".atlas-work/model-load-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    QTimer.singleShot(100, window.close)
    QTimer.singleShot(300, app.quit)


def start():
    started[0] = time.monotonic()
    timer.start()
    window.events.finished.connect(finish)
    window.start_job("download")


QTimer.singleShot(500, start)
QTimer.singleShot(60_000, lambda: (print("MODEL LOAD TIMEOUT", flush=True), app.exit(1)))
app.exec()
raise SystemExit(status[0])
