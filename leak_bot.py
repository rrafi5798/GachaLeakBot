import requests
import json
import os
import re
from datetime import datetime, timezone
import gspread
import schedule 
import time     

# ==========================================
# CONFIGURATION & SETTINGS
# ==========================================

# Default settings in case config.json is missing or incomplete
DEFAULTS = {
    "subreddits": ["Genshin_Impact_Leaks", "HonkaiStarRail_leaks"],
    "keywords": ["leak", "kit", "beta", "rerun", "banner", "skin", "new", "update", "patch", "event", "character", "weapon"],
    "post_limit": 15,
    "google_sheet_name": "GachaLeaks",
    "max_api_calls_before_pause": 200,
    "pause_minutes": 5,
    "user_agent": "linux:GachaLeakBot:v1.0 (by u/gachaboy2125)",
    "run_interval_minutes": 30
}

def load_config():
    """Loads config.json, falling back to defaults if missing."""
    if os.path.exists("config.json"):
        with open("config.json", "r") as f:
            user_config = json.load(f)
            # Merge user config over defaults to prevent KeyError crashes
            return {**DEFAULTS, **user_config}
    else:
        print("[ERROR] config.json not found. Using default settings.")
        return DEFAULTS

# Initialize global variables
CONFIG = load_config()
SEEN_FILE = "seen_ids.json"
HEADERS = {"User-Agent": CONFIG["user_agent"]}

# ==========================================
# LOGGING & DEDUPLICATION
# ==========================================

