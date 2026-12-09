# Hồ sơ Khởi tạo Dự án & Yêu cầu (PROJECT.md)
- **Dự án:** TrọSinhViên VJU | **Demo:** `http://sv25.bcse-vju.com` | **Cập nhật:** 2026-12-09

## 1. Bài toán & Bên liên quan
Giải quyết tình trạng thông tin trọ thiếu minh bạch, khó xem không gian phòng từ xa và thiếu kênh kết nối hai chiều cho sinh viên Đại học Việt Nhật quanh Mỹ Đình - Hòa Lạc - Hà Nội.
- **Sinh viên:** Tìm/lọc phòng, xem ảnh 360° & bản đồ, nhắn tin chủ trọ, đăng tin ở ghép, báo cáo tin giả.
- **Chủ trọ:** Đăng/sửa phòng kèm ảnh 360° & ghim tọa độ, nhận tin nhắn và chào phòng tại Góc tìm trọ.
- **Admin:** Thống kê hệ thống, duyệt báo cáo vi phạm (Ẩn bài đăng / Bỏ qua), khóa tài khoản spam.

## 2. Phạm vi & Tiêu chí chấp nhận
- **Phạm vi:** Phân quyền 3 vai trò, xác minh CCCD, CRUD phòng (ảnh 2D, 360°, bản đồ Leaflet), lọc tìm kiếm, đánh giá 1-5 sao, chat 1-1 gửi ảnh, Góc tìm trọ, trang Admin. (Ngoài phạm vi: thanh toán online, hợp đồng điện tử).
- **Tiêu chí đạt:** Toàn bộ luồng CRUD, chat, 360°, bản đồ và phân quyền `/admin` hoạt động ổn định trên Ubuntu/Nginx; mật khẩu mã hóa Werkzeug; không lộ `.env` lên Git.
