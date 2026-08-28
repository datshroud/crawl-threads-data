# 1_login.py - dang nhap Threads 1 lan, luu session vao auth/profile
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

CHROME_ARGS = ["--disable-features=TranslateUI",
               "--disable-blink-features=AutomationControlled"]


def session_domains(ctx):
    """Tra ve cac domain dang giu cookie 'sessionid' (bang chung da dang nhap)."""
    return sorted({c["domain"] for c in ctx.cookies()
                   if c["name"] == "sessionid" and c["value"]})


with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        "auth/profile", headless=False, locale="vi-VN",
        viewport={"width": 1280, "height": 900}, args=CHROME_ARGS,
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        page.goto("https://www.threads.com/login", wait_until="domcontentloaded", timeout=60000)
    except Exception as e:
        print(f"(trang tu chuyen huong: {type(e).__name__} - khong sao, cu dang nhap tiep)")

    print("\n" + "=" * 64)
    print("  1. Bam 'Tiep tuc bang Instagram'")
    print("  2. Nhap user/pass Instagram, lam xong ca buoc xac minh (neu co)")
    print("  3. CHO DEN KHI thay feed Threads (co o soan bai 'Co gi moi?')")
    print("     -> Con thay trang instagram.com/accounts/login la CHUA XONG")
    print("  4. Luc do moi quay lai day bam Enter")
    print("=" * 64)

    while True:
        input("\n>> Da thay feed Threads chua? Bam Enter de kiem tra... ")
        page.wait_for_timeout(1500)          # cho redirect dang chay ket thuc

        try:
            cur = page.url
        except Exception:
            cur = "?"
        doms = session_domains(ctx)

        print(f"   URL hien tai : {cur[:90]}")
        print(f"   Cookie sessionid: {doms if doms else 'KHONG CO'}")

        if doms:
            print("\n  OK - da dang nhap, session da luu vao auth/profile")
            print("  -> Chay tiep: python -X utf8 2_crawl.py --smoke")
            break

        print("\n  x CHUA dang nhap xong.")
        if "instagram.com" in cur:
            print("    Ban dang o trang login Instagram -> nhap user/pass va hoan tat xac minh.")
        print("    - Instagram bat xac minh email/SMS: phai lam xong han")
        print("    - Account moi tao thuong bi chan: dung account cu hon (>1 thang)")

    ctx.close()
