import os
import re
import uuid
import requests
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from db import get_db_connection

load_dotenv()

app = Flask(__name__)
from features import features_bp
app.register_blueprint(features_bp)
app.secret_key = os.getenv('SECRET_KEY', 'dev_key')

UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

HANOI_AREAS = {
    'Khu vực Nội thành': {
        'Nam Từ Liêm': (21.0169, 105.7634),
        'Bắc Từ Liêm': (21.0715, 105.7582),
        'Cầu Giấy': (21.0362, 105.7906),
        'Thanh Xuân': (20.9938, 105.8114),
        'Hà Đông': (20.9719, 105.7788),
        'Đống Đa': (21.0181, 105.8299),
        'Ba Đình': (21.0338, 105.8260),
        'Hai Bà Trưng': (21.0091, 105.8548),
        'Hoàn Kiếm': (21.0285, 105.8542),
        'Tây Hồ': (21.0695, 105.8235),
        'Hoàng Mai': (20.9762, 105.8530),
        'Long Biên': (21.0367, 105.8950),
    },
    'Ngoại thành & Khu vực lân cận': {
        'Hòa Lạc': (21.0130, 105.5260),
        'Thạch Thất': (21.0458, 105.5655),
        'Hoài Đức': (21.0268, 105.7126),
        'Thanh Trì': (20.9422, 105.8473),
        'Gia Lâm': (21.0217, 105.9437),
        'Đông Anh': (21.1376, 105.8479),
        'Đan Phượng': (21.0914, 105.6673),
        'Quốc Oai': (20.9906, 105.6406),
        'Chương Mỹ': (20.9221, 105.7024),
        'Thanh Oai': (20.8588, 105.7720),
        'Thường Tín': (20.8697, 105.8626),
        'Sóc Sơn': (21.2582, 105.8488),
        'Mê Linh': (21.1795, 105.7219),
        'Sơn Tây': (21.1388, 105.5055),
        'Phúc Thọ': (21.1045, 105.5625),
        'Ba Vì': (21.1995, 105.4240),
        'Phú Xuyên': (20.7355, 105.9135),
        'Ứng Hòa': (20.7285, 105.7745),
        'Mỹ Đức': (20.6885, 105.7365),
    }
}

AREA_COORDS = {name: coords for group in HANOI_AREAS.values() for name, coords in group.items()}

@app.context_processor
def inject_hanoi_areas():
    return dict(hanoi_areas=HANOI_AREAS, area_coords=AREA_COORDS)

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

def get_coordinates(address, district):
    # 1. Nếu người dùng dán thẳng tọa độ (VD: 20.9468, 105.7562) hoặc link Google Maps
    coord_match = re.search(r'@?(-?\d{1,2}\.\d{4,})\s*,\s*(-?\d{2,3}\.\d{4,})', address)
    if coord_match:
        lat, lon = float(coord_match.group(1)), float(coord_match.group(2))
        if 20.55 <= lat <= 21.40 and 105.28 <= lon <= 106.05:
            return lat, lon, True

    # Lấy tọa độ tâm Quận/Huyện để khóa vùng tìm kiếm
    d_lat, d_lon = AREA_COORDS.get(district, (21.0315, 105.7689))
    max_deg = 0.14 if district in HANOI_AREAS.get('Khu vực Nội thành', {}) else 0.28

    def is_near_district(lat, lon):
        if not (20.55 <= lat <= 21.40 and 105.28 <= lon <= 106.05):
            return False
        dist_deg = ((lat - d_lat) ** 2 + (lon - d_lon) ** 2) ** 0.5
        return dist_deg <= max_deg

    # Bóc tách số nhà, ngách, ngõ để lấy tên phố/đường chuẩn
    no_house = re.sub(r'(?i)^\s*(?:số|sn|nhà)?\s*[0-9]+[a-zA-Z0-9/-]*[,\s]+', '', address).strip()
    no_ngach = re.sub(r'(?i)\bngách\s*[0-9a-zA-Z/-]+[,\s]*', '', no_house).strip()
    no_ngo = re.sub(r'(?i)\bngõ\s*[0-9a-zA-Z/-]+[,\s]*', '', no_ngach).strip()

    street_variants = list(dict.fromkeys([
        q for q in [address, no_house, no_ngach, no_ngo] if q
    ]))

    # 2. Tìm qua Photon (dữ liệu đường/phố Việt Nam rất chi tiết, ưu tiên gần tâm quận)
    for st in street_variants:
        try:
            p_resp = requests.get(
                "https://photon.komoot.io/api/",
                params={
                    'q': f"{st}, {district}, Hà Nội",
                    'lat': d_lat,
                    'lon': d_lon,
                    'limit': 5
                },
                timeout=5
            )
            for feat in p_resp.json().get('features', []):
                lon, lat = feat['geometry']['coordinates']
                if is_near_district(float(lat), float(lon)):
                    return float(lat), float(lon), True
        except Exception:
            pass

    # 3. Dự phòng bằng ArcGIS có khóa tâm Quận/Huyện
    for st in street_variants:
        try:
            arc_resp = requests.get(
                "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates",
                params={
                    'SingleLine': f"{st}, {district}, Hà Nội, Vietnam",
                    'location': f"{d_lon},{d_lat}",
                    'countryCode': 'VNM',
                    'maxLocations': 5,
                    'f': 'json'
                },
                timeout=5
            )
            for cand in arc_resp.json().get('candidates', []):
                if cand.get('score', 0) >= 75:
                    loc = cand['location']
                    lat, lon = float(loc['y']), float(loc['x'])
                    if is_near_district(lat, lon):
                        return lat, lon, True
        except Exception:
            pass

    return d_lat, d_lon, False

