#!/usr/bin/env python3
"""Build an unmodified upstream wheel and a tested CPython 3.12 s390x wheelhouse."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import venv
from datetime import datetime, timezone
from pathlib import Path


def run(*command, **kwargs):
    print("+", " ".join(map(str, command)), flush=True)
    return subprocess.run(list(map(str, command)), check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    if platform.machine() != "s390x":
        parser.error("Run on native s390x or inside a linux/s390x QEMU container")
    if sys.version_info[:2] != (3, 12):
        parser.error("This bundle currently targets CPython 3.12")
    source, output = args.source.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    smoke = Path(__file__).with_name("smoke_test.py").resolve()
    with tempfile.TemporaryDirectory(prefix="kaggle-s390x-build-") as temporary:
        work = Path(temporary)
        env = {**os.environ, "KAGGLE_CONFIG_DIR": str(work / "no-credentials"), "PYTHONNOUSERSITE": "1"}
        # CI receives no Kaggle credentials; also prevent ambient credentials during native tests.
        for key in list(env):
            if key.startswith("KAGGLE_") and key != "KAGGLE_CONFIG_DIR":
                env.pop(key)
        env.pop("PYTHONPATH", None)
        run(sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-cache-dir", "--wheel-dir", output, source, env=env, cwd=work)
        wheels = list(output.glob("kaggle-*.whl"))
        if len(wheels) != 1:
            raise RuntimeError("Expected exactly one freshly built Kaggle wheel")
        bundle = work / "kaggle-cli-s390x"
        wheelhouse = bundle / "wheels"
        wheelhouse.mkdir(parents=True)
        # Fail visibly if a dependency lacks a compatible binary; do not accidentally package x86 wheels.
        # six is retained for compatibility with the initially tested PyPI 2.2.5 release.
        run(sys.executable, "-m", "pip", "download", "--only-binary=:all:", "--dest", wheelhouse, wheels[0], "six==1.17.0", env=env, cwd=work)
        runtime = work / "runtime"
        venv.create(runtime, with_pip=True)
        python = runtime / "bin/python"
        kaggle = runtime / "bin/kaggle"
        run(python, "-m", "pip", "install", "--no-index", "--find-links", wheelhouse, wheels[0].name.split("-")[0], "six==1.17.0", env=env, cwd=work)
        run(python, "-m", "pip", "check", env=env, cwd=work)
        try:
            result = run(python, smoke, env=env, cwd=work, capture_output=True, text=True)
        except subprocess.CalledProcessError as error:
            print(error.stdout or "", flush=True)
            print(error.stderr or "", file=sys.stderr, flush=True)
            raise
        print(result.stdout, flush=True)
        if result.stderr:
            print(result.stderr, file=sys.stderr, flush=True)
        report = json.loads(result.stdout)
        version = report["kaggle_version"]
        freeze = run(python, "-m", "pip", "freeze", env=env, cwd=work, capture_output=True, text=True).stdout
        (bundle / "requirements.txt").write_text(freeze, encoding="utf-8")
        (bundle / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        shutil.copy2(source / "LICENSE.txt", bundle / "LICENSE.txt")
        for notice in ("NOTICE", "NOTICE.txt"):
            if (source / notice).is_file():
                shutil.copy2(source / notice, bundle / notice)
        (bundle / "INSTALL.md").write_text(
            "# Offline installation on Linux s390x\n\n"
            "Requires CPython 3.12 with venv support and a compatible glibc Linux distribution.\n"
            "Tested on Ubuntu 24.04 linux/s390x; see validation.json and the release manifest.\n\n"
            "From this extracted directory:\n\n```sh\n"
            "python3.12 -m venv .venv\n"
            ".venv/bin/python -m pip install --no-index --find-links wheels -r requirements.txt\n"
            ".venv/bin/kaggle --version\n"
            ".venv/bin/kaggle auth login --no-launch-browser\n```\n\n"
            "No account credentials are included. This is an unofficial upstream snapshot build.\n",
            encoding="utf-8",
        )
        archive = output / f"kaggle-{version}-{args.commit[:12]}-s390x-cp312.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(bundle, arcname=bundle.name)
        manifest = {
            "upstream_repository": "https://github.com/Kaggle/kaggle-cli",
            "upstream_commit": args.commit,
            "upstream_version": version,
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "libc": list(platform.libc_ver()),
            "execution": os.environ.get("BUILD_EXECUTION", "native"),
            "built_at": datetime.now(timezone.utc).isoformat(),
            "source_modified": False,
            "extra_runtime_requirements": ["six==1.17.0"],
            "installed_packages": report["installed_packages"],
            "validation": report["checks"],
            "workflow_run": os.environ.get("BUILD_RUN_URL"),
            "builder_repository_commit": os.environ.get("BUILD_REPOSITORY_SHA"),
        }
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (output / "BUILD-INFO.md").write_text(
            f"# Kaggle CLI {version}: s390x build\n\n"
            f"Unofficial snapshot of [official upstream commit](https://github.com/Kaggle/kaggle-cli/commit/{args.commit}).\n\n"
            f"- Upstream SHA: `{args.commit}`\n- Upstream source changes: none\n"
            f"- Architecture: s390x\n- Python: {platform.python_version()}\n"
            f"- Execution: {manifest['execution']}\n"
            "- Universal CLI wheel plus s390x CPython 3.12 offline dependency bundle\n"
            "- Extra runtime compatibility dependency: six==1.17.0\n"
            "- Verified clean offline installation, dependency consistency, native dependency imports, "
            "Protobuf/YAML operations, CLI version/help, OAuth login help, quota help and kernel submission help.\n"
            "- No authenticated Kaggle API requests or GPU tasks run in CI.\n\n"
            "See manifest.json for dependency versions and build provenance, and SHA256SUMS for asset checksums.\n",
            encoding="utf-8",
        )
        shutil.copy2(source / "LICENSE.txt", output / "LICENSE.txt")
        sums = []
        for path in sorted(output.iterdir()):
            if path.is_file() and path.name != "SHA256SUMS":
                sums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
        (output / "SHA256SUMS").write_text("".join(sums), encoding="utf-8")
        print(f"Built and validated upstream {version} ({args.commit}) on s390x", flush=True)


if __name__ == "__main__":
    main()
