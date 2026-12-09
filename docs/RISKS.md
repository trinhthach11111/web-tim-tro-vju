# Quản lý Rủi ro & Xử lý Sự cố (RISKS.md)
| Mã | Rủi ro / Sự cố thực tế | Giải pháp khắc phục |
| :--- | :--- | :--- |
| R-01 | Lộ mật khẩu DB/khóa bí mật lên Git | Cấu hình `.gitignore` chặn `.env`, `venv/`, `*.bak` (`2db4f4e`). |
| R-02 | Lag/timeout khi upload ảnh lớn trên điện thoại | Dùng HTML5 Canvas nén ảnh tự động trong `mobile_upload_fix.js` (`3efe38b`). |
| R-03 | Đơ màn hình xám khi mở modal Báo cáo vi phạm | Đưa `#reportRoomModal` ra cuối trang và gắn vào `document.body` (`6289fd3`). |
| R-04 | Báo cáo mới thiếu nút duyệt ở trang Admin | Gán mặc định `status = 'pending'` khi tạo báo cáo (`6289fd3`). |
| R-05 | Gián đoạn web khi reboot hoặc mất dữ liệu | Cấu hình `vju-tro.service` (`systemd`) và `auto_backup.py`. |
