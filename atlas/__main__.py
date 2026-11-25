from __future__ import annotations
from .i18n import tr
from .i18n import initialize

import argparse
import json
import signal
import sys
import threading
from pathlib import Path


def main(argv=None):
    initialize()
    parser = argparse.ArgumentParser(description=tr('PhotoSpaceViewer · lokaler KI-Bildraum'))
    sub = parser.add_subparsers(dest="command")
    gui = sub.add_parser("gui", help=tr('Windows-Oberfläche öffnen'))
    gui.add_argument("--project", type=Path)
    setup = sub.add_parser("setup-model", help=tr('KI-Modell einmalig für alle Projekte bereitstellen'))
    setup.add_argument("--project", type=Path, help=tr('Optional: vorhandene Projektgewichte übernehmen'))
    setup.add_argument("--device", choices=["auto", "cpu"], default="auto")
    text_setup = sub.add_parser("setup-text-model", help=tr('Optionales Textmodell einmalig bereitstellen'))
    text_setup.add_argument("--device", choices=["auto", "cpu"], default="auto")
    search_parser = sub.add_parser("search", help=tr('Gespeicherte Bildmerkmale mit Text durchsuchen'))
    search_parser.add_argument("--project", type=Path, required=True)
    search_parser.add_argument("--query", required=True)
    search_parser.add_argument("--limit", type=int, default=100)
    search_parser.add_argument("--device", choices=["auto", "cpu"], default="auto")
    index = sub.add_parser("index", help=tr('Fotoordner importieren oder aktualisieren'))
    index.add_argument("--project", type=Path, required=True)
    index.add_argument("--source", action="append", type=Path, default=[])
    index.add_argument("--color", action="store_true", help=tr('Farbdemo, ohne KI-Semantik'))
    index.add_argument("--device", choices=["auto", "cpu"], default="auto")
    index.add_argument("--rebuild", action="store_true", help=tr('alle Positionen neu anordnen'))
    index.add_argument("--batch", type=int, default=32)
    demo = sub.add_parser("demo", help=tr('Synthetische Bilder und eine Farbdemokarte erzeugen'))
    demo.add_argument("--directory", type=Path, default=Path(".atlas-work/demo"))
    demo.add_argument("--count", type=int, default=180)
    demo.add_argument("--view", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command in (None, "gui"):
            from .desktop import launch
            return launch(getattr(args, "project", None))
        from .catalog import Catalog, separated
        from .embedding import ColorEncoder, SiglipEncoder, ModelLoadCancelled
        from .pipeline import run
        stop = threading.Event()
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        if args.command in ('setup-text-model', 'search'):
            from .text_search import TextEncoder, search, validate_query
            # Keep JSON search output on stdout and progress on stderr.
            if args.command == 'search':
                validate_query(args.query)
                if not 1 <= args.limit <= 200:
                    raise ValueError(tr('Die Trefferzahl muss zwischen 1 und 200 liegen.'))
            encoder = TextEncoder(download=args.command == 'setup-text-model', device=args.device,
                progress=lambda s: print(s, file=sys.stderr, flush=True), cancel=stop.is_set)
            if args.command == 'search':
                result = search(args.project, encoder, args.query, args.limit, stop.is_set)
                print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "setup-model":
            if args.project is not None:
                with Catalog(args.project):
                    pass
            encoder = SiglipEncoder(args.project / "models" if args.project else None, download=True, device=args.device,
                progress=lambda s: print(s, flush=True), cancel=stop.is_set)
            print(tr('Modell bereit: {p0} · {p1}', p0=(encoder.key), p1=(encoder.device)), flush=True)
            return 0
        if args.command == "demo":
            from .demo import generate
            if not 1 <= args.count <= 100_000:
                raise ValueError(tr('Demogröße muss zwischen 1 und 100.000 liegen.'))
            source = args.directory / "images"
            project = args.directory / "project"
            separated(source, project)
            generate(source, args.count)
            with Catalog(project) as catalog:
                catalog.add_root(source)
            report = run(project, ColorEncoder(), stop.is_set, lambda s: print(s, flush=True))
            print(json.dumps(report, ensure_ascii=False, indent=2))
            if args.view:
                from .desktop import launch
                return launch(project)
        else:
            for source in args.source:
                separated(source, args.project)
            with Catalog(args.project) as catalog:
                for source in args.source:
                    catalog.add_root(source)
            encoder = ColorEncoder() if args.color else SiglipEncoder(args.project / "models", device=args.device,
                progress=lambda s: print(s, flush=True), cancel=stop.is_set)
            report = run(args.project, encoder, stop.is_set, lambda s: print(s, flush=True), args.rebuild, args.batch)
            print(json.dumps(report, ensure_ascii=False, indent=2))
        return 130 if report.get("cancelled") else 0
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        from .embedding import ModelLoadCancelled
        if isinstance(error, ModelLoadCancelled):
            print(str(error), file=sys.stderr)
            return 130
        print(f"PhotoSpaceViewer: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