def log_run(record_count, error_count=0):
    """Appends a run summary to run_log.txt for analysis/testing."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] Run Complete. New Records: {record_count} | API Errors: {error_count}\n"
    
    with open("run_log.txt", "a") as f:
        f.write(log_entry)
    print(f"Saved to run_log.txt: {log_entry.strip()}")

def load_seen():
    """Loads the set of previously seen post/comment IDs to prevent duplicates."""
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_seen(seen):
    """Saves the updated set of seen IDs to the local JSON database."""
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen), f)

# ==========================================
# RATE LIMITING
# ==========================================

def check_rate_limit(api_call_count):
    """ Checks if the bot has hit the API limit and pauses execution if necessary. """
    if api_call_count >= CONFIG["max_api_calls_before_pause"]:
        print(f"\n[RATE LIMITER] Hit {api_call_count} API calls. Pausing for {CONFIG['pause_minutes']} minutes...")
        time.sleep(CONFIG["pause_minutes"] * 60) 
        print("Resuming bot...\n")
        return 0
    return api_call_count

# ==========================================
# ARCTIC SHIFT API POSTS+COMMENTS
# ==========================================

def fetch_arctic_shift_posts(subreddit, limit=15):
    """Fetches recent posts from the Arctic Shift API for a specific subreddit."""
    url = "https://arctic-shift.photon-reddit.com/api/posts/search"
    params = {"subreddit": subreddit, "limit": limit, "sort": "desc"}
    
    # Retry up to 3 times if the API times out or fails
    for attempt in range(3):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=15)
            
            # This means the subreddit doesn't exist or is private so we return an empty list.
            if response.status_code == 404:
                print(f"[WARNING] Subreddit r/{subreddit} not found. Skipping...")
                return []
                
            response.raise_for_status()
            return response.json().get("data", [])
            
        except requests.exceptions.RequestException as e:
            if attempt == 2:
                # If it fails on the 3rd try, log the error and return None 
                print(f"[ERROR] Failed to fetch posts for {subreddit}: {e}")
                return None 
            time.sleep(2) # Wait 2 seconds before retrying
    return None

def fetch_arctic_shift_comments(post_id, limit=100):
    """Fetches comments for a specific post, filters them, and returns the top 3."""
    url = "https://arctic-shift.photon-reddit.com/api/comments/search"
    params = {"link_id": post_id, "limit": limit, "sort": "desc"}
    
    for attempt in range(3):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=15)
            response.raise_for_status()
            comments = response.json().get("data", [])
            
            # Filter by keyword FIRST, so we don't accidentally grab 3 irrelevant comments
            relevant = [c for c in comments if is_relevant(c.get("body", ""))]
            
            # Sort the relevant comments by upvote score (highest first)
            relevant.sort(key=lambda x: x.get("score", 0), reverse=True)
            
            # Return only the top 3
            return relevant[:3]
            
        except requests.exceptions.RequestException as e:
            if attempt == 2:
                print(f"[ERROR] Failed to fetch comments for {post_id}: {e}")
                return None 
            time.sleep(2)
    return None

# ==========================================
# FILTERING
# ==========================================

def is_relevant(text: str) -> bool:
    """Checks if a string contains any of the configured keywords."""
    if not text:
        return False
        
    # Use Regex word boundaries so "new" doesn't match "news"
    for kw in CONFIG["keywords"]:
        if re.search(r'\b' + re.escape(kw) + r'\b', text, re.IGNORECASE):
            return True
    return False

# ==========================================
# GOOGLE SHEETS OUTPUT
# ==========================================

def write_to_sheet(records):
    """Writes new records to Google Sheets. Returns True if successful, False otherwise."""
    if not records:
        print("No new records to write.")
        return True 
        
    print(f"Connecting to Google Sheets to write {len(records)} records...")
    
    # Connect to the Sheet
    try:
        gc = gspread.service_account(filename='service_account.json')
        sheet = gc.open(CONFIG["google_sheet_name"]).sheet1
    except Exception as e:
        print(f"\n[WARNING] Could not connect to Google Sheets: {e}")
        return False

    # Overwrite Headers to prevent issues
    try:
        headers = ["type", "id", "subreddit", "title_or_body", "author", "Post Date", "permalink", "score"]
        sheet.update(values=[headers], range_name='A1:H1')
        sheet.format('A1:H1', {
            'textFormat': {'bold': True},
            'backgroundColor': {'red': 0.208, 'green': 0.408, 'blue': 0.329}
        })
    except Exception as e:
        print(f"[WARNING] Could not update headers: {e}")

    # Insert data
    rows_to_insert = []
    for r in records:
        rows_to_insert.append([
            r.get("type"), r.get("id"), r.get("subreddit"),
            r.get("title_or_body"), r.get("author"), r.get("created_utc"),
            r.get("permalink"), r.get("score")
        ])

    try:
        sheet.insert_rows(rows_to_insert, row=2) 
        print("Successfully inserted new rows.")
    except Exception as e:
        print(f"\n[WARNING] Could not insert rows: {e}")
        # If insert fails, return False so we don't mark these as "seen" 
        # and they get retried on the next run.
        return False 

    # Sort the Sheet
    try:
        all_data = sheet.get_all_values()
        last_row = len(all_data)
        if last_row > 1:
            # Sort by Column 6/Post Date in Descending order to keep the newest at the top
            sheet.sort((6, 'des'), range=f'A2:H{last_row}')
            print("Spreadsheet sorted with the newest leaks at the top!")
    except Exception as e:
        print(f"\n[WARNING] Could not sort sheet (Data was inserted successfully): {e}")

    return True

# ==========================================
# MAIN PIPELINE
# ==========================================

def run_pipeline():
    """The main execution loop."""
    print(f"\n--- Starting Bot Run: {datetime.now(timezone.utc).isoformat()} ---")
    
    seen = load_seen()
    new_records = []
    api_call_count = 0
    error_count = 0

    # Loop through all subreddits in config.json
    for sub_name in CONFIG["subreddits"]:
        print(f"Checking r/{sub_name}...")
        
        # Rate limit check before API call
        api_call_count = check_rate_limit(api_call_count)
        
        posts = fetch_arctic_shift_posts(sub_name, limit=CONFIG["post_limit"])
        api_call_count += 1
        
        # If posts is None, it means the API failed after 3 retries
        if posts is None:
            error_count += 1
            continue

        # Loop through the posts
        for post in posts:
            post_id = post.get("id")
            
            # Skip if we've seen this post before or if it's NSFW
            if post_id in seen: continue
            if post.get("over_18"): continue
                
            title = post.get("title", "")
            selftext = post.get("selftext", "")
            
            # Skip if it doesn't match our keywords
            if not is_relevant(title + " " + selftext): continue

            # Convert UNIX timestamp to human-readable string
            created_time = datetime.fromtimestamp(post.get("created_utc", 0), tz=timezone.utc).strftime('%Y-%m-%d %H:%M')
            
            # Build the post record
            record = {
                "type": "post", 
                "id": post_id, 
                "subreddit": sub_name,
                "title_or_body": title, 
                "author": post.get("author", "[deleted]"),
                "created_utc": created_time, 
                "permalink": f"https://reddit.com{post.get('permalink', '')}",
                "score": post.get("score", 0)
            }
            
            # Add to our tracking sets/lists
            seen.add(post_id)
            new_records.append(record)

            # Fetch comments if there are any
            num_comments = post.get("num_comments", 0)
            if num_comments > 0:
                print(f"    -> Fetching comments for post: {post_id}")
                
                # Rate limit check before API call
                api_call_count = check_rate_limit(api_call_count)
                
                comments = fetch_arctic_shift_comments(post_id, limit=100) 
                api_call_count += 1
                
                if comments is None:
                    error_count += 1
                    continue
                
                # Loop through the top 3 comments returned by the fetcher
                for comment in comments:
                    comment_id = comment.get("id")
                    if comment_id in seen: continue

                    c_time = datetime.fromtimestamp(comment.get("created_utc", 0), tz=timezone.utc).strftime('%Y-%m-%d %H:%M')
                    
                    c_record = {
                        "type": "comment", 
                        "id": comment_id, 
                        "subreddit": sub_name,
                        "title_or_body": comment.get("body", "")[:250], # Truncate to 250 chars
                        "author": comment.get("author", "[deleted]"),
                        "created_utc": c_time, 
                        "permalink": f"https://reddit.com{comment.get('permalink', '')}",
                        "score": comment.get("score", 0)
                    }
                    
                    seen.add(comment_id)
                    new_records.append(c_record)

    # Save to Google Sheets and update the deduplication database
    if write_to_sheet(new_records):
        save_seen(seen)
        
    # Log the results
    log_run(len(new_records), error_count)
    print(f"--- Run Complete. Found {len(new_records)} new posts/comments. ---")

# ==========================================
# SCHEDULER EXECUTION
# ==========================================

def safe_run():
    """Wrapper to catch any unexpected crashes so the scheduler never dies."""
    try:
        run_pipeline()
    except Exception as e:
        print(f"[ERROR] Pipeline crashed: {e}")

if __name__ == "__main__":
    interval = CONFIG["run_interval_minutes"]
    print(f"Bot started! Running every {interval} minutes. Press Ctrl+C to stop.")
    
    # Run once immediately on startup
    safe_run()
    
    # Schedule the bot to run indefinitely
    schedule.every(interval).minutes.do(safe_run)
    
    # Keep the main thread alive
    while True:
        schedule.run_pending()
        time.sleep(60)