@app.route('/api/geocode')
def api_geocode():
    address = request.args.get('address', '').strip()
    district = request.args.get('district', '').strip()
    lat, lon, is_exact = get_coordinates(address, district)
    return {'lat': lat, 'lon': lon, 'is_exact': is_exact}

@app.route('/')
def home():
    district = request.args.get('district', '').strip()
    tier = request.args.get('tier', '').strip()
    max_price = request.args.get('max_price', '').strip()
    only_available = request.args.get('only_available', '').strip()

    query = """
        SELECT r.*,
               (SELECT image_url FROM room_images WHERE room_id = r.id AND image_type = 'normal' LIMIT 1) AS thumbnail,
               (SELECT ROUND(AVG(rating), 1) FROM reviews WHERE room_id = r.id) AS avg_rating,
               (SELECT COUNT(*) FROM reviews WHERE room_id = r.id) AS review_count
        FROM rooms r
        WHERE COALESCE(r.is_hidden, 0) = 0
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

    if only_available == '1':
        query += " AND COALESCE(r.is_available, 1) = 1"
    query += " ORDER BY COALESCE(r.is_available, 1) DESC, r.created_at DESC"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, tuple(params))
    rooms = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template('index.html', rooms=rooms, selected_district=district, selected_tier=tier, max_price=max_price, only_available=only_available)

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
            if user.get('is_banned'):
                flash('Tài khoản của bạn đã bị khóa do vi phạm quy định hệ thống.', 'danger')
                return render_template('login.html')
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['is_admin'] = int(user.get('is_admin') or 0)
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
        description = request.form['description'].strip()

        lat_str = request.form.get('latitude', '').strip()
        lon_str = request.form.get('longitude', '').strip()
        if lat_str and lon_str:
            latitude = float(lat_str)
            longitude = float(lon_str)
        else:
            latitude, longitude, _ = get_coordinates(address, area_district)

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

        flash('Đăng phòng thành công! Đã định vị tọa độ trên bản đồ.', 'success')
        return redirect(url_for('home'))

    return render_template('add_room.html')

@app.route('/delete-room/<int:room_id>', methods=['POST'])
@login_required
def delete_room(room_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM rooms WHERE id = %s AND owner_id = %s",
        (room_id, session['user_id'])
    )
    room = cursor.fetchone()

    if not room:
        cursor.close()
        conn.close()
        flash('Bạn không có quyền xóa phòng này hoặc phòng không tồn tại!', 'danger')
        return redirect(url_for('home'))

    cursor.execute("SELECT image_url FROM room_images WHERE room_id = %s", (room_id,))
    images = cursor.fetchall()
    for img in images:
        filename = img['image_url'] if isinstance(img, dict) else img[0]
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(file_path):
            os.remove(file_path)

    cursor.execute("DELETE FROM room_images WHERE room_id = %s", (room_id,))
    try:
        cursor.execute("DELETE FROM reviews WHERE room_id = %s", (room_id,))
    except Exception:
        pass
    cursor.execute("DELETE FROM rooms WHERE id = %s", (room_id,))

    conn.commit()
    cursor.close()
    conn.close()

    flash('Đã xóa tin phòng trọ thành công!', 'success')
    return redirect(url_for('home'))

@app.route('/edit-room/<int:room_id>', methods=['GET', 'POST'])
@login_required
def edit_room(room_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
    except TypeError:
        cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM rooms WHERE id = %s AND owner_id = %s",
        (room_id, session['user_id'])
    )
    room = cursor.fetchone()

    if not room:
        cursor.close()
        conn.close()
        flash('Bạn không có quyền sửa phòng này hoặc phòng không tồn tại!', 'danger')
        return redirect(url_for('home'))

    if request.method == 'POST':
        title = request.form['title'].strip()
        price = int(request.form['price'])
        tier = request.form['tier']
        area_district = request.form['area_district']
        address = request.form['address'].strip()
        description = request.form['description'].strip()

        lat_str = request.form.get('latitude', '').strip()
        lon_str = request.form.get('longitude', '').strip()
        if lat_str and lon_str:
            latitude = float(lat_str)
            longitude = float(lon_str)
        else:
            latitude, longitude, _ = get_coordinates(address, area_district)

        cursor.execute("""
            UPDATE rooms
            SET title = %s, price = %s, tier = %s, area_district = %s,
                address = %s, latitude = %s, longitude = %s, description = %s
            WHERE id = %s AND owner_id = %s
        """, (title, price, tier, area_district, address, latitude, longitude, description, room_id, session['user_id']))

        for f in request.files.getlist('normal_images'):
            saved_name = save_uploaded_file(f)
            if saved_name:
                cursor.execute(
                    "INSERT INTO room_images (room_id, image_url, image_type) VALUES (%s, %s, 'normal')",
                    (room_id, saved_name)
                )

        saved_2d = save_uploaded_file(request.files.get('floorplan_2d'))
        if saved_2d:
            cursor.execute("SELECT image_url FROM room_images WHERE room_id = %s AND image_type = '2d_floorplan'", (room_id,))
            for old in cursor.fetchall():
                old_path = os.path.join(app.config['UPLOAD_FOLDER'], old['image_url'])
                if os.path.exists(old_path):
                    os.remove(old_path)
            cursor.execute("DELETE FROM room_images WHERE room_id = %s AND image_type = '2d_floorplan'", (room_id,))
            cursor.execute("INSERT INTO room_images (room_id, image_url, image_type) VALUES (%s, %s, '2d_floorplan')", (room_id, saved_2d))

        saved_360 = save_uploaded_file(request.files.get('view_360'))
        if saved_360:
            cursor.execute("SELECT image_url FROM room_images WHERE room_id = %s AND image_type = '360_view'", (room_id,))
            for old in cursor.fetchall():
                old_path = os.path.join(app.config['UPLOAD_FOLDER'], old['image_url'])
                if os.path.exists(old_path):
                    os.remove(old_path)
            cursor.execute("DELETE FROM room_images WHERE room_id = %s AND image_type = '360_view'", (room_id,))
            cursor.execute("INSERT INTO room_images (room_id, image_url, image_type) VALUES (%s, %s, '360_view')", (room_id, saved_360))

        conn.commit()
        cursor.close()
        conn.close()

        flash('Cập nhật thông tin phòng trọ thành công!', 'success')
        return redirect(url_for('room_detail', room_id=room_id))

    cursor.close()
    conn.close()
    return render_template('edit_room.html', room=room)

@app.route('/room/<int:room_id>')
def room_detail(room_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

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

    cursor.execute("SELECT image_url, image_type FROM room_images WHERE room_id = %s", (room_id,))
    images = cursor.fetchall()
    normal_images = [img['image_url'] for img in images if img['image_type'] == 'normal']
    floorplan_2d = next((img['image_url'] for img in images if img['image_type'] == '2d_floorplan'), None)
    view_360 = next((img['image_url'] for img in images if img['image_type'] == '360_view'), None)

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