# 2_crawl.py - crawl Threads theo keyword / hashtag / profile
# Chay:  python -X utf8 2_crawl.py --smoke   (test nhanh 5 nguon)
#        python -X utf8 2_crawl.py           (chay that)
import json, random, re, time, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from urllib.parse import quote
from playwright.sync_api import sync_playwright

# ================= CAU HINH =================
WHO         = "A"                                       # moi thanh vien doi chu nay
POST_SEL    = 'div[data-pressable-container="true"]'
# Chi tieu theo loai nguon - do bang thuc nghiem:
#   profile ban tin : ~13 cau sach/post   -> dao that sau
#   kw cu the       : ~1-3 cau sach/post
#   tag             : ~0.1-0.3 cau/post   -> gan nhu vo dung
TARGET_BY_KIND = {"profile": 400, "kw": 60, "tag": 25}
MAX_SCROLL_BY_KIND = {"profile": 200, "kw": 30, "tag": 15}
MAX_TOTAL   = 2500                                      # dung han khi da du post
MIN_TEXT    = 40                                        # bo post ngan hon nay
OUT_DIR     = "data/raw"
OUT_FILE    = f"{OUT_DIR}/posts_{WHO}.jsonl"
SEEN_FILE   = "data/seen.txt"
DONE_FILE   = "data/done_sources.txt"
SEARCH_URL  = "https://www.threads.com/search?q={q}&serp_type=default"
TAG_URL     = "https://www.threads.com/search?q={q}&serp_type=tags"
PROFILE_URL = "https://www.threads.com/@{q}"
CHROME_ARGS = ["--disable-features=TranslateUI",
               "--disable-blink-features=AutomationControlled"]

SMOKE = "--smoke" in sys.argv
if SMOKE:
    TARGET_BY_KIND = {k: 15 for k in TARGET_BY_KIND}
    MAX_SCROLL_BY_KIND = {k: 8 for k in MAX_SCROLL_BY_KIND}
    print(">>> CHE DO SMOKE TEST: 5 nguon, TARGET=15\n")

# ================= LAM SACH TEXT 1 POST =================
UI_NOISE = {
    "Xem bản dịch", "Dịch", "Trả lời", "Thích", "Chia sẻ", "Đăng lại", "Thêm",
    "Xem thêm", "Theo dõi", "Đang theo dõi", "Xem hoạt động", "Ghim", "Đã ghim",
    "Translate", "View translation", "Reply", "Repost", "More", "Follow", "Like",
}
RE_TIME = re.compile(r'^\d+\s*(giây|phút|giờ|ngày|tuần|tháng|năm|thg|[smhdw])$', re.I)
RE_DATE = re.compile(r'^\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?$')      # 20/02/2026
RE_NUM  = re.compile(r'^[\d.,KMkm\s]+$')                         # so like/comment


def strip_ui(raw: str) -> str:
    keep = []
    for i, l in enumerate(x.strip() for x in raw.split("\n")):
        if not l or l in UI_NOISE:
            continue
        if RE_TIME.match(l) or RE_DATE.match(l) or RE_NUM.match(l):
            continue
        # 4 dong dau, ngan, khong ket thuc nhu 1 cau -> ten/handle/badge
        if i <= 3 and len(l.split()) <= 3 and not l.endswith(('.', '!', '?', ':')):
            continue
        keep.append(l)
    return " ".join(keep)


# ================= HELPER BROWSER =================
def is_logged_in(ctx) -> bool:
    return any(c["name"] == "sessionid" and c["value"] for c in ctx.cookies())


POPUP_BTNS = ["Cho phép tất cả cookie", "Allow all cookies", "Chỉ cho phép cookie cần thiết",
              "Không phải bây giờ", "Not now", "Đóng", "Close", "Để sau", "Bỏ qua"]


def dismiss_popups(page):
    for name in POPUP_BTNS:
        try:
            page.get_by_role("button", name=name).first.click(timeout=1200)
        except Exception:
            pass


EXPAND_JS = """
(() => {
  let n = 0;
  for (const e of document.querySelectorAll('div[role="button"], span[role="button"], button')) {
    const t = (e.innerText || '').trim();
    if (t === 'Thêm' || t === 'More' || t === 'Xem thêm' || t === '... Thêm') { e.click(); n++; }
  }
  return n;
})()
"""


def expand_more(page):
    """Bung cac post bi Threads cat bot (nut '... Them'). Tra ve so nut da bam."""
    before = page.url
    try:
        n = page.evaluate(EXPAND_JS)
        if n:
            time.sleep(0.8)
        if page.url != before:                    # lo bam trung link -> quay lai
            page.go_back(wait_until="domcontentloaded")
            time.sleep(1.5)
            return 0
        return n
    except Exception:
        return 0


def scroll_step(page):
    page.evaluate("window.scrollBy(0, 2500)")
    time.sleep(random.uniform(1.5, 3.0))


def goto_safe(page, url, tries=3):
    """Threads hay tu redirect -> goto bi ngat. Thu lai vai lan truoc khi bo cuoc."""
    for i in range(tries):
        try:
            page.goto(url, timeout=45000, wait_until="domcontentloaded")
            return True
        except Exception as e:
            if "interrupted by another navigation" in str(e) and i < tries - 1:
                time.sleep(2.5)
                continue
            if i == tries - 1:
                print(f"   x khong load duoc: {type(e).__name__}")
                return False
            time.sleep(2.5)
    return False


