"""Real browser preview of the locally served sandbox, with device emulation."""
from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("mobile", "desktop", "responsive"))
    parser.add_argument("--url", default="http://127.0.0.1:8000/payment-demo")
    args = parser.parse_args()
    try:
        from playwright.sync_api import sync_playwright
        from playwright.sync_api import Error as BrowserError
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=False)
            widths = [(390, 844)] if args.mode == "mobile" else [(1440, 900)]
            if args.mode == "responsive":
                widths = [(320, 720), (360, 800), (375, 812), (390, 844), (414, 896), (430, 932), (1440, 900)]
            for width, height in widths:
                context = browser.new_context(viewport={"width": width, "height": height},
                    is_mobile=width < 768, has_touch=width < 768)
                context.new_page().goto(args.url, wait_until="networkidle")
            while browser.is_connected():
                pages = [page for context in browser.contexts for page in context.pages]
                if not pages:
                    break
                try:
                    pages[0].wait_for_timeout(250)
                except BrowserError:
                    if not browser.is_connected() or not any(context.pages for context in browser.contexts):
                        break
                    raise
            browser.close()
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print(f"Browser emulation unavailable: {exc}")
        print(f"Open {args.url}; developer tools > device emulation > 390 x 844.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
