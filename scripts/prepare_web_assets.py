"""Prepare the ignored browser dependency cache for source/editable runs."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build_support import prepare_web_assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='Only use previously verified downloads')
    parser.add_argument('--cache', type=Path)
    args = parser.parse_args()
    prepare_web_assets(ROOT / '.atlas-work' / 'web-assets', cache=args.cache,
                       offline=True if args.offline else None)
    print('Browser dependencies ready; application runtime remains offline.')


if __name__ == '__main__':
    main()
