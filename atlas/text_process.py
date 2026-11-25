"""Keep optional ML imports isolated from Qt, with cancellable pipe requests."""
import atexit
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

import numpy as np

from .i18n import language, tr
from .progress import PhaseProgress
from .text_search import require_packages, check_cancel, validate_query


class TextEncoderProcess:
    def __init__(self, device='auto', download=False, progress=lambda message: None,
                 cancel=lambda: False, metrics=lambda update: None):
        require_packages()
        check_cancel(cancel)
        self.progress, self.metrics = progress, metrics
        self.messages = queue.Queue()
        environment = os.environ.copy()
        # Source checkouts and installed wheels both resolve the same package.
        package_root = str(Path(__file__).resolve().parent.parent)
        environment['PYTHONPATH'] = package_root + os.pathsep + environment.get('PYTHONPATH', '')
        environment['BILDERATLAS_TEXT_LANGUAGE'] = language()
        environment['HF_HUB_DISABLE_TELEMETRY'] = '1'
        environment['HF_HUB_DISABLE_XET'] = '1'
        executable = Path(sys.executable)
        if os.name == 'nt' and executable.name.lower() == 'pythonw.exe':
            executable = executable.with_name('python.exe')
        self.process = subprocess.Popen([str(executable), '-u', '-m', 'atlas.text_worker'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        self.reader = threading.Thread(target=self.read_output, daemon=True, name='atlas-text-pipe')
        self.reader.start()
        atexit.register(self.close)
        try:
            self.device = self.request({'command':'init','device':device,'download':download}, 'ready', cancel)
        except BaseException:
            self.close()
            raise

    @property
    def alive(self):
        return self.process.poll() is None

    def read_output(self):
        try:
            for line in self.process.stdout:
                self.messages.put(json.loads(line))
        except (OSError, ValueError):
            pass
        finally:
            self.messages.put({'closed': True})

    def request(self, request, result_key, cancel):
        try:
            check_cancel(cancel)
            self.process.stdin.write(json.dumps(request, ensure_ascii=True) + '\n')
            self.process.stdin.flush()
            while True:
                check_cancel(cancel)
                try:
                    message = self.messages.get(timeout=.05)
                except queue.Empty:
                    continue
                if 'error' in message:
                    raise RuntimeError(message['error'])
                if 'closed' in message:
                    raise RuntimeError(tr('Der Textencoder wurde unerwartet beendet. Bitte erneut suchen.'))
                if 'progress' in message:
                    self.progress(message['progress'])
                if 'metrics' in message:
                    self.metrics(PhaseProgress(**message['metrics']))
                if result_key in message:
                    return message[result_key]
        except BaseException:
            self.close()
            raise

    def encode(self, query, cancel=lambda: False):
        query = validate_query(query)
        result = self.request({'command':'encode','query':query}, 'vector', cancel)
        return np.asarray(result, dtype=np.float32)

    def close(self):
        atexit.unregister(self.close)
        if self.alive:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        self.reader.join(timeout=1)
        self.process.stdin.close()
        self.process.stdout.close()
