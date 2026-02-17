import time
from pathlib import Path
import subprocess

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

# Path to save ig.txt.html in the same folder as this script
PROJECT_DIR = Path(__file__).parent
OUTPUT_FILE = PROJECT_DIR / "ig.txt.html"

INSTAGRAM_URL = "https://www.instagram.com/"

# How often to refresh & re-run IG.py (in seconds)
REFRESH_EVERY_SECONDS = 300  # 5 minutes – change if you want


def create_driver():
    """Create a Firefox driver with a persistent Selenium profile."""
    profile_dir = Path.home() / ".instagram_firefox_profile"
    profile_dir.mkdir(exist_ok=True)

    options = Options()
    options.set_preference("dom.webdriver.enabled", False)
    options.add_argument("--disable-blink-features=AutomationControlled")

    # Use the custom profile where you logged in
    options.set_preference("profile", str(profile_dir))

    service = Service()  # geckodriver service
    driver = webdriver.Firefox(service=service, options=options)
    return driver


def run_ig_analysis():
    """Run bubble_analyzer.py to analyze the latest ig.txt.html."""
    print("🧠 Running bubble_analyzer.py to analyze the latest feed...")
    try:
        result = subprocess.run(
            ["python3", "bubble_analyzer.py"],
            cwd=PROJECT_DIR,
            capture_output=False,
            text=True,
        )
        if result.returncode == 0:
            print("✅ bubble_analyzer.py finished.")
        else:
            print(f"⚠️ bubble_analyzer.py exited with code {result.returncode}")
    except Exception as e:
        print(f"❌ Error running bubble_analyzer.py: {e}")



if __name__ == "__main__":
    driver = create_driver()

    print(f"Opening Instagram at {INSTAGRAM_URL} ...")
    driver.get(INSTAGRAM_URL)

    print("\n🚨 In the Firefox window that opened:")
    print("- If you are not logged in, log into Instagram now.")
    print("- Make sure you see your feed (Home).")
    input("\nWhen your feed is visible, press ENTER here to start auto loop... ")

    try:
        while True:
            print("\n🔄 Refreshing Instagram page…")
            driver.get(INSTAGRAM_URL)

            # wait for posts to load
            time.sleep(10)

            html = driver.page_source
            OUTPUT_FILE.write_text(html, encoding="utf-8")
            print(f"💾 Saved HTML to {OUTPUT_FILE}")

            # 👉 NEW: run IG.py right after saving
            run_ig_analysis()

            print(f"⏳ Waiting {REFRESH_EVERY_SECONDS} seconds before next refresh...")
            time.sleep(REFRESH_EVERY_SECONDS)

    except KeyboardInterrupt:
        print("\n⛔ Stopped by user (Ctrl+C).")

    finally:
        driver.quit()