# ================= TRANG THAI (resume) =================
seen = set()
if os.path.exists(SEEN_FILE):
    seen = set(open(SEEN_FILE, encoding="utf-8").read().split("\n"))

done = set()
if os.path.exists(DONE_FILE):
    done = set(open(DONE_FILE, encoding="utf-8").read().split("\n"))

report = {}
already = 0                                   # post da co tu cac lan chay truoc
if os.path.exists(OUT_FILE):
    already = sum(1 for _ in open(OUT_FILE, encoding="utf-8"))


def mark(key, fh_seen):
    seen.add(key)
    fh_seen.write(key + "\n")
    fh_seen.flush()


# ================= CRAWL 1 NGUON =================
def crawl_source(page, url, label, fh_out, fh_seen):
    kind = label.split(":")[0]
    target = TARGET_BY_KIND.get(kind, 60)
    max_scroll = MAX_SCROLL_BY_KIND.get(kind, 30)

    if not goto_safe(page, url):
        return 0
    try:
        dismiss_popups(page)
        page.wait_for_selector(POST_SEL, timeout=20000)
    except Exception as e:
        print(f"   x khong thay post nao: {type(e).__name__}")
        return 0

    got, idle, expanded = 0, 0, 0
    for i in range(max_scroll):
        new_round = 0
        expanded += expand_more(page)              # bung post bi cat TRUOC khi doc

        for el in page.query_selector_all(POST_SEL):
            try:
                raw = el.inner_text()
                a = el.query_selector('a[href*="/post/"]')
                url_post = a.get_attribute("href") if a else None
            except Exception:
                continue                           # element bi recycle giua luc doc

            text = strip_ui(raw)
            if len(text) < MIN_TEXT:
                continue
            key = url_post or text[:120]
            if key in seen:
                continue
            mark(key, fh_seen)
            fh_out.write(json.dumps(
                {"source": label, "url": url_post, "text": text}, ensure_ascii=False) + "\n")
            fh_out.flush()
            got += 1
            new_round += 1

        print(f"   scroll {i+1:2d}: +{new_round:2d} (tong {got}, bung {expanded})")
        if got >= target:
            print("   v du chi tieu")
            break

        h_before = page.evaluate("document.body.scrollHeight")
        scroll_step(page)
        h_after = page.evaluate("document.body.scrollHeight")

        if new_round == 0:
            idle += 1
            if idle >= 4 and h_after == h_before:
                print("   v het du lieu")
                break
            time.sleep(4)
        else:
            idle = 0
    return got


# ================= DOC NGUON =================
sources = []
for line in open("keywords.txt", encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    if line.startswith("kw:"):
        k = line[3:].strip()
        sources.append((SEARCH_URL.format(q=quote(k)), f"kw:{k}"))
    elif line.startswith("tag:"):
        t = line[4:].strip()
        sources.append((TAG_URL.format(q=quote(t)), f"tag:{t}"))
    elif line.startswith("profile:"):
        u = line[8:].strip()
        sources.append((PROFILE_URL.format(q=u), f"profile:{u}"))

if SMOKE:
    sources = sources[:5]

# ================= MAIN =================
os.makedirs(OUT_DIR, exist_ok=True)
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        user_data_dir="auth/profile", headless=False,
        viewport={"width": 1280, "height": 900}, locale="vi-VN", args=CHROME_ARGS,
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()

    if not is_logged_in(ctx):
        ctx.close()
        raise SystemExit("!! CHUA DANG NHAP -> chay 'python -X utf8 1_login.py' truoc")
    print("OK: da dang nhap\n")

    try:
        with open(OUT_FILE, "a", encoding="utf-8") as fh_out, \
             open(SEEN_FILE, "a", encoding="utf-8") as fh_seen:
            for idx, (url, label) in enumerate(sources):
                if label in done:
                    print(f"- bo qua (da xong): {label}")
                    continue
                print(f"\n=> [{idx+1}/{len(sources)}] {label}")
                report[label] = crawl_source(page, url, label, fh_out, fh_seen)
                if not SMOKE:
                    with open(DONE_FILE, "a", encoding="utf-8") as f:
                        f.write(label + "\n")
                have = already + sum(report.values())
                print(f"   [TONG CONG: {have} / {MAX_TOTAL}]")
                if have >= MAX_TOTAL:
                    print(f"\n*** DA DU {MAX_TOTAL} POST -> dung crawl ***")
                    break
                if idx < len(sources) - 1:
                    time.sleep(random.uniform(20, 35))
    except KeyboardInterrupt:
        print("\n!! Dung boi nguoi dung")
    finally:
        try:
            ctx.close()
        except Exception:
            pass

print("\n===== BAO CAO =====")
for k, v in sorted(report.items(), key=lambda x: -x[1]):
    print(f"{v:5d}  {k}")
print(f"TONG: {sum(report.values())} post")
print("-> Chay tiep: python -X utf8 3_clean.py")
