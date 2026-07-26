import uuid
from pathlib import Path
from typing import Optional

from tqdm import tqdm

from src.schema.api import PageRecord


def get_last_page_record(tracker_path: Path) -> Optional[PageRecord]:
    last_record = None
    with tracker_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                last_record = PageRecord.model_validate_json(line)
    return last_record


def setup_new_run(args):
    run_id = str(uuid.uuid4())
    run_dir = Path("output") / f"run_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)
    tweets_path = run_dir / "tweets.jsonl"
    tracker_path = run_dir / "tracker.jsonl"
    start_page = 1
    file_mode = "w"
    tqdm.write(f"Running process with ID: {run_id}")

    return run_id, tracker_path, tweets_path, start_page, file_mode, None


def setup_run(args):
    cursor = None
    if args.run_id:
        run_id = args.run_id
        run_dir = Path("output") / f"run_{run_id}"
        if not run_dir.exists():
            raise FileNotFoundError(f"No existing run found for ID: {run_id}")

        tweets_path = run_dir / "tweets.jsonl"
        tracker_path = run_dir / "tracker.jsonl"

        last_record = get_last_page_record(tracker_path)
        if last_record is None or not last_record.has_next_page:
            print("Run already completed, nothing to resume.")
            return

        # params = params.model_copy(update={"cursor": last_record.next_cursor})
        cursor = last_record.next_cursor
        start_page = last_record.page + 1
        file_mode = "a"
        print(f"Resuming run {run_id} from page {start_page}")

        return run_id, tracker_path, tweets_path, start_page, file_mode, cursor
    
    return setup_new_run()