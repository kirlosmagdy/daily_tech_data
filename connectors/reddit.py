from datetime import datetime, timezone
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from connectors.common import cutoff_utc, make_result, save_raw
from pipeline.config import load_config


# Configure a headless Chrome driver that avoids bot detection.
def _get_driver() -> webdriver.Chrome:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    # Hide the webdriver property to bypass Reddit's anti-bot checks
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    })
    return driver


# Scrape posts from a subreddit's "new" listing.
def extract(cfg: dict) -> dict:
    start = time.time()
    src_cfg = cfg["sources"]["reddit"]
    subreddits = src_cfg.get("subreddits", [])
    if not subreddits:
        return make_result("reddit", "ok", [], start, "No subreddits configured.")

    lookback = src_cfg.get("lookback_hours", cfg["project"]["lookback_hours"])
    cutoff = cutoff_utc(lookback)
    scroll_times = int(src_cfg.get("scroll_times", 3))
    scroll_pause = float(src_cfg.get("scroll_pause", 1.5))

    all_items = []
    errors = []
    driver = None

    try:
        driver = _get_driver()
        for sub in subreddits:
            try:
                url = f"https://www.reddit.com/r/{sub}/new/"
                driver.get(url)
                time.sleep(3) # Wait for anti-bot redirect to finish

                for _ in range(scroll_times):
                    driver.execute_script("window.scrollTo(0, document.documentElement.scrollHeight);")
                    time.sleep(scroll_pause)

                # Reddit now uses <shreddit-post> custom elements
                wait = WebDriverWait(driver, 10)
                posts = wait.until(
                    EC.presence_of_all_elements_located((By.TAG_NAME, "shreddit-post"))
                )

                for post in posts:
                    try:
                        title = post.get_attribute("post-title")
                        href = post.get_attribute("permalink")
                        if href.startswith("/"):
                            href = f"https://www.reddit.com{href}"
                            
                        timestamp_attr = post.get_attribute("created-timestamp")
                        if timestamp_attr:
                            # created-timestamp is in seconds, convert to milliseconds
                            pub_dt = datetime.fromtimestamp(int(timestamp_attr), tz=timezone.utc)
                        else:
                            continue

                        if pub_dt < cutoff:
                            continue

                        score = int(post.get_attribute("score") or 0)
                        subreddit = post.get_attribute("subreddit") or sub
                        post_id = post.get_attribute("id") or ""

                        all_items.append({
                            "id": post_id,
                            "title": title,
                            "url": href,
                            "published_at": pub_dt.isoformat(),
                            "score": score,
                            "subreddit": subreddit,
                        })
                    except Exception:
                        continue

            except Exception as exc:
                errors.append(f"r/{sub}: {exc}")
                continue
    except Exception as exc:
        errors.append(f"Driver error: {exc}")
    finally:
        if driver:
            driver.quit()

    status = "ok" if all_items and not errors else ("partial" if all_items else "failed")
    return make_result("reddit", status, all_items, start, "; ".join(errors) if errors else None)


if __name__ == "__main__":
    save_raw(extract(load_config()))