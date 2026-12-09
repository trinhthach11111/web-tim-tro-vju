# 🏠 Hệ thống Tìm kiếm & Kết nối Phòng trọ Sinh viên VJU

Nền tảng web hỗ trợ sinh viên Trường Đại học Việt Nhật (VJU - ĐHQGHN) tìm kiếm, đánh giá trực quan và trao đổi trực tiếp với chủ trọ quanh khu vực Mỹ Đình, Cầu Giấy, Nam Từ Liêm và Hòa Lạc.

🌐 **Trang web hoạt động:** `http://sv25.bcse-vju.com`

---

## ✨ Tính năng nổi bật

- **Tìm kiếm & Lọc phòng thông minh:** Lọc phòng trọ theo quận/huyện, khoảng giá, phân khúc (*Giá rẻ*, *Tầm trung*, *Cao cấp*) và hiển thị vị trí trực quan trên bản đồ số.
- **Trải nghiệm không gian đa chiều:** Ngoài ảnh chụp thực tế, mỗi tin đăng hỗ trợ xem **Sơ đồ mặt bằng 2D** và **Ảnh toàn cảnh 360°** giúp sinh viên hình dung rõ cấu trúc phòng trước khi đến xem.
- **Nhắn tin & Gửi ảnh trực tiếp:** Tích hợp khung trò chuyện giữa Sinh viên và Chủ trọ theo từng phòng; hỗ trợ **chụp ảnh trực tiếp từ camera điện thoại**, gửi ảnh từ thư viện, phóng to ảnh và hiển thị trạng thái *Đã gửi / Đã xem*.
- **Tối ưu hóa cho điện thoại:** Tự động nén và tối ưu dung lượng ảnh độ phân giải cao ngay trên trình duyệt di động trước khi tải lên, giúp thao tác mượt mà và tiết kiệm băng thông.
- **Quản lý hồ sơ & Xác thực:** Cho phép người dùng cập nhật thông tin liên hệ, tải lên ảnh CCCD phục vụ xác minh uy tín chủ trọ/người thuê.

---

## 🛠️ Công nghệ sử dụng

- **Backend:** Python 3, Flask, Gunicorn
- **Cơ sở dữ liệu:** MySQL
- **Frontend:** HTML5, CSS3, Bootstrap 5, JavaScript (Leaflet Map, HTML5 Canvas Image Compression)
- **Triển khai hệ thống:** Ubuntu Server, Nginx (Reverse Proxy), Systemd Service

---

## 📁 Cấu trúc thư mục

```text
web-tim-tro-vju/
├── app.py              # Khởi tạo ứng dụng Flask, định tuyến trang chủ và quản lý phòng trọ
├── features.py         # Xử lý hồ sơ CCCD, trò chuyện trực tiếp và gửi/nhận ảnh chat
├── db.py               # Cấu hình kết nối cơ sở dữ liệu MySQL
├── update_db.py        # Script khởi tạo và cập nhật cấu trúc bảng dữ liệu
├── requirements.txt    # Danh sách các thư viện Python cần thiết
├── database/           # Tệp sao lưu và khởi tạo schema SQL
├── static/             # Tài nguyên tĩnh (CSS, JS tối ưu upload di động, thư mục uploads)
└── templates/          # Giao diện HTML (Jinja2 templates)
