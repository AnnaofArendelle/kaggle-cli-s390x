#!/usr/bin/env python3
"""Credential-free smoke tests for the installed s390x CLI and native dependencies."""
import contextlib
import importlib.metadata
import io
import json
import platform
import subprocess
import sys
from pathlib import Path


def main():
    assert platform.machine() == "s390x", platform.machine()
    assert sys.version_info[:2] == (3, 12), sys.version
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        import kaggle
        import kagglesdk
        import six
        import yaml
        from google.protobuf.struct_pb2 import Struct
        from rpds import HashTrieMap
    assert Path(kaggle.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()), kaggle.__file__
    message = Struct()
    message.update({"architecture": "s390x", "value": 123})
    decoded = Struct.FromString(message.SerializeToString())
    assert decoded["architecture"] == "s390x" and decoded["value"] == 123
    assert yaml.safe_load(yaml.safe_dump({"arch": "s390x"})) == {"arch": "s390x"}
    assert HashTrieMap({"arch": "s390x"})["arch"] == "s390x"
    executable = Path(sys.prefix) / "bin/kaggle"
    version = importlib.metadata.version("kaggle")
    commands = [
        (["--version"], version),
        (["--help"], "kernels"),
        (["auth", "login", "--help"], "--no-launch-browser"),
        (["quota", "--help"], "quota"),
        (["kernels", "push", "--help"], "--accelerator"),
    ]
    checks = ["s390x", "isolated installed package", "Protobuf round trip", "YAML round trip", "rpds native import"]
    for args, expected in commands:
        result = subprocess.run([str(executable), *args], check=True, capture_output=True, text=True, timeout=180)
        if expected not in result.stdout:
            raise AssertionError(f"Unexpected output from kaggle {' '.join(args)}: {result.stdout}")
        checks.append("kaggle " + " ".join(args))
    packages = {item.metadata["Name"]: item.version for item in importlib.metadata.distributions()}
    print(json.dumps({"kaggle_version": version, "checks": checks, "installed_packages": dict(sorted(packages.items()))}, indent=2))


if __name__ == "__main__":
    main()
