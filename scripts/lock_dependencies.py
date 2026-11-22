"""Capture the installed dependency closure for this Windows/CUDA environment."""
from importlib import metadata
from pathlib import Path
import tomllib

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

config = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
pending = list(config["project"]["dependencies"]) + config["project"]["optional-dependencies"]["test"]
locked = {}
while pending:
    requirement = Requirement(pending.pop())
    if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
        continue
    name = canonicalize_name(requirement.name)
    if name in locked:
        continue
    distribution = metadata.distribution(requirement.name)
    locked[name] = distribution.version
    pending.extend(distribution.requires or [])
text = "# Tested Windows / Python 3.11 / NVIDIA CUDA 13.0 environment.\n"
text += "--extra-index-url https://download.pytorch.org/whl/cu130\n"
text += "\n".join(f"{name}=={version}" for name,version in sorted(locked.items())) + "\n"
Path("requirements-lock-cu130.txt").write_text(text, encoding="utf-8")
print(f"Locked {len(locked)} dependencies")
