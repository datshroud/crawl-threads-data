# Bài tập 1 — Crawl Threads về vấn đề thời sự

Xuất 2 file Excel (cột `stt`, `nội dung câu văn`): **5000 dòng** và **1000 dòng**.

## Cài đặt (mỗi người làm 1 lần)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install playwright pandas openpyxl
playwright install chromium
```

## Quy trình

| Bước | Lệnh | Ghi chú |
|---|---|---|
| 1 | `python -X utf8 1_login.py` | Đăng nhập Threads bằng **account phụ**. Chạy 1 lần. |
| 2 | `python -X utf8 0_check_profiles.py` | Tìm account báo chí còn sống → dán kết quả vào `keywords.txt` |
| 3 | `python -X utf8 2_crawl.py --smoke` | Test nhanh 5 nguồn. Bắt buộc làm trước khi chạy full. |
| 4 | `python -X utf8 3_clean.py` | Đo hiệu suất: `CAU SACH / Post doc duoc` phải ≥ 2 |
| 5 | `python -X utf8 2_crawl.py` | Crawl thật. Chia 2–3 phiên, mỗi phiên 45–60 phút. |
| 6 | `python -X utf8 3_clean.py` | Làm sạch + tách câu + dedup |
| 7 | `python -X utf8 4_export.py` | Xuất 2 file Excel |

## Chia việc nhóm

Mỗi thành viên: **account Threads riêng** + đổi `WHO` trong `2_crawl.py` (`"A"` → `"B"`/`"C"`/`"D"`)
+ chia nhỏ `keywords.txt` mỗi người một phần.

Nhóm trưởng gộp: copy tất cả `posts_*.jsonl` của nhóm vào `data/raw/`, chạy `3_clean.py`
một lần (nó tự đọc `posts_*.jsonl` và dedup toàn cục), rồi `4_export.py`.

**Không** chia sẻ thư mục `auth/profile` — nó chứa cookie đăng nhập cá nhân.

## Chỉnh tham số khi thiếu dữ liệu

| Triệu chứng (output `3_clean.py`) | Sửa |
|---|---|
| `bo lech chu de` > 60% | `keywords.txt`: bỏ từ khoá chung, thêm từ khoá cụ thể |
| `bo lech chu de` > 75% dù đã sửa keyword | `3_clean.py`: `MIN_TOPIC_HITS = 1` |
| `Cau tho / Post` < 2 | `2_crawl.py`: kiểm tra `expand_more` có bung post không |
| `bo do loc` nhiều `khong-dau` | Đổi nguồn — ưu tiên `profile:` báo chí |
| Vẫn thiếu câu | `2_crawl.py`: tăng `TARGET`, thêm nguồn vào `keywords.txt` |

## An toàn khi crawl

- Nghỉ 20–35s giữa các nguồn, 1.5–3s giữa các lần scroll — **đã cấu hình sẵn**
- Nếu 3–4 nguồn liên tiếp báo `x khong load duoc`: **dừng ngay**, nghỉ 30–60 phút (soft-block)
- Không chạm vào cửa sổ browser khi script đang chạy
- Chỉ lấy nội dung public, không lưu tên/avatar/follower

## Trạng thái & resume

| File | Vai trò |
|---|---|
| `data/seen.txt` | Khoá post đã lưu — chống trùng |
| `data/done_sources.txt` | Nguồn đã crawl xong — chạy lại là tiếp tục, không làm lại |
| `data/raw/posts_*.jsonl` | Dữ liệu thô |
| `data/clean/sentences.txt` | Câu đã làm sạch |

Muốn crawl lại từ đầu:
```powershell
Remove-Item data/raw/posts_*.jsonl, data/seen.txt, data/done_sources.txt -ErrorAction SilentlyContinue
```
