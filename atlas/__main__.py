from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Bilderatlas · lokaler KI-Bildraum")
    sub = parser.add_subparsers(dest="command")
    gui = sub.add_parser("gui", help="Windows-Oberfläche öffnen")
    gui.add_argument("--project", type=Path)
    setup = sub.add_parser("setup-model", help="KI-Modell einmalig für alle Projekte bereitstellen")
    setup.add_argument("--project", type=Path, help="Optional: vorhandene Projektgewichte übernehmen")
    setup.add_argument("--device", choices=["auto", "cpu"], default="auto")
    index = sub.add_parser("index", help="Fotoordner importieren oder aktualisieren")
    index.add_argument("--project", type=Path, required=True)
    index.add_argument("--source", action="append", type=Path, default=[])
    index.add_argument("--color", action="store_true", help="Farbdemo, ohne KI-Semantik")
    index.add_argument("--device", choices=["auto", "cpu"], default="auto")
    index.add_argument("--rebuild", action="store_true", help="alle Positionen neu anordnen")
    index.add_argument("--batch", type=int, default=32)
    demo = sub.add_parser("demo", help="Synthetische Bilder und eine Farbdemokarte erzeugen")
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
        if args.command == "setup-model":
            if args.project is not None:
                with Catalog(args.project):
                    pass
            encoder = SiglipEncoder(args.project / "models" if args.project else None, download=True, device=args.device,
                progress=lambda s: print(s, flush=True), cancel=stop.is_set)
            print(f"Modell bereit: {encoder.key} · {encoder.device}", flush=True)
            return 0
        if args.command == "demo":
            from .demo import generate
            if not 1 <= args.count <= 100_000:
                raise ValueError("Demogröße muss zwischen 1 und 100.000 liegen.")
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
        print(f"Bilderatlas: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
