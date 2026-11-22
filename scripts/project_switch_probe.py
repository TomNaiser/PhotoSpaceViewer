"""Real GPU model job, then switch projects and verify exact object reuse."""
import json
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from atlas import desktop

base = Path(".atlas-work/project-switch-ui").resolve()
base.mkdir(parents=True, exist_ok=True)
first, second = base / "project-a", base / "project-b"
calls = []
real_encoder = desktop.SiglipEncoder


def counted_encoder(*args, **kwargs):
    calls.append(1)
    return real_encoder(*args, **kwargs)


desktop.SiglipEncoder = counted_encoder
real_connect = socket.socket.connect


def local_only(sock, address):
    if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1", "localhost"):
        raise AssertionError("Unexpected external network connection during project switch")
    return real_connect(sock, address)


socket.socket.connect = local_only
app = QApplication([])
window = desktop.Window(first)
window.show()
state = {"phase": "first", "constructor_calls": 0}
started = [time.monotonic()]
encoder = [None]
status = [1]


def finish(error=None):
    state["constructor_calls"] = len(calls)
    state["error"] = error
    state["passed"] = not error and len(calls) == 1 and state.get("same_loaded_model", False)
    status[0] = 0 if state["passed"] else 1
    (base / "result.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps(state, indent=2), flush=True)
    QTimer.singleShot(100, window.close)
    QTimer.singleShot(300, app.quit)


def switch():
    if window.busy():
        QTimer.singleShot(50, switch)
        return
    window.load_project(second)
    state["same_after_switch"] = window.encoder_cache[2] is encoder[0]
    state["phase"] = "second"
    started[0] = time.monotonic()
    window.start_job("download")


def completed(payload, error):
    if error:
        finish(error)
        return
    elapsed = time.monotonic() - started[0]
    if state["phase"] == "first":
        state["first_load_seconds"] = elapsed
        encoder[0] = window.encoder_cache[2]
        QTimer.singleShot(100, switch)
    else:
        state["second_ready_seconds"] = elapsed
        state["same_loaded_model"] = state["same_after_switch"] and window.encoder_cache[2] is encoder[0]
        state["second_project_has_weight_copy"] = (second / "models").exists()
        state["button"] = window.download_button.text()
        if state["second_project_has_weight_copy"]:
            finish("Unexpected model copy in second project")
        else:
            finish()


def start():
    started[0] = time.monotonic()
    window.start_job("download")


window.events.finished.connect(completed)
QTimer.singleShot(500, start)
QTimer.singleShot(90_000, lambda: finish("Project switch probe timed out"))
app.exec()
raise SystemExit(status[0])
