import os
import gspread

GOOGLE_SHEET_NAME = "GachaLeaks"
SEEN_FILE = "seen_ids.json"

def reset_everything():
    print("Starting reset process...")

    # Delete the local JSON database
    if os.path.exists(SEEN_FILE):
        os.remove(SEEN_FILE)
        print(f"✅ Deleted local database: {SEEN_FILE}")
    else:
        print(f"⚠️ {SEEN_FILE} not found (already clean).")

    # Clear the Google Sheet
    try:
        gc = gspread.service_account(filename='service_account.json')
        sheet = gc.open(GOOGLE_SHEET_NAME).sheet1
        
        # sheet.clear() wipes all data but keeps the sheet itself intact
        sheet.clear() 
        print("✅ Cleared all data in Google Sheet.")
    except Exception as e:
        print(f"❌ Failed to clear Google Sheet: {e}")

    print("Reset complete! You can now run leak_bot.py for a fresh start.")

if __name__ == "__main__":
    reset_everything()