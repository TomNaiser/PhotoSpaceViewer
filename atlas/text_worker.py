"""Private JSON-line worker. Never imports Qt or opens a network service."""
import contextlib
from dataclasses import asdict
import json
import os
import sys


def emit(message):
    sys.__stdout__.write(json.dumps(message, ensure_ascii=True) + '\n')
    sys.__stdout__.flush()


def main():
    from . import i18n
    i18n.configure(os.environ.get('BILDERATLAS_TEXT_LANGUAGE', 'de'))
    from .text_search import TextEncoder
    encoder = None
    for line in sys.stdin:
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                if request['command'] == 'close':
                    return
                if request['command'] == 'init':
                    encoder = TextEncoder(device=request['device'], download=request['download'],
                        progress=lambda message: emit({'progress': message}),
                        metrics=lambda update: emit({'metrics': asdict(update)}))
                    emit({'ready': encoder.device})
                elif request['command'] == 'encode' and encoder is not None:
                    emit({'vector': encoder.encode(request['query']).tolist()})
                else:
                    raise ValueError('Invalid text worker command')
        except Exception as error:
            emit({'error': str(error)})


if __name__ == '__main__':
    main()
