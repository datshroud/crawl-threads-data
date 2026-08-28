# 3_clean.py
import json, re, sys, unicodedata, glob, os
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

IN_GLOB   = "data/raw/posts_*.jsonl"      # gộp file của cả nhóm
OUT_FILE  = "data/clean/sentences.txt"
MIN_LEN, MAX_LEN, MIN_WORDS = 25, 450, 5
DROP_TAIL = False                         # bỏ mảnh câu cuối bị Threads cắt
MIN_TOPIC_HITS = 1                        # số từ khoá chủ đề tối thiểu / post
                                          # =1 vì đã có ANTI_TOPIC chặn showbiz/rao vặt (+29% câu)
for a in sys.argv[1:]:                    # cho phép: python 3_clean.py --hits=1
    if a.startswith("--hits="):
        MIN_TOPIC_HITS = int(a.split("=")[1])
FIX_CAPS = True                           # HẠ chữ hoa thay vì loại câu VIẾT HOA HẾT
DEBUG = True

# ========== 1. REGEX ==========
RE_URL   = re.compile(r'https?://\S+|www\.\S+|\b\S+\.(com|vn|net|org|info)(/\S*)?\b', re.I)
RE_MENT  = re.compile(r'@[A-Za-z0-9._]+')
RE_HASH  = re.compile(r'#(\w+)')
RE_PHONE = re.compile(r'\b0\d{8,10}\b')
RE_DATE_IN = re.compile(r'\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b')   # 20/02/2026 lẫn trong câu
RE_EMOJI = re.compile("[" "\U0001F000-\U0001FAFF" "\U0001F1E6-\U0001F1FF"
                      "\U00002600-\U000027BF" "\U00002190-\U000021FF"
                      "\U00002B00-\U00002BFF" "\U0000FE00-\U0000FE0F" "]+")
RE_WS    = re.compile(r'\s+')
RE_DUPP  = re.compile(r'([.!?,])\1+')     # !!!! → !

VN_DIA = set("àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ")

SPAM = ["inbox", "ib ngay", "hotline", "zalo", "shopee", "link bio", "freeship",
        "chốt đơn", "săn sale", "voucher", "đăng ký ngay", "check ib", "dm mình",
        "kèo", "soi cầu", "vay nhanh"]

# ========== 2. LỌC CHỦ ĐỀ (phần bạn đã có) ==========
TOPIC = ["chính trị","chính phủ","thủ tướng","quốc hội","bộ trưởng","nghị định","thông tư",
         "kinh tế","doanh nghiệp","ngân hàng","lãi suất","tỷ giá","lạm phát","thuế","lương",
         "giá vàng","giá xăng","bất động sản","xuất khẩu","đầu tư",
         "giáo dục","học sinh","sinh viên","tuyển sinh","học phí","sách giáo khoa",
         "y tế","bệnh viện","bác sĩ","dịch bệnh","bảo hiểm",
         "giao thông","tai nạn","cao tốc","metro","sân bay","ùn tắc",
         "bão","lũ","ngập","sạt lở","ô nhiễm","môi trường",
         "công an","cảnh sát","tòa án","khởi tố","lừa đảo","an ninh",
         "việt nam","hà nội","tp.hcm","thành phố","tỉnh","người dân","dự án","quy định","đề xuất",
         "thế giới","mỹ","trung quốc","nga","ukraine","gaza","israel","asean"]

# Tu vung thoi su bo sung - do tu 209 post bi loai oan (chi trung 1 tu khoa)
TOPIC += [
    # thien tai / tai nan
    "lũ quét", "động đất", "sóng thần", "hỏa hoạn", "cháy lớn", "mất tích", "tử vong",
    "thương vong", "cứu hộ", "sơ tán", "thiệt hại", "nạn nhân", "hiện trường",
    # phap luat
    "bắt giữ", "truy tố", "xét xử", "tuyên án", "điều tra", "vi phạm", "buôn lậu",
    "ma túy", "tham nhũng", "phạt tiền", "cơ quan chức năng", "nghi phạm",
    # chinh tri / quoc te
    "tổng thống", "chủ tịch nước", "bộ ngoại giao", "đàm phán", "hiệp định", "trừng phạt",
    "biểu tình", "chiến sự", "quân đội", "tên lửa", "hạt nhân", "liên hợp quốc",
    "ngừng bắn", "viện trợ", "lệnh cấm",
    # kinh te bo sung
    "gdp", "chứng khoán", "cổ phiếu", "lạm phát", "giải ngân", "ngân sách", "đấu thầu",
    # xa hoi
    "lao động", "thất nghiệp", "công nhân", "nông dân", "dân số", "hộ nghèo", "trợ cấp",
]

