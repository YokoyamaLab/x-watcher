# x-watcher

A CLI tool for scraping tweets from [twitterapi.io](https://twitterapi.io), with pagination, resume support, and credit-aware rate limiting.

## Requirements

- Python 3.13+
- A [twitterapi.io](https://twitterapi.io) API key

## Installation

```bash
uv sync
```

## Configuration

Create a `.env` file in the project root:

```env
API_KEY=your_api_key_here
BASE_URL=https://api.twitterapi.io
```

The API key can also be passed via `--api-key` or set as a system environment variable (`API_KEY`). Priority order: CLI arg > `.env` > system env.

## Modules

### `src.cli.timeline` — Scrape a user's tweet timeline

```bash
python -m src.cli.timeline --user-id <user_id> [options]
```

| Argument | Required | Default | Description |
|---|---|---|---|
| `--user-id` | Yes | — | Twitter user ID to scrape |
| `--api-key` | No | env `API_KEY` | API key (overrides env) |
| `--include-replies` | No | `false` | Include replies in results |
| `--max-pages` | No | unlimited | Stop after N pages (~20 tweets/page) |
| `--until-date` | No | — | Stop when tweets older than `YYYY-MM-DD` are reached |
| `--run-id` | No | — | Resume a previous run by its ID |
| `--ignore-credit-check` | No | `false` | Skip credit checks (for bonus/trial credits) |

**Examples:**

```bash
# Basic scrape
python -m src.cli.timeline --user-id 848614550

# Limit to 5 pages and include replies
python -m src.cli.timeline --user-id 848614550 --max-pages 5 --include-replies

# Scrape until a specific date
python -m src.cli.timeline --user-id 848614550 --until-date 2026-01-01

# Resume an interrupted run
python -m src.cli.timeline --user-id 848614550 --run-id <uuid>
```

---

### `src.cli.search` — Scrape tweets via advanced search

For available query filters and syntax, see [twitter-advanced-search](https://github.com/igorbrigadir/twitter-advanced-search).

```bash
python -m src.cli.search --query <query> [options]
```

| Argument | Required | Default | Description |
|---|---|---|---|
| `--query` | Yes | — | Twitter advanced search query |
| `--query-type` | No | `Latest` | Result ordering: `Latest` or `Top` |
| `--api-key` | No | env `API_KEY` | API key (overrides env) |
| `--run-id` | No | — | Resume a previous run by its ID |

**Examples:**

```bash
# Search for tweets from a user
python -m src.cli.search --query "from:e100ss"

# Search with date range and exclude replies
python -m src.cli.search --query "from:e100ss (-filter:replies OR filter:self_threads)" --query-type Latest

# Get top tweets
python -m src.cli.search --query "python asyncio" --query-type Top
```

## Output

Each run creates a folder under `output/run_<uuid>/` containing two files:

```
output/
  run_<uuid>/
    tweets.jsonl     # one tweet object per line
    tracker.jsonl    # one page record per line
```

### `tweets.jsonl`

Each line is a JSON object representing a single tweet, including full author info, engagement counts, entities, and media.

### `tracker.jsonl`

Each line records the metadata of a fetched page, used for resuming interrupted runs:

```json
{
  "run_id": "...",
  "page": 1,
  "cursor": null,
  "next_cursor": "DAAHCgAB...",
  "has_next_page": true,
  "status": "success",
  "code": 0,
  "msg": "success",
  "tweet_count": 20,
  "fetched_at": "2026-07-15T09:00:00Z"
}
```

## Credit Estimation

twitterapi.io charges **15 credits per tweet** ($0.15 per 1,000 tweets). With `--max-pages`, the estimated cost is printed at the start of each run:

```
Estimated cost: 1500 credits (5 pages * 15 credits/tweet * 20 tweets/page)
```

A warning is shown if the estimate exceeds your available `recharge_credits` balance. Use `--ignore-credit-check` if you have bonus or trial credits that are not reflected in the balance.

**$10 top-up** → 1,000,000 credits → ~66,666 tweets (~3,333 pages).

## Resuming a Run

If a run is interrupted (credit exhaustion, network error, `Ctrl+C`), resume it using the run ID printed at the start or found in the output folder name:

```bash
python -m src.cli.timeline --user-id 848614550 --run-id <uuid>
```

The script reads the last `tracker.jsonl` entry to find the next cursor and appends to the existing output files.
