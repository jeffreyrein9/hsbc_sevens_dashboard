"""Open the Streamlit Cloud app and click the wake-up button if it has gone to sleep.

Free Streamlit Community Cloud apps sleep after ~12 hours with no visitors. A scheduled
GitHub Action runs this every few hours so visitors never see the "Zzzz" page.
"""
import sys

from playwright.sync_api import sync_playwright

APP_URL = sys.argv[1] if len(sys.argv) > 1 else "https://hsbcsevensdashboard-xzxkw8gju6mejgnmk3ebmt.streamlit.app/"

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(APP_URL, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(10_000)
    wake = page.get_by_role("button", name="Yes, get this app back up!")
    if wake.count():
        wake.first.click()
        print("App was asleep: clicked the wake-up button.")
        page.wait_for_timeout(60_000)
    else:
        print("App is awake.")
    browser.close()
