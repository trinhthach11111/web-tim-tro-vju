import os
from flask import Flask, render_template
from dotenv import load_dotenv
from db import get_db_connection

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev_key')

@app.route('/')
def home():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM rooms")
        rooms = cursor.fetchall()
        cursor.close()
        conn.close()
        return f"Kết nối MySQL thành công! Đang có {len(rooms)} phòng trọ trong cơ sở dữ liệu."
    except Exception as e:
        return f"Lỗi kết nối MySQL: {e}"

if __name__ == '__main__':
    app.run(debug=True)