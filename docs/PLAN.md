# Kế hoạch Triển khai & Theo dõi Tiến độ (PLAN.md)
- **Dự án:** TrọSinhViên VJU (Dự án cá nhân) | **Cập nhật:** 2026-12-09

## 1. WBS & Tiến độ 4 tuần
- **Tuần 1 (WP1 - 9h):** Thiết kế CSDL 9 bảng (`schema.sql`), khung Flask (`app.py`, `db.py`) và `.gitignore`.
- **Tuần 2 (WP2 - 15h):** Đăng ký/đăng nhập phân quyền, CRUD phòng trọ, lọc tìm kiếm, kéo thả ghim ngõ ngách Hà Nội.
- **Tuần 3 (WP3 - 13h):** Chi tiết phòng, bản đồ Leaflet, xem 360° Pannellum, đánh giá sao, UI VJU và nén ảnh di động từ góp ý trải nghiệm thực tế.
- **Tuần 4 (WP4-6 - 37h):** Hồ sơ CCCD, chat 1-1 gửi ảnh, Góc tìm trọ, Admin duyệt báo cáo vi phạm, sao lưu `auto_backup.py` và hồ sơ `docs/`.

## 2. Các mốc Commit Git thật (nhánh `main`)
| Ngày | Thay đổi chính | Commit | Kiểm chứng |
| :---: | :--- | :---: | :---: |
| 2026-12-07 | Khởi tạo Flask, kết nối MySQL, CRUD phòng & `.gitignore` | `9c61f0b`..`2db4f4e` | Đạt |
| 2026-12-08 | Hồ sơ CCCD, chat 1-1 gửi ảnh, UI VJU & nén ảnh di động | `c2a12f6`..`aebd150` | Đạt |
| 2026-12-09 | Góc tìm trọ, Admin duyệt báo cáo & đồng bộ repo | `6289fd3`, `8a8a465` | Đạt |