# Chan cung: post co tu khoa nay -> loai bat ke trung bao nhieu tu khoa thoi su
ANTI_TOPIC = [
    # showbiz / giai tri
    "kpop", "idol", "comeback", "album", "fanmeeting", "concert", "say hi", "anh trai",
    "chị đẹp", "blackpink", "jennie", "showbiz", "diễn viên", "ca sĩ", "rapper",
    "tập phim", "netflix", "squid game", "trailer", "poster phim", "nhan sắc", "visual",
    # the thao giai tri
    "champions league", "ngoại hạng anh", "manchester", "real madrid", "bayern",
    "ghi bàn", "tỷ số", "vòng bảng", "chuyển nhượng", "cầu thủ",
    # tam su / doi tu
    "crush", "người yêu cũ", "thả thính", "tâm sự", "chuyện tình", "ny cũ",
    # tin tuyen dung / rao vat
    "gửi cv", "portfolio", "khu vực làm việc", "mức lương", "ứng viên", "tuyển gấp",
    "jd:", "part-time", "fulltime", "ib giá", "liên hệ zalo",
]


def on_topic(t: str) -> bool:
    low = t.lower()
    if any(w in low for w in ANTI_TOPIC):
        return False
    return sum(w in low for w in TOPIC) >= MIN_TOPIC_HITS

# ========== 3. BẢO VỆ DẤU CHẤM KHÔNG PHẢI HẾT CÂU ==========
ABBR = ["TP.HCM","TP.HN","Tp.HCM","T.Ư","GS.TS","PGS.TS","GS.","PGS.","TS.","ThS.","Th.S",
        "BS.","KS.","Q.","P.","H.","X.","TX.","TT.","Tp.","v.v","đ/c","St.","Mr.","Mrs.","Dr.","No."]

def protect(s: str) -> str:
    s = re.sub(r'(\d)\.(\d)', r'\1@D@\2', s)              # 1.500
    s = re.sub(r'(\d),(\d)', r'\1@C@\2', s)               # 3,5
    s = re.sub(r'(?<=\b[A-ZĐ])\.(?=[A-ZĐ])', '@D@', s)    # N.V.A
    for a in ABBR:
        s = s.replace(a, a.replace(".", "@D@"))
    return s

def unprotect(s: str) -> str:
    return s.replace("@D@", ".").replace("@C@", ",")

# ========== 4. LÀM SẠCH 1 POST ==========
def clean_post(t: str) -> str:
    t = unicodedata.normalize("NFC", t)
    t = RE_URL.sub(" ", t)
    t = RE_MENT.sub(" ", t)
    t = RE_HASH.sub(r"\1", t)        # #thoisu → thoisu
    t = RE_PHONE.sub(" ", t)
    t = RE_DATE_IN.sub(" ", t)
    t = RE_EMOJI.sub(" ", t)
    t = RE_DUPP.sub(r"\1", t)
    t = t.replace("…", ".").replace("“", '"').replace("”", '"').replace("’", "'")
    return RE_WS.sub(" ", t).strip()

# ========== 5. TÁCH CÂU ==========
def tidy(s: str) -> str:
    s = re.sub(r'^\s*\d+\s*[.)]\s*', '', s)      # bỏ "1." đầu câu
    s = re.sub(r'\s+\d+\s*\.\s*$', '', s)        # bỏ "2." dính đuôi câu
    return s.strip(' -–—*•"\'')

def split_sentences(t: str):
    p = protect(t)
    p = re.sub(r'(?<=[.!?])(?=[A-ZĐÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĨŨƠƯ])', ' ', p)
    return [x for x in (tidy(unprotect(y)) for y in re.split(r'(?<=[.!?])\s+', p)) if x]

# ========== 6. LỌC 1 CÂU ==========
def fix_caps(s: str) -> str:
    """Câu VIẾT HOA HẾT vẫn là câu tốt -> hạ chữ thường thay vì loại bỏ."""
    if len(s) > 3 and sum(c.isupper() for c in s) / len(s) > 0.5:
        s = s.lower()
        return s[0].upper() + s[1:]
    return s

