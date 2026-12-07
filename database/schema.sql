CREATE DATABASE IF NOT EXISTS tim_tro_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE tim_tro_db;

-- 1. Bảng người dùng (sinh viên, chủ trọ)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'landlord') DEFAULT 'student',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Bảng phòng trọ
CREATE TABLE IF NOT EXISTS rooms (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    price INT NOT NULL,
    tier ENUM('re', 'vua', 'xin') NOT NULL,
    area_district VARCHAR(100) NOT NULL,
    address VARCHAR(255) NOT NULL,
    latitude DECIMAL(10, 8) NOT NULL,
    longitude DECIMAL(11, 8) NOT NULL,
    description TEXT,
    owner_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE SET NULL
);

-- 3. Bảng hình ảnh phòng (ảnh thường, sơ đồ 2D, ảnh 360 độ)
CREATE TABLE IF NOT EXISTS room_images (
    id INT AUTO_INCREMENT PRIMARY KEY,
    room_id INT NOT NULL,
    image_url VARCHAR(255) NOT NULL,
    image_type ENUM('normal', '2d_floorplan', '360_view') DEFAULT 'normal',
    FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE
);

-- 4. Bảng đánh giá của người thuê
CREATE TABLE IF NOT EXISTS reviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    room_id INT NOT NULL,
    user_id INT NOT NULL,
    rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Dữ liệu mẫu ban đầu để kiểm thử
INSERT INTO users (username, email, password_hash, role) VALUES 
('chutro_mau', 'chutro@vju.ac.vn', 'temp_hash', 'landlord');

INSERT INTO rooms (title, price, tier, area_district, address, latitude, longitude, description, owner_id) VALUES
('Phòng trọ sinh viên tiết kiệm gần Mỹ Đình', 2200000, 're', 'Nam Từ Liêm', 'Ngõ 63 Lê Đức Thọ, Mỹ Đình 2, Nam Từ Liêm', 21.03150000, 105.76890000, 'Phòng 18m2, có gác xép, vệ sinh khép kín, giờ giấc tự do, phù hợp sinh viên ở ghép.', 1),
('Phòng khép kín đầy đủ điều hòa, nóng lạnh', 3500000, 'vua', 'Nam Từ Liêm', 'Đường Phú Đô, Nam Từ Liêm', 21.01520000, 105.76540000, 'Phòng 25m2 sạch sẽ, có sẵn điều hòa, bình nóng lạnh, giường tủ, khóa vân tay an ninh.', 1),
('Căn hộ studio full nội thất ban công thoáng', 5500000, 'xin', 'Cầu Giấy', 'Ngõ 165 Cầu Giấy, Dịch Vọng, Cầu Giấy', 21.03580000, 105.79450000, 'Studio 35m2 cao cấp, full nội thất mới 100%, thang máy, máy giặt riêng, có chỗ để ô tô.', 1);