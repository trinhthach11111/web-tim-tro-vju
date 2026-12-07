import os
import uuid
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from db import get_db_connection

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev_key')

UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Vui lòng đăng nhập để sử dụng chức năng này.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def save_uploaded_file(file_obj):
    if file_obj and file_obj.filename != '':
        ext = os.path.splitext(secure_filename(file_obj.filename))[1]
        unique_name = f"{uuid.uuid4().hex}{ext}"
        file_obj.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
        return unique_name
    return None

@app.route('/')
def home():
    district = request.args.get('district', '').strip()
    tier = request.args.get('tier', '').strip()
    max_price = request.args.get('max_price', '').strip()

    query = """
        SELECT r.*,
               (SELECT image_url FROM room_images WHERE room_id = r.id AND image_type = 'normal' LIMIT 1) AS thumbnail,
               (SELECT ROUND(AVG(rating), 1) FROM reviews WHERE room_id = r.id) AS avg_rating,
               (SELECT COUNT(*) FROM reviews WHERE room_id = r.id) AS review_count
        FROM rooms r
        WHERE 1=1
    """
    params = []

    if district:
        query += " AND r.area_district = %s"
        params.append(district)
    if tier:
        query += " AND r.tier = %s"
        params.append(tier)
    if max_price and max_price.isdigit():
        query += " AND r.price <= %s"
        params.append(int(max_price))

    query += " ORDER BY r.created_at DESC"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, tuple(params))
    rooms = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template('index.html', rooms=rooms, selected_district=district, selected_tier=tier, max_price=max_price)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']
        role = request.form.get('role', 'student')

        password_hash = generate_password_hash(password)
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, %s)",
                (username, email, password_hash, role)
            )
            conn.commit()
            flash('Đăng ký thành công! Hãy đăng nhập.', 'success')
            return redirect(url_for('login'))
        except Exception:
            flash('Tên đăng nhập hoặc Email đã tồn tại!', 'danger')
        finally:
            cursor.close()
            conn.close()

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip()
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash(f"Chào mừng {user['username']} quay trở lại!", 'success')
            return redirect(url_for('home'))
        else:
            flash('Email hoặc mật khẩu không chính xác.', 'danger')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Bạn đã đăng xuất.', 'info')
    return redirect(url_for('home'))

@app.route('/add-room', methods=['GET', 'POST'])
@login_required
def add_room():
    if request.method == 'POST':
        title = request.form['title'].strip()
        price = int(request.form['price'])
        tier = request.form['tier']
        area_district = request.form['area_district']
        address = request.form['address'].strip()
        latitude = float(request.form['latitude'])
        longitude = float(request.form['longitude'])
        description = request.form['description'].strip()

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO rooms (title, price, tier, area_district, address, latitude, longitude, description, owner_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (title, price, tier, area_district, address, latitude, longitude, description, session['user_id']))
        room_id = cursor.lastrowid

        # Lưu danh sách ảnh thực tế
        for f in request.files.getlist('normal_images'):
            saved_name = save_uploaded_file(f)
            if saved_name:
                cursor.execute("INSERT INTO room_images (room_id, image_url, image_type) VALUES (%s, %s, 'normal')", (room_id, saved_name))

        # Lưu ảnh sơ đồ 2D
        saved_2d = save_uploaded_file(request.files.get('floorplan_2d'))
        if saved_2d:
            cursor.execute("INSERT INTO room_images (room_id, image_url, image_type) VALUES (%s, %s, '2d_floorplan')", (room_id, saved_2d))

        # Lưu ảnh 360 độ
        saved_360 = save_uploaded_file(request.files.get('view_360'))
        if saved_360:
            cursor.execute("INSERT INTO room_images (room_id, image_url, image_type) VALUES (%s, %s, '360_view')", (room_id, saved_360))

        conn.commit()
        cursor.close()
        conn.close()

        flash('Đăng phòng trọ thành công!', 'success')
        return redirect(url_for('home'))

    return render_template('add_room.html')

@app.route('/room/<int:room_id>')
def room_detail(room_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Lấy thông tin phòng và tên người đăng
    cursor.execute("""
        SELECT r.*, u.username AS owner_name
        FROM rooms r
        LEFT JOIN users u ON r.owner_id = u.id
        WHERE r.id = %s
    """, (room_id,))
    room = cursor.fetchone()

    if not room:
        cursor.close()
        conn.close()
        flash('Không tìm thấy phòng trọ này.', 'danger')
        return redirect(url_for('home'))

    # Lấy danh sách hình ảnh phân loại theo từng tab (thường, 2D, 360°)
    cursor.execute("SELECT image_url, image_type FROM room_images WHERE room_id = %s", (room_id,))
    images = cursor.fetchall()
    normal_images = [img['image_url'] for img in images if img['image_type'] == 'normal']
    floorplan_2d = next((img['image_url'] for img in images if img['image_type'] == '2d_floorplan'), None)
    view_360 = next((img['image_url'] for img in images if img['image_type'] == '360_view'), None)

    # Lấy danh sách đánh giá
    cursor.execute("""
        SELECT rv.*, u.username
        FROM reviews rv
        JOIN users u ON rv.user_id = u.id
        WHERE rv.room_id = %s
        ORDER BY rv.created_at DESC
    """, (room_id,))
    reviews = cursor.fetchall()
    cursor.close()
    conn.close()

    avg_rating = round(sum(r['rating'] for r in reviews) / len(reviews), 1) if reviews else None

    return render_template(
        'room_detail.html',
        room=room,
        normal_images=normal_images,
        floorplan_2d=floorplan_2d,
        view_360=view_360,
        reviews=reviews,
        avg_rating=avg_rating
    )

@app.route('/room/<int:room_id>/review', methods=['POST'])
@login_required
def add_review(room_id):
    rating = int(request.form.get('rating', 5))
    rating = max(1, min(5, rating))
    comment = request.form.get('comment', '').strip()

    if comment:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO reviews (room_id, user_id, rating, comment) VALUES (%s, %s, %s, %s)",
            (room_id, session['user_id'], rating, comment)
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash('Cảm ơn bạn đã gửi đánh giá!', 'success')

    return redirect(url_for('room_detail', room_id=room_id))

if __name__ == '__main__':
    app.run(debug=True)