def ok(s: str) -> bool:
    if not (MIN_LEN <= len(s) <= MAX_LEN):              return False
    if len(s.split()) < MIN_WORDS:                       return False
    if sum(c in VN_DIA for c in s.lower()) < 2:          return False   # loại viết không dấu
    letters = sum(c.isalpha() or c.isspace() for c in s)
    if letters / len(s) < 0.70:                          return False   # loại dòng toàn số/ký hiệu
    low = s.lower()
    if any(w in low for w in SPAM):                      return False
    return True

def why(s: str) -> str:
    if not (MIN_LEN <= len(s) <= MAX_LEN):          return f"len={len(s)}"
    if len(s.split()) < MIN_WORDS:                   return f"words={len(s.split())}"
    if sum(c in VN_DIA for c in s.lower()) < 2:      return "khong-dau"
    letters = sum(c.isalpha() or c.isspace() for c in s)
    if letters / len(s) < 0.70:                      return f"ratio={letters/len(s):.2f}"
    low = s.lower()
    for w in SPAM:
        if w in low: return f"spam:{w}"
    return "?"


def norm_key(s: str) -> str:
    return RE_WS.sub(" ", re.sub(r'[^\w\s]', '', s.lower())).strip()

# ========== 7. CHẠY ==========
st = dict(posts=0, offtopic=0, raw=0, tail=0, filtered=0, dup=0, kept=0)
seen_full, seen_pref, out = set(), set(), []
rej_reason = Counter(); rej_sample = {"offtopic": [], "tail": [], "filtered": []}
src_post = Counter(); src_off = Counter(); src_kept = Counter()   # hiệu suất theo nguồn

for path in sorted(glob.glob(IN_GLOB)):
    for line in open(path, encoding="utf-8"):
        try:    post = json.loads(line)
        except: continue
        st["posts"] += 1
        src = post.get("source", "?")
        src_post[src] += 1

        txt = clean_post(post.get("text", ""))
        if not on_topic(txt):                    # ← ĐÂY: lọc chủ đề, cấp POST
            st["offtopic"] += 1
            src_off[src] += 1
            if DEBUG and len(rej_sample["offtopic"]) < 8: rej_sample["offtopic"].append(txt[:110])
            continue

        parts = split_sentences(txt)
        for i, s in enumerate(parts):
            st["raw"] += 1
            if DROP_TAIL and i == len(parts) - 1 and not re.search(r'[.!?"\')\]]$', s):
                st["tail"] += 1
                if DEBUG and len(rej_sample["tail"]) < 8: rej_sample["tail"].append(s[:110])
                continue        # mảnh bị Threads cắt ở "... Thêm"
            if FIX_CAPS:
                s = fix_caps(s)
            if not ok(s):
                st["filtered"] += 1
                if DEBUG: rej_reason[why(s)] += 1
                if len(rej_sample["filtered"]) < 8: rej_sample["filtered"].append(f"[{why(s)}] {s[:100]}")
                continue
            k, kp = norm_key(s), norm_key(s)[:60]
            if k in seen_full or kp in seen_pref:
                st["dup"] += 1; continue
            seen_full.add(k); seen_pref.add(kp)
            out.append(s); st["kept"] += 1; src_kept[src] += 1

os.makedirs("data/clean", exist_ok=True)
with open(OUT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(out))

print(f"""
Post doc duoc       : {st['posts']}
- bo lech chu de    : {st['offtopic']}
Cau tho             : {st['raw']}
- bo manh bi cat    : {st['tail']}
- bo do loc         : {st['filtered']}
- bo trung lap      : {st['dup']}
=> CAU SACH         : {st['kept']}
Con thieu cho 6000  : {max(0, 6000 - st['kept'])}
""")

print("HIEU SUAT THEO NGUON  (cau sach / post -> nguon nao dang xa rac)")
print(f"{'cau/post':>9} {'%lech':>6} {'post':>5} {'cau':>5}  nguon")
for s, n in sorted(src_post.items(), key=lambda x: -(src_kept[x[0]] / max(x[1], 1))):
    print(f"{src_kept[s]/n:9.2f} {100*src_off[s]/n:5.0f}% {n:5d} {src_kept[s]:5d}  {s}")
print()

if DEBUG:
    print("Ly do bi loc:", dict(rej_reason))
    for k, v in rej_sample.items():
        print(f"\n--- MAU BI LOAI: {k} ---")
        for x in v: print("  ", x)