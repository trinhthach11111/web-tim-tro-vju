# Báo cáo Kiểm chứng Chất lượng (TEST-REPORT.md)
- **Phiên bản:** `v1.0-release` | **Môi trường:** Ubuntu, Flask, MySQL 8.0, Nginx, Chrome Desktop & Mobile

| Mã | Chức năng kiểm thử | Kết quả thực tế | Trạng thái |
| :---: | :--- | :--- | :---: |
| TC-01..04 | Đăng ký, đăng nhập lỗi, phân quyền `/admin`, hồ sơ CCCD | Mật khẩu băm an toàn; chặn 100% user thường vào `/admin`. | Đạt |
| TC-05..08 | Đăng/sửa phòng 2D/360°, nén ảnh mobile, lọc khu vực/giá | Nén ảnh <2s; lọc chuẩn và ẩn phòng có `is_hidden = 1`. | Đạt |
| TC-09..11 | Bản đồ Leaflet, chỉ đường Google Maps, xem 360°, đánh giá sao | Tọa độ chính xác, xoay mượt 360°, tính đúng điểm sao TB. | Đạt |
| TC-12..15 | Chat 1-1, gửi ảnh đính kèm, Góc tìm trọ & nút Chào phòng | Cập nhật *Đã gửi/Đã xem*; kết nối hai chiều thông suốt. | Đạt |
| TC-16..20 | Modal báo cáo, Admin *Ẩn bài*/*Bỏ qua*, khóa user, backup DB | Modal nổi chuẩn; Admin xử lý đủ 2 nút; backup thành công. | Đạt |

- **Tổng kết:** 20/20 ca kiểm thử thủ công đạt (100%). **Chưa kiểm tra:** Unit test tự động (`pytest`) và chịu tải >500 user đồng thời.
