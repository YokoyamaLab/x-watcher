import shutil
import uuid
from argparse import ArgumentParser
from pathlib import Path


def merge_runs(run_dirs: list[Path], delete_after: bool = True) -> Path:
    merged_dir = Path("output") / f"run_{uuid.uuid4()}"
    merged_dir.mkdir(parents=True)

    with (merged_dir / "tweets.jsonl").open("w", encoding="utf-8") as tw:
        for d in run_dirs:
            tw.write((d / "tweets.jsonl").read_text(encoding="utf-8"))

    with (merged_dir / "tracker.jsonl").open("w", encoding="utf-8") as tr:
        for d in run_dirs:
            tr.write((d / "tracker.jsonl").read_text(encoding="utf-8"))

    if delete_after:
        for d in run_dirs:
            shutil.rmtree(d)

    return merged_dir


if __name__ == "__main__":
    parser = ArgumentParser(description="Merge multiple run output directories into one")
    parser.add_argument("run_dirs", nargs="*", metavar="RUN_DIR", help="Paths to run directories to merge")
    parser.add_argument("--all", action="store_true", default=False, help="Merge all runs under the output/ directory")
    parser.add_argument("--keep", action="store_true", default=False, help="Keep original run dirs after merging")
    args = parser.parse_args()

    if args.all:
        dirs = sorted(d for d in Path("output").iterdir() if d.is_dir())
    else:
        dirs = [Path(d) for d in args.run_dirs]

    if not dirs:
        parser.error("Provide run directories or use --all")

    for d in dirs:
        if not d.exists():
            raise FileNotFoundError(f"Run directory not found: {d}")

    merged = merge_runs(dirs, delete_after=not args.keep)
    print(f"Merged {len(dirs)} runs → {merged}")
