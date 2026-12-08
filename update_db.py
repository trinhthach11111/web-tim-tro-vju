from db import get_db_connection

def upgrade_database():
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Lấy danh sách cột hiện có của bảng users để tránh lỗi trùng cột
    cursor.execute("SHOW COLUMNS FROM users")
    existing_cols = [row[0] for row in cursor.fetchall()]

    new_user_cols = {
        "full_name": "VARCHAR(100) NULL",
        "phone": "VARCHAR(20) NULL",
        "cccd_number": "VARCHAR(20) NULL",
        "cccd_front": "VARCHAR(255) NULL",
        "cccd_back": "VARCHAR(255) NULL",
        "is_verified": "TINYINT(1) DEFAULT 0"
    }

    for col, definition in new_user_cols.items():
        if col not in existing_cols:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col} {definition}")
            print(f"+ Da them cot {col} vao bang users")

    # 2. Tạo bảng lưu danh sách cuộc trò chuyện giữa Sinh viên và Chủ trọ
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            room_id INT NOT NULL,
            student_id INT NOT NULL,
            landlord_id INT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY unique_chat (room_id, student_id, landlord_id),
            FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (landlord_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """)

    # 3. Tạo bảng lưu nội dung từng tin nhắn
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            conversation_id INT NOT NULL,
            sender_id INT NOT NULL,
            content TEXT NOT NULL,
            is_read TINYINT(1) DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """)

    conn.commit()
    cursor.close()
    conn.close()
    print("Cap nhat database thanh cong!")

if __name__ == "__main__":
    upgrade_database()