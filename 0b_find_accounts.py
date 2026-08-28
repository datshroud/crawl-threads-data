# 0b_find_accounts.py - san account dang "ban tin thoi su" (hieu suat cao nhat)
# Chay: python -X utf8 0b_find_accounts.py
import re, sys, time, random, json, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from urllib.parse import quote
from playwright.sync_api import sync_playwright

POST_SEL = 'div[data-pressable-container="true"]'
SEARCH_URL = "https://www.threads.com/search?q={q}&serp_type=default"
CHROME_ARGS = ["--disable-features=TranslateUI",
               "--disable-blink-features=AutomationControlled"]
SCROLLS = 8
OUT = "data/found_accounts.json"

# Cum tu dac trung cua account dang ban tin.
# Chon dua tren 2 account da thang: homnaysonkdaxemthoisuchua ("Ban tin thoi su ngay")
# va thuhang.taxhan ("DIEM TIN 6:00 SANG, NGAY ...") - deu la ban tin danh so 1./2./3.
PHRASES = [
    "Bản tin thời sự ngày",
    "ĐIỂM TIN SÁNG",
    "Điểm tin trong ngày",
    "Điểm tin nhanh",
    "Bản tin tối",
    "Tóm tắt tin tức",
    "Tin tức nổi bật trong ngày",
    "Tin trong nước và quốc tế",
    "Thời sự trong ngày",
    "Tin vắn trong ngày",
    "Cập nhật tình hình trong nước",
    "tin nổi bật tuần qua",
]

# Account da co trong keywords.txt -> khong can tim lai
try:
    HAVE = {l.strip()[8:] for l in open("keywords.txt", encoding="utf-8")
            if l.strip().startswith("profile:")}
except FileNotFoundError:
    HAVE = set()

# Tin hieu cho thay day la post kieu ban tin (khong phai tam su)
NEWSY = re.compile(r'(bản tin|điểm tin|tin tức|thời sự|cập nhật|nổi bật|\n?\s*\d\.\s)', re.I)


def is_logged_in(ctx):
    return any(c["name"] == "sessionid" and c["value"] for c in ctx.cookies())


stats = {}   # user -> {"hits": n, "chars": n, "newsy": n, "sample": str}

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        "auth/profile", headless=False, locale="vi-VN",
        viewport={"width": 1280, "height": 900}, args=CHROME_ARGS,
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    if not is_logged_in(ctx):
        ctx.close()
        raise SystemExit("!! CHUA DANG NHAP -> chay 1_login.py truoc")

    for ph in PHRASES:
        print(f"\n=> tim: {ph}")
        try:
            page.goto(SEARCH_URL.format(q=quote(ph)), timeout=45000,
                      wait_until="domcontentloaded")
            page.wait_for_selector(POST_SEL, timeout=20000)
        except Exception as e:
            print(f"   x {type(e).__name__}")
            continue

        for i in range(SCROLLS):
            for el in page.query_selector_all(POST_SEL):
                try:
                    a = el.query_selector('a[href^="/@"]')
                    if not a:
                        continue
                    href = a.get_attribute("href") or ""
                    m = re.match(r'^/@([A-Za-z0-9._]+)', href)
                    if not m:
                        continue
                    user = m.group(1)
                    txt = el.inner_text()
                except Exception:
                    continue
                d = stats.setdefault(user, {"hits": 0, "chars": 0, "newsy": 0, "sample": ""})
                d["hits"] += 1
                d["chars"] += len(txt)
                if NEWSY.search(txt):
                    d["newsy"] += 1
                if len(txt) > len(d["sample"]):
                    d["sample"] = txt[:160].replace("\n", " ")
            page.evaluate("window.scrollBy(0, 2500)")
            time.sleep(random.uniform(1.5, 2.5))
        print(f"   da thay {len(stats)} account (cong don)")
        time.sleep(random.uniform(8, 15))

    ctx.close()

# Xep hang: uu tien account viet dai + nhieu post kieu ban tin
ranked = sorted(stats.items(),
                key=lambda kv: -(kv[1]["newsy"] * 2 + kv[1]["hits"]) * (kv[1]["chars"] / max(kv[1]["hits"], 1)))

os.makedirs("data", exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump({k: v for k, v in ranked}, f, ensure_ascii=False, indent=1)

print("\n===== TOP ACCOUNT TIEM NANG =====")
print(f"{'post':>4} {'newsy':>5} {'chu/post':>8}  account")
for user, d in ranked[:25]:
    avg = d["chars"] / max(d["hits"], 1)
    print(f"{d['hits']:4d} {d['newsy']:5d} {avg:8.0f}  @{user}")
    print(f"      {d['sample'][:110]}")

print("\n===== DAN VAO keywords.txt (van phai loc bang mat) =====")
# Nguong dat theo 2 account da thang: >300 ky tu/post va >=60% post kieu ban tin
n = 0
for user, d in ranked:
    avg = d["chars"] / max(d["hits"], 1)
    if user in HAVE or d["hits"] < 2 or avg < 300:
        continue
    if d["newsy"] / d["hits"] < 0.6:
        continue
    print(f"profile:{user}")
    n += 1
    if n >= 20:
        break
if n == 0:
    print("(khong tim duoc account moi nao dat nguong)")
print(f"\n(chi tiet day du: {OUT})")
