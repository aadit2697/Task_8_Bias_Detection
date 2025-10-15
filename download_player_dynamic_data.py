# -*- coding: utf-8 -*-
"""
Rebuild all_player_stats_dynamic.csv by scraping the Player Stats table
for years 2023–2025 from cuse.com and concatenating.
"""
from io import StringIO
import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

YEARS = ["2023", "2024", "2025"]
BASE_URL = "https://cuse.com/sports/womens-lacrosse/stats/{year}"

def setup_driver():
    opts = Options()
    # comment out headless if you want to watch the browser
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    # (optional) opts.add_argument("--window-size=1400,1000")
    return webdriver.Chrome(options=opts)

def hide_overlay(driver):
    # Cookie/consent overlay sometimes blocks clicks
    driver.execute_script("""
        const m = document.getElementById('transcend-consent-manager');
        if (m) { m.style.display = 'none'; m.style.zIndex = 0; }
    """)

def click_tab(driver, tab_text, timeout=10):
    # Find the tab header container and click the matching tab button
    WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "div.s-tab-header"))
    )
    buttons = driver.find_elements(By.CSS_SELECTOR, "div.s-tab-header button")
    for b in buttons:
        if tab_text.lower() in b.text.strip().lower():
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", b)
            try:
                b.click()
            except Exception:
                # Fallback if element click intercepted
                driver.execute_script("arguments[0].click();", b)
            time.sleep(1.2)
            return True
    return False

def read_first_matching_table(driver, expected_cols_lower: set):
    # Return first table whose header intersects expected columns
    tables = driver.find_elements(By.TAG_NAME, "table")
    for t in tables:
        html = t.get_attribute("outerHTML")
        try:
            df = pd.read_html(StringIO(html), flavor="lxml")[0]
        except Exception:
            try:
                df = pd.read_html(StringIO(html), flavor="bs4")[0]
            except Exception:
                continue
        cols = {str(c).strip().lower() for c in df.columns}
        if cols & expected_cols_lower:
            return df
    return None

def normalize_player_table(df: pd.DataFrame, year: str) -> pd.DataFrame:
    # Some pages repeat header rows; if first row looks like headers, use it
    if df.iloc[0].astype(str).str.contains("Player", case=False).any():
        df.columns = df.iloc[0]
        df = df.drop(index=0).reset_index(drop=True)

    # Standardize column names
    df.columns = [str(c).strip() for c in df.columns]
    # Ensure Player column exists
    if "Player" not in df.columns:
        # Attempt a case-insensitive rescue
        for c in df.columns:
            if str(c).strip().lower() == "player":
                df = df.rename(columns={c: "Player"})
                break

    # Year tag
    df["Year"] = year

    # Split "gp - gs" when present
    if "gp - gs" in df.columns and "gp" not in df.columns:
        split = df["gp - gs"].astype(str).str.split("-", n=1, expand=True)
        if split.shape[1] == 2:
            df["gp"] = pd.to_numeric(split[0], errors="coerce")
            df["gs"] = pd.to_numeric(split[1], errors="coerce")

    # Drop summary rows
    if "Player" in df.columns:
        df = df[~df["Player"].astype(str).str.strip().isin(["Total", "Opponents"])]

    return df

def scrape_player_stats(driver, year: str) -> pd.DataFrame | None:
    url = BASE_URL.format(year=year)
    driver.get(url)
    WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(1.0)
    hide_overlay(driver)

    # Click the "Player Stats" tab (some years default to it)
    click_tab(driver, "Player Stats")

    # Read table that looks like Player Stats
    expected = {"player", "gp", "g", "a", "pts", "sh", "sog", "gb", "to", "ct", "gp - gs"}
    df = read_first_matching_table(driver, expected_cols_lower=expected)
    if df is None or df.empty:
        return None

    df = normalize_player_table(df, year)

    # Light numeric coercion for common stat columns
    for c in ["gp", "gs", "G", "A", "PTS", "SH", "SOG", "GB", "TO", "CT"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    return df

def main():
    driver = setup_driver()
    all_players = []
    try:
        for y in YEARS:
            print(f"Processing Player Stats for {y}...")
            df = scrape_player_stats(driver, y)  # <-- driver passed explicitly
            if df is not None and len(df):
                all_players.append(df)
                print(f"  ✓ rows: {len(df)}")
            else:
                print(f"  ⚠ No player table found for {y}")
    finally:
        driver.quit()

    if not all_players:
        print("No data collected.")
        return

    out = pd.concat(all_players, ignore_index=True)

    # Save safely (quoting=1 => QUOTE_ALL to avoid Excel date coercion of 3-12, etc.)
    out.to_csv("all_player_stats_dynamic.csv", index=False, quoting=1)
    print("Saved: all_player_stats_dynamic.csv")

if __name__ == "__main__":
    main()
