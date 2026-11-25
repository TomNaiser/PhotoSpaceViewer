import subprocess
import os
from pathlib import Path
import sys
import threading
import time

import numpy as np
import pytest

from atlas import text_process
from atlas.model_store import ModelLoadCancelled


WORKER = '''import json,sys,time
for line in sys.stdin:
    request=json.loads(line)
    if request['command']=='init':
        print(json.dumps({'metrics':{'stage':'load','label':'load','completed':1,'total':1}}),flush=True)
        print(json.dumps({'progress':'local worker'}),flush=True)
        print(json.dumps({'ready':'cpu'}),flush=True)
    elif request['command']=='encode':
        assert request['query']=='Hund ü'
        print(json.dumps({'vector':[0.125]*768}),flush=True)
'''


def worker_fixture(monkeypatch, program):
    original = subprocess.Popen
    executable = sys.executable
    processes = []
    def start(command, **options):
        assert command[-2:] == ['-m', 'atlas.text_worker']
        assert options['env']['HF_HUB_DISABLE_TELEMETRY'] == '1'
        assert options['env']['BILDERATLAS_TEXT_LANGUAGE'] in ('de','en')
        if os.name == 'nt':
            assert Path(command[0]).name.lower() == 'python.exe'
            assert options['creationflags'] == subprocess.CREATE_NO_WINDOW
        process = original([executable, '-u', '-c', program], **options)
        processes.append(process)
        return process
    monkeypatch.setattr(text_process, 'require_packages', lambda: None)
    monkeypatch.setattr(text_process.subprocess, 'Popen', start)
    return processes


def test_real_pipe_requests_reuse_process_and_close_it(monkeypatch):
    processes = worker_fixture(monkeypatch, WORKER)
    messages, updates = [], []
    encoder = text_process.TextEncoderProcess(progress=messages.append, metrics=updates.append)
    try:
        for _ in range(2):
            features = encoder.encode('Hund ü')
            assert features.shape == (768,) and features.dtype == np.float32
            assert features[0] == .125
        assert len(processes) == 1 and encoder.alive
        assert messages == ['local worker'] and updates[0].completed == 1
    finally:
        encoder.close()
    encoder.close()  # Closing an already stopped session is safe.
    assert not encoder.alive


def test_cancel_stalled_library_load_terminates_worker(monkeypatch):
    processes = worker_fixture(monkeypatch, 'import time; time.sleep(30)')
    stop = threading.Event()
    timer = threading.Timer(.3, stop.set)
    timer.start()
    started = time.monotonic()
    try:
        with pytest.raises(ModelLoadCancelled):
            text_process.TextEncoderProcess(cancel=stop.is_set)
    finally:
        timer.cancel()
    assert time.monotonic()-started < 4
    assert processes[0].poll() is not None


def test_crashed_worker_returns_error_instead_of_hanging(monkeypatch):
    processes = worker_fixture(monkeypatch, 'raise SystemExit(7)')
    with pytest.raises(RuntimeError, match='Textencoder'):
        text_process.TextEncoderProcess()
    assert processes[0].poll() is not None


@pytest.mark.skipif(os.name != 'nt', reason='Windows pythonw launcher')
def test_pythonw_launcher_uses_hidden_console_interpreter_for_pipes(monkeypatch):
    worker_fixture(monkeypatch, WORKER)
    monkeypatch.setattr(sys, 'executable', str(Path(sys.executable).with_name('pythonw.exe')))
    encoder = text_process.TextEncoderProcess()
    encoder.close()
