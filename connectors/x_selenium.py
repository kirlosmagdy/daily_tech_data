import json
import os
import time
from datetime import datetime, timezone
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from connectors.common import cutoff_utc, make_result, save_raw
from pipeline.config import load_config, ROOT_DIR

PROFILE_DIR = ROOT_DIR / "x_chrome_profile"

def _get_driver() -> webdriver.Chrome:
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument(f"user-data-dir={PROFILE_DIR}")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    })
    return driver

def _load_cookies(driver: webdriver.Chrome, cookie_path: str) -> bool:
    if not os.path.exists(cookie_path):
        return False
    with open(cookie_path, "r", encoding="utf-8-sig") as f:
        cookies = json.load(f)
    for cookie in cookies:
        if "domain" not in cookie:
            cookie["domain"] = ".x.com"
        driver.add_cookie(cookie)
    return True

# Twitter Snowflake ID decoder to get the exact timestamp without the <time> tag
def _get_tweet_datetime(tweet_id: str) -> datetime | None:
    try:
        timestamp_ms = ((int(tweet_id) >> 22) + 1288834974657)
        return datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc)
    except Exception:
        return None

def extract(cfg: dict) -> dict:
    start = time.time()
    src_cfg = cfg["sources"]["x"]
    queries = src_cfg.get("queries", [])
    if not queries:
        return make_result("x", "ok", [], start, "No queries configured.")

    lookback = src_cfg.get("lookback_hours", cfg["project"]["lookback_hours"])
    cutoff = cutoff_utc(lookback)
    scroll_times = int(src_cfg.get("scroll_times", 3))
    scroll_pause = float(src_cfg.get("scroll_pause", 2.0))
    cookie_path = ROOT_DIR / "x_cookies.json"

    all_items = []
    errors = []
    driver = None

    try:
        driver = _get_driver()
        driver.get("https://x.com/")
        time.sleep(2)
        
        if os.path.exists(cookie_path):
            _load_cookies(driver, str(cookie_path))
            driver.refresh()
            time.sleep(3)

        for query in queries:
            try:
                search_url = f"https://x.com/search?q={query}&src=typed_query&f=live"
                driver.get(search_url)
                time.sleep(5) 

                wait = WebDriverWait(driver, 15)
                try:
                    wait.until(EC.presence_of_element_located((By.TAG_NAME, 'article')))
                except Exception:
                    print(f"Timeout: Could not find tweets for '{query}'.")
                    errors.append(f"Query '{query}': Wait timed out.")
                    continue

                for _ in range(scroll_times):
                    driver.execute_script("window.scrollTo(0, document.documentElement.scrollHeight);")
                    time.sleep(scroll_pause)

                tweets = driver.find_elements(By.TAG_NAME, 'article')
                print(f"Found {len(tweets)} articles for '{query}'")
                
                for tweet in tweets:
                    try:
                        # 1. Extract text
                        text = ""
                        try:
                            text_el = tweet.find_element(By.CSS_SELECTOR, 'div[data-testid="tweetText"]')
                            text = text_el.text.strip()
                        except Exception:
                            try:
                                text_el = tweet.find_element(By.XPATH, './/div[@lang]')
                                text = text_el.text.strip()
                            except Exception:
                                pass
                        
                        if not text:
                            continue

                        # 2. Extract Link and ID
                        links = tweet.find_elements(By.XPATH, './/a[contains(@href, "/status/")]')
                        if not links:
                            continue
                        href = links[0].get_attribute("href")
                        if href.startswith("/"):
                            href = f"https://x.com{href}"
                        
                        tweet_id = href.split("/status/")[-1].split("?")[0]

                        # 3. Get time from Snowflake ID
                        pub_dt = _get_tweet_datetime(tweet_id)
                        if not pub_dt:
                            continue

                        # 4. Check Cutoff
                        if pub_dt < cutoff:
                            continue

                        author = "unknown"
                        try:
                            author_el = tweet.find_element(By.CSS_SELECTOR, 'div[data-testid="User-Name"]')
                            author = author_el.text.split("\n")[0]
                        except Exception:
                            pass

                        all_items.append({
                            "id": tweet_id,
                            "title": text[:100],
                            "text": text,
                            "url": href,
                            "published_at": pub_dt.isoformat(),
                            "author": author,
                            "query": query,
                        })
                    except Exception:
                        continue
            except Exception as exc:
                errors.append(f"Query '{query}': {str(exc)}")
                continue
    except Exception as exc:
        errors.append(f"Driver error: {str(exc)}")
    finally:
        if driver:
            driver.quit()

    status = "ok" if all_items and not errors else ("partial" if all_items else "failed")
    return make_result("x", status, all_items, start, "; ".join(errors) if errors else None)

if __name__ == "__main__":
    save_raw(extract(load_config()))