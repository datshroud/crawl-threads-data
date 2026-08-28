# 0_check_profiles.py - kiem tra account Threads nao con song truoc khi crawl
# Chay: python -X utf8 0_check_profiles.py
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

POST_SEL = 'div[data-pressable-container="true"]'
CHROME_ARGS = ["--disable-features=TranslateUI",
               "--disable-blink-features=AutomationControlled"]

# Them/bot ung vien o day roi chay lai
CANDIDATES = [
    "homnaysonkdaxemthoisuchua",   # da xac nhan co that - dang ban tin thoi su hang ngay
    "vnexpress", "vnexpress.net", "vnexpress.official",
    "tuoitre", "tuoitreonline", "baotuoitre",
    "thanhnien", "baothanhnien",
    "baomoi", "vietnamnet", "vietnamnet.vn",
    "zingnews", "znews.vn", "kenh14", "kenh14official",
    "dantri", "dantri.com.vn", "vtv24", "vtvdigital", "vtcnews",
    "nhandan", "laodong", "tienphong", "cafef.vn", "vneconomy",
]

DEAD_MARK = ["Không tìm thấy", "isn't available", "Sorry, this page",
             "Trang này hiện không khả dụng", "Page not found"]


def is_logged_in(ctx):
    return any(c["name"] == "sessionid" and c["value"] for c in ctx.cookies())


with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        "auth/profile", headless=False, locale="vi-VN",
        viewport={"width": 1280, "height": 900}, args=CHROME_ARGS,
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()

    if not is_logged_in(ctx):
        ctx.close()
        raise SystemExit("!! CHUA DANG NHAP -> chay 'python -X utf8 1_login.py' truoc")

    alive = []
    for u in CANDIDATES:
        try:
            page.goto(f"https://www.threads.com/@{u}", timeout=30000,
                      wait_until="domcontentloaded")
            page.wait_for_timeout(3500)
            body = page.inner_text("body")[:600]
            n = len(page.query_selector_all(POST_SEL))
            if any(m in body for m in DEAD_MARK) or n == 0:
                print(f"  x CHET          @{u}")
            else:
                print(f"  v OK  {n:3d} post  @{u}")
                alive.append(u)
        except Exception as e:
            print(f"  x LOI  {type(e).__name__:16s} @{u}")
    ctx.close()

print("\n===== DAN VAO keywords.txt =====")
for u in alive:
    print(f"profile:{u}")
