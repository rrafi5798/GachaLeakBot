# 🕵️ GachaLeak

---

## Overview

GachaLeak is an aggregator bot is an automated data pipeline that collects, filters, and deduplicates public gacha game leaks from Reddit. Because official Reddit API access is heavily restricted, the bot uses the Arctic Shift community archive to fetch posts and comments which means anyone can use it.

The script filters posts by keyword, keeps the top three most upvoted relevant comments per post, and writes the structured data to a Google Sheet. It includes a built-in rate limiter, retrying API calls, and a configurable schedule for hands-off data collection.

![Google Sheets Output](assets/output.png)

---

## System Architecture

The bot runs as a standalone Python script (`leak_bot.py`). It reads settings from `config.json`, queries the Arctic Shift API, and compares incoming data against a local `seen_ids.json` deduplication store.

When new, relevant data is found, it is formatted and written to Google Sheets. The `schedule` library repeats the pipeline every 30 minutes. Run statistics and API errors are logged to `run_log.txt`.

---

## Setup & Dependencies

### Requirements

- Python, local development uses Python 3.10+
- Packages in `requirements.txt`: `requests`, `gspread`, `google-auth`, and `schedule`
- A Google Cloud Platform (GCP) project with the Google Sheets API and Google Drive API enabled (free to create)  
https://developers.google.com/workspace/guides/create-project

   https://support.google.com/googleapi/answer/6158841?hl=en

- A GCP service account with a downloaded `service_account.json` key file (free to create)

### Installation

After cloning the git-repository, enter the project root and do the following steps:

1. Create and activate a virtual environment (WSL):

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. Install the Python packages:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Set up Google Sheets:

   - Create a Google Sheet named `GachaLeaks`
   - Open `service_account.json`, copy the `client_email` address, and share the spreadsheet with that email as an Editor
   - Place `service_account.json` in the project root

### Running the Bot

From the project root with the environment activated:

```bash
python3 leak_bot.py
```

The script runs immediately on startup, then repeats every 30 minutes. Press Ctrl+C to stop it.

To run a fresh test, delete `seen_ids.json` and restart the script. [Optional: or run `reset.py` to clear both the sheet and the deduplication store.]

---

## Modify config.json for your games!

Modify the provided `config.json` in the project root:

| Field | Example |
|---|---|
| subreddits | `["Genshin_Impact_Leaks", "HonkaiStarRail_leaks"]` |
| keywords | `["leak", "kit", "beta", "rerun", "banner", "skin", "new", "update", "patch", "event", "character", "weapon"]` |
| post_limit | `15` |
| google_sheet_name | `GachaLeaks` |
| max_api_calls_before_pause | `200` |
| pause_minutes | `5` |
| run_interval_minutes | `30` |

If `config.json` is missing, the bot falls back to built-in defaults which are the ones seen above. Each run adds rows to the sheet with the columns type, id, subreddit, title_or_body, author, post date, permalink, and score.

---

## Design Decisions

Arctic Shift is used instead of the official Reddit API because it needs no authentication and avoids Reddit's API restrictions. Google Sheets is the output because it is easy to share and review without extra tooling.

Deduplication uses a local JSON file of post and comment IDs, so repeated runs do not create duplicate rows. Settings live in `config.json` so subreddits and keywords can change without editing code. Requests are retried up to three times, and the bot pauses after a set number of API calls to avoid overloading the archive.

---

## Current Limitations

- Arctic Shift is a volunteer-run archive, so data can lag behind live Reddit, however it should have most data updated within 24 hours with posts oftentimes being recorded within minutes.
- Only the top three comments per post are checked
- The deduplication store grows over time because IDs are never pruned/shortened
- The Google Sheet is never trimmed or archived. Each run reads and re-sorts the entire sheet, so run time increases as it gets longer and
- The bot must stay running for the schedule to work, and it has no persistent hosting

---

## Future Improvements

- Move the bot to scheduled hosting so it doesn't depend on a local machine
- Prune old IDs from the deduplication store
- Archive or trim old rows from spreadsheet with user permission
- Add alerts (Discord or email) for high-engagement leaks
- Create a custom web dashboard instead of using Google Sheets for a more customized viewing experience.
