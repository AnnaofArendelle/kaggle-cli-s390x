#!/usr/bin/env python3
"""Download and safely extract one immutable official upstream commit."""
import argparse
import re
import shutil
import tarfile
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("commit must be a full lowercase SHA")
    if args.source.exists():
        parser.error("source directory must not already exist")
    args.output.mkdir(parents=True, exist_ok=True)
    archive = args.output / f"kaggle-upstream-{args.commit}.tar.gz"
    url = f"https://codeload.github.com/Kaggle/kaggle-cli/tar.gz/{args.commit}"
    with urllib.request.urlopen(url, timeout=120) as response, archive.open("wb") as stream:
        shutil.copyfileobj(response, stream)
    # Python 3.12 data filtering rejects dangerous paths/links in archives.
    with tarfile.open(archive) as tar:
        root = f"kaggle-cli-{args.commit}"
        for member in tar.getmembers():
            if member.name != root and not member.name.startswith(root + "/"):
                raise ValueError("Unexpected archive root")
        parent = args.source.parent
        parent.mkdir(parents=True, exist_ok=True)
        extracted = parent / root
        if extracted.exists():
            raise ValueError("Extraction directory already exists")
        tar.extractall(parent, filter="data")
    if extracted.resolve() != (parent / root).resolve() or args.source.exists():
        raise ValueError("Unexpected extraction destination")
    extracted.rename(args.source)
    print(f"Fetched official upstream {args.commit}")


if __name__ == "__main__":
    main()
