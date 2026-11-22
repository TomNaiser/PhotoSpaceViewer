"""Build a source archive and wheel using the normal isolated PEP 517 build."""
import argparse
from pathlib import Path
import subprocess
import sys

from verify_package import verify

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--outdir', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    # `build` intentionally builds the wheel from the sdist, checking that the
    # public source archive contains all files needed to reproduce the wheel.
    subprocess.run([sys.executable, '-m', 'build', '--outdir', str(args.outdir.resolve()), str(ROOT)], check=True)
    verify(args.outdir.resolve())


if __name__ == '__main__':
    main()
