import os
import uuid
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, flash, jsonify, send_from_directory, abort
)
from PIL import Image, ImageOps
from db import get_db_connection

features_bp = Blueprint("features", __name__)

CCCD_FOLDER = os.path.join("private_uploads", "cccd")
os.makedirs(CCCD_FOLDER, exist_ok=True)


def save_cccd_image(file_storage):
    """Tự động xoay đúng chiều ảnh chụp từ điện thoại và nén nhẹ về JPEG."""
    if not file_storage or not file_storage.filename:
        return None
    try:
        img = Image.open(file_storage)
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img.thumbnail((1280, 1280))
        filename = f"{uuid.uuid4().hex}.jpg"
        filepath = os.path.join(CCCD_FOLDER, filename)
        img.save(filepath, "JPEG", quality=82, optimize=True)
        return filename
    except Exception:
        return None


def count_unread_senders(user_id):
    """Đếm số người khác nhau đang có tin nhắn chưa đọc gửi tới user_id."""
    if not user_id:
        return 0
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(DISTINCT m.sender_id) FROM messages m
            JOIN conversations c ON m.conversation_id = c.id
            WHERE (c.student_id = %s OR c.landlord_id = %s)
              AND m.sender_id != %s
              AND m.is_read = 0
        """, (user_id, user_id, user_id))
        count = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        return count
    except Exception:
        return 0


@features_bp.app_context_processor
def inject_unread_count():
    uid = session.get("user_id")
    is_admin = 0
    pending_reports = 0
    if uid:
        try:
            conn = get_db_connection()
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT COALESCE(is_admin,0) AS is_admin, COALESCE(is_banned,0) AS is_banned FROM users WHERE id=%s", (uid,))
            u = cur.fetchone()
            if u and u["is_banned"]:
                session.clear()
                uid = None
            elif u:
                is_admin = int(u["is_admin"])
                session["is_admin"] = is_admin
                if is_admin:
                    cur.execute("SELECT COUNT(*) AS cnt FROM room_reports WHERE status='pending'")
                    pending_reports = cur.fetchone()["cnt"]
            cur.close()
            conn.close()
        except Exception:
            pass
    return {
        "unread_msg_count": count_unread_senders(uid),
        "is_admin": is_admin,
        "pending_report_count": pending_reports,
    }


@features_bp.route("/api/unread-count")
def api_unread_count():
    user_id = session.get("user_id")
    return jsonify({"count": count_unread_senders(user_id)})


# ================= 1. HỒ SƠ CÁ NHÂN & XÁC MINH CCCD =================

@features_bp.route("/profile", methods=["GET", "POST"])
def profile():
    user_id = session.get("user_id")
    if not user_id:
        flash("Vui lòng đăng nhập để cập nhật hồ sơ cá nhân.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        cccd_number = request.form.get("cccd_number", "").strip()

        cursor.execute("SELECT cccd_front, cccd_back FROM users WHERE id = %s", (user_id,))
        current = cursor.fetchone()

        front_file = save_cccd_image(request.files.get("cccd_front")) or current["cccd_front"]
        back_file = save_cccd_image(request.files.get("cccd_back")) or current["cccd_back"]
        is_verified = 1 if (cccd_number and front_file and back_file) else 0

        try:
            cursor.execute("""
                UPDATE users
                SET full_name = %s, phone = %s, email = %s,
                    cccd_number = %s, cccd_front = %s, cccd_back = %s,
                    is_verified = %s
                WHERE id = %s
            """, (full_name, phone, email, cccd_number, front_file, back_file, is_verified, user_id))
            conn.commit()
            flash("Đã lưu thông tin hồ sơ và ảnh CCCD thành công!", "success")
        except Exception as e:
            conn.rollback()
            flash(f"Không thể cập nhật (có thể Email đã được dùng): {e}", "danger")

        cursor.close()
        conn.close()
        return redirect(url_for("features.profile"))

    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.execute("""
        SELECT r.*,
               (SELECT image_url FROM room_images WHERE room_id = r.id AND image_type = 'normal' LIMIT 1) AS thumbnail
        FROM rooms r
        WHERE r.owner_id = %s
        ORDER BY r.created_at DESC
    """, (user_id,))
    my_rooms = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("profile.html", user=user, my_rooms=my_rooms)


@features_bp.route("/toggle-room-status/<int:room_id>", methods=["POST"])
def toggle_room_status(room_id):
    user_id = session.get("user_id")
    if not user_id:
        flash("Vui lòng đăng nhập để thực hiện thao tác này.", "warning")
        return redirect(url_for("login"))
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id, owner_id, title, COALESCE(is_available, 1) AS is_available FROM rooms WHERE id = %s", (room_id,))
    room = cur.fetchone()
    if not room or room["owner_id"] != user_id:
        cur.close()
        conn.close()
        flash("Bạn không có quyền thay đổi trạng thái phòng này.", "danger")
        return redirect(request.referrer or url_for("features.profile"))
    new_status = 0 if room["is_available"] == 1 else 1
    cur.execute("UPDATE rooms SET is_available = %s WHERE id = %s", (new_status, room_id))
    conn.commit()
    cur.close()
    conn.close()
    st_text = "Còn phòng" if new_status == 1 else "Đã cho thuê"
    flash(f"Đã chuyển trạng thái '{room['title']}' sang: {st_text}.", "success")
    return redirect(request.referrer or url_for("features.profile"))


@features_bp.route("/cccd-image/<filename>")
def get_cccd_image(filename):
    user_id = session.get("user_id")
    if not user_id:
        abort(403)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT cccd_front, cccd_back FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if not user or filename not in (user["cccd_front"], user["cccd_back"]):
        abort(403)
    return send_from_directory(CCCD_FOLDER, filename)


# ================= 2. TRÒ CHUYỆN TRỰC TIẾP CHỦ TRỌ - SINH VIÊN =================


def fmt_vn_time(dt):
    if not dt:
        return ""
    if isinstance(dt, str):
        return dt
    from datetime import timedelta, timezone
    if getattr(dt, "tzinfo", None) is None:
        dt = dt + timedelta(hours=7)
    else:
        dt = dt.astimezone(timezone(timedelta(hours=7)))
    return dt.strftime("%H:%M %d/%m")


def fmt_vn_time(dt):
    if not dt:
        return ""
    if isinstance(dt, str):
        return dt
    from datetime import timedelta, timezone
    if getattr(dt, "tzinfo", None) is None:
        dt = dt + timedelta(hours=7)
    else:
        dt = dt.astimezone(timezone(timedelta(hours=7)))
    return dt.strftime("%H:%M %d/%m")


def save_chat_image(f):
    import os, uuid
    from werkzeug.utils import secure_filename
    if not f or not getattr(f, "filename", ""):
        return None
    raw = secure_filename(f.filename) or "upload.jpg"
    ext = os.path.splitext(raw)[1].lower()
    mime = (getattr(f, "mimetype", "") or "").lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif"}:
        ext = ".jpg" if mime.startswith("image/") else ""
    if not ext:
        return None
    try:
        f.stream.seek(0)
    except Exception:
        pass
    data = f.read()
    if not data:
        return None
    folder = os.path.join("static", "uploads", "chat")
    os.makedirs(folder, exist_ok=True)
    if ext == ".gif":
        name = f"{uuid.uuid4().hex}.gif"
        with open(os.path.join(folder, name), "wb") as out:
            out.write(data)
        return name
    try:
        import io
        from PIL import Image, ImageOps
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            if im.mode == "P":
                im = im.convert("RGBA")
            bg.paste(im, mask=im.split()[-1] if im.mode in ("RGBA", "LA") else None)
            im = bg
        elif im.mode != "RGB":
            im = im.convert("RGB")
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
        im.thumbnail((1280, 1280), resample)
        name = f"{uuid.uuid4().hex}.jpg"
        im.save(os.path.join(folder, name), format="JPEG", quality=82, optimize=True)
        return name
    except Exception:
        safe_ext = ext if ext in {".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
        name = f"{uuid.uuid4().hex}{safe_ext}"
        with open(os.path.join(folder, name), "wb") as out:
            out.write(data)
        return name


@features_bp.route("/start-chat/<int:room_id>")
def start_chat(room_id):
    user_id = session.get("user_id")
    if not user_id:
        flash("Vui lòng đăng nhập để nhắn tin với chủ trọ.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM rooms WHERE id = %s", (room_id,))
    room = cursor.fetchone()
    if not room:
        cursor.close()
        conn.close()
        flash("Phòng trọ không tồn tại.", "danger")
        return redirect(url_for("home"))

    landlord_id = room.get("owner_id") or room.get("user_id")
    if landlord_id == user_id:
        cursor.close()
        conn.close()
        flash("Đây là phòng trọ do chính bạn đăng.", "info")
        return redirect(url_for("features.messages"))

    cursor.execute("""
        SELECT id FROM conversations
        WHERE room_id = %s AND student_id = %s AND landlord_id = %s
    """, (room_id, user_id, landlord_id))
    conv = cursor.fetchone()

    if conv:
        conv_id = conv["id"]
    else:
        cursor.execute("""
            INSERT INTO conversations (room_id, student_id, landlord_id)
            VALUES (%s, %s, %s)
        """, (room_id, user_id, landlord_id))
        conn.commit()
        conv_id = cursor.lastrowid

    cursor.close()
    conn.close()
    return redirect(url_for("features.messages", conv_id=conv_id))


@features_bp.route("/messages")
@features_bp.route("/messages/<int:conv_id>")
def messages(conv_id=None):
    user_id = session.get("user_id")
    if not user_id:
        flash("Vui lòng đăng nhập để xem tin nhắn.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT c.*, COALESCE(r.title, 'Phòng trọ đã gỡ') AS room_title, r.price AS room_price,
               u_stu.username AS student_name, u_stu.full_name AS student_fullname, u_stu.phone AS student_phone,
               u_lan.username AS landlord_name, u_lan.full_name AS landlord_fullname, u_lan.phone AS landlord_phone,
               (SELECT CASE WHEN content IS NOT NULL AND content != '' THEN content WHEN image_url IS NOT NULL AND image_url != '' THEN '[Hình ảnh]' ELSE '' END FROM messages WHERE conversation_id = c.id ORDER BY id DESC LIMIT 1) AS last_message,
               (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id AND sender_id != %s AND is_read = 0) AS unread_count
        FROM conversations c
        LEFT JOIN rooms r ON c.room_id = r.id
        JOIN users u_stu ON c.student_id = u_stu.id
        JOIN users u_lan ON c.landlord_id = u_lan.id
        WHERE c.student_id = %s OR c.landlord_id = %s
        ORDER BY c.updated_at DESC
    """, (user_id, user_id, user_id))
    conversations = cursor.fetchall()

    active_conv = None
    chat_messages = []

    if not conv_id and conversations:
        conv_id = conversations[0]["id"]

    if conv_id:
        for c in conversations:
            if c["id"] == conv_id:
                active_conv = c
                break

        if active_conv:
            cursor.execute("""
                UPDATE messages SET is_read = 1
                WHERE conversation_id = %s AND sender_id != %s AND is_read = 0
            """, (conv_id, user_id))
            conn.commit()
            active_conv["unread_count"] = 0

            cursor.execute("""
                SELECT m.*, u.username AS sender_name, u.full_name AS sender_fullname
                FROM messages m
                JOIN users u ON m.sender_id = u.id
                WHERE m.conversation_id = %s
                ORDER BY m.id ASC
            """, (conv_id,))
            chat_messages = cursor.fetchall()

    cursor.close()
    conn.close()
    for _m in chat_messages:
        _m["time_str"] = fmt_vn_time(_m.get("created_at"))
    for _m in chat_messages:
        _m["time_str"] = fmt_vn_time(_m.get("created_at"))
    return render_template(
        "messages.html",
        conversations=conversations,
        active_conv=active_conv,
        chat_messages=chat_messages,
        current_user_id=user_id
    )


@features_bp.route("/api/messages/<int:conv_id>")
def api_get_messages(conv_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT id FROM conversations
        WHERE id = %s AND (student_id = %s OR landlord_id = %s)
    """, (conv_id, user_id, user_id))
    if not cursor.fetchone():
        cursor.close()
        conn.close()
        return jsonify({"error": "Forbidden"}), 403

    # Đánh dấu đã xem các tin nhắn do đối phương gửi trong cuộc trò chuyện này
    cursor.execute("""
        UPDATE messages SET is_read = 1
        WHERE conversation_id = %s AND sender_id != %s AND is_read = 0
    """, (conv_id, user_id))
    conn.commit()

    cursor.execute("""
        SELECT m.id, m.sender_id, m.content, m.image_url, m.is_read, m.created_at
        FROM messages m
        WHERE m.conversation_id = %s
        ORDER BY m.id ASC
    """, (conv_id,))
    msgs = [
        {
            "id": r["id"],
            "sender_id": r["sender_id"],
            "content": r["content"] or "",
            "image_url": r.get("image_url") or "",
            "is_read": r["is_read"],
            "time_str": fmt_vn_time(r.get("created_at"))
        }
        for r in cursor.fetchall()
    ]
    cursor.close()
    conn.close()
    return jsonify({"messages": msgs, "current_user_id": user_id})


@features_bp.route("/api/send-message", methods=["POST"])
def api_send_message():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401
    if request.content_type and "multipart/form-data" in request.content_type:
        conv_id = request.form.get("conversation_id")
        content = (request.form.get("content") or "").strip()
        img = request.files.get("image")
    else:
        d = request.get_json(silent=True) or {}
        conv_id, content, img = d.get("conversation_id"), (d.get("content") or "").strip(), None
    if not conv_id or (not content and (not img or not img.filename)):
        return jsonify({"error": "Thiếu nội dung"}), 400
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id FROM conversations WHERE id=%s AND (student_id=%s OR landlord_id=%s)", (conv_id, user_id, user_id))
    if not cur.fetchone():
        cur.close()
        conn.close()
        return jsonify({"error": "Forbidden"}), 403
    saved = save_chat_image(img) if img else None
    cur.execute("INSERT INTO messages (conversation_id, sender_id, content, image_url) VALUES (%s, %s, %s, %s)", (conv_id, user_id, content, saved))
    cur.execute("UPDATE conversations SET updated_at = NOW() WHERE id = %s", (conv_id,))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"success": True})


@features_bp.route("/api/delete-message/<int:msg_id>", methods=["POST"])
def api_delete_message(msg_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id, sender_id, image_url FROM messages WHERE id = %s", (msg_id,))
    msg = cur.fetchone()
    if not msg or msg["sender_id"] != user_id:
        cur.close()
        conn.close()
        return jsonify({"error": "Forbidden"}), 403
    cur.execute("DELETE FROM messages WHERE id = %s", (msg_id,))
    conn.commit()
    cur.close()
    conn.close()
    if msg.get("image_url"):
        p = os.path.join("static", "uploads", "chat", os.path.basename(msg["image_url"]))
        if os.path.exists(p):
            try: os.remove(p)
            except Exception: pass
    return jsonify({"success": True})



# ================= 3. BÁO CÁO VI PHẠM & QUẢN TRỊ ADMIN =================

def _check_admin():
    uid = session.get("user_id")
    if not uid:
        return False
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT COALESCE(is_admin, 0) AS is_admin FROM users WHERE id = %s", (uid,))
    u = cur.fetchone()
    cur.close()
    conn.close()
    return bool(u and u["is_admin"] == 1)


@features_bp.route("/report-room/<int:room_id>", methods=["POST"])
def report_room(room_id):
    uid = session.get("user_id")
    if not uid:
        flash("Vui lòng đăng nhập để gửi báo cáo vi phạm.", "warning")
        return redirect(url_for("login"))
    reason = (request.form.get("reason") or "").strip()
    details = (request.form.get("details") or "").strip()
    if not reason:
        flash("Vui lòng chọn lý do báo cáo.", "warning")
        return redirect(url_for("room_detail", room_id=room_id))

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id, owner_id FROM rooms WHERE id = %s", (room_id,))
    room = cur.fetchone()
    if not room:
        cur.close()
        conn.close()
        abort(404)
    if room["owner_id"] == uid:
        cur.close()
        conn.close()
        flash("Bạn không thể tự báo cáo bài đăng của chính mình.", "warning")
        return redirect(url_for("room_detail", room_id=room_id))

    cur.execute("SELECT id FROM room_reports WHERE room_id=%s AND reporter_id=%s AND status='pending'", (room_id, uid))
    if cur.fetchone():
        cur.close()
        conn.close()
        flash("Bạn đã gửi báo cáo cho phòng này và đang chờ Quản trị viên xử lý.", "info")
        return redirect(url_for("room_detail", room_id=room_id))

    cur.execute(
        "INSERT INTO room_reports (room_id, reporter_id, reason, details, status) VALUES (%s, %s, %s, %s, 'pending')",
        (room_id, uid, reason, details)
    )
    conn.commit()
    cur.close()
    conn.close()
    flash("Đã gửi báo cáo vi phạm tới Quản trị viên. Cảm ơn bạn đã góp phần giữ thông tin minh bạch!", "success")
    return redirect(url_for("room_detail", room_id=room_id))


@features_bp.route("/admin")
def admin_dashboard():
    if not _check_admin():
        flash("Bạn không có quyền truy cập trang Quản trị.", "danger")
        return redirect(url_for("home"))

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT rp.*, r.title AS room_title, COALESCE(r.is_hidden,0) AS is_hidden,
               u.username AS reporter_name, owner.username AS owner_name
        FROM room_reports rp
        JOIN rooms r ON rp.room_id = r.id
        JOIN users u ON rp.reporter_id = u.id
        LEFT JOIN users owner ON r.owner_id = owner.id
        ORDER BY (rp.status = 'pending') DESC, rp.created_at DESC
    """)
    reports = cur.fetchall()

    cur.execute("""
        SELECT r.*, u.username AS owner_name,
               (SELECT COUNT(*) FROM room_reports WHERE room_id = r.id AND status = 'pending') AS pending_reports
        FROM rooms r
        LEFT JOIN users u ON r.owner_id = u.id
        ORDER BY r.created_at DESC
    """)
    rooms = cur.fetchall()

    cur.execute("SELECT id, username, full_name, email, phone, role, is_verified, COALESCE(is_admin,0) AS is_admin, COALESCE(is_banned,0) AS is_banned FROM users ORDER BY id ASC")
    users = cur.fetchall()

    stats = {
        "total_rooms": len(rooms),
        "hidden_rooms": sum(1 for r in rooms if r.get("is_hidden") == 1),
        "total_users": len(users),
        "banned_users": sum(1 for u in users if u.get("is_banned") == 1),
        "pending_reports": sum(1 for rp in reports if rp["status"] == "pending"),
    }
    cur.close()
    conn.close()
    return render_template("admin.html", reports=reports, rooms=rooms, users=users, stats=stats)


@features_bp.route("/admin/report/<int:report_id>/<action>", methods=["POST"])
def admin_handle_report(report_id, action):
    if not _check_admin():
        abort(403)
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM room_reports WHERE id = %s", (report_id,))
    rp = cur.fetchone()
    if rp:
        if action == "hide_room":
            cur.execute("UPDATE rooms SET is_hidden = 1 WHERE id = %s", (rp["room_id"],))
            cur.execute("UPDATE room_reports SET status = 'resolved' WHERE room_id = %s AND status = 'pending'", (rp["room_id"],))
            flash("Đã ẩn bài đăng vi phạm khỏi Trang chủ và chốt báo cáo.", "success")
        elif action == "dismiss":
            cur.execute("UPDATE room_reports SET status = 'dismissed' WHERE id = %s", (report_id,))
            flash("Đã bỏ qua báo cáo này.", "info")
        conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for("features.admin_dashboard"))


@features_bp.route("/admin/room/<int:room_id>/toggle-hide", methods=["POST"])
def admin_toggle_room_hide(room_id):
    if not _check_admin():
        abort(403)
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT title, COALESCE(is_hidden,0) AS is_hidden FROM rooms WHERE id=%s", (room_id,))
    r = cur.fetchone()
    if r:
        new_h = 0 if r["is_hidden"] == 1 else 1
        cur.execute("UPDATE rooms SET is_hidden = %s WHERE id = %s", (new_h, room_id))
        conn.commit()
        flash(f"Đã {'ẩn' if new_h == 1 else 'hiển thị lại'} phòng '{r['title']}'.", "success")
    cur.close()
    conn.close()
    return redirect(url_for("features.admin_dashboard"))


@features_bp.route("/admin/user/<int:target_id>/<action>", methods=["POST"])
def admin_manage_user(target_id, action):
    if not _check_admin():
        abort(403)
    if target_id == session.get("user_id"):
        flash("Không thể tự khóa hoặc tự gỡ quyền Admin của chính mình.", "warning")
        return redirect(url_for("features.admin_dashboard"))
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT username, COALESCE(is_banned,0) AS is_banned, COALESCE(is_admin,0) AS is_admin FROM users WHERE id=%s", (target_id,))
    u = cur.fetchone()
    if u:
        if action == "toggle_ban":
            nb = 0 if u["is_banned"] == 1 else 1
            cur.execute("UPDATE users SET is_banned = %s WHERE id = %s", (nb, target_id))
            flash(f"Đã {'khóa' if nb == 1 else 'mở khóa'} tài khoản {u['username']}.", "success")
        elif action == "toggle_admin":
            na = 0 if u["is_admin"] == 1 else 1
            cur.execute("UPDATE users SET is_admin = %s WHERE id = %s", (na, target_id))
            flash(f"Đã {'cấp' if na == 1 else 'gỡ'} quyền Admin cho {u['username']}.", "success")
        conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for("features.admin_dashboard"))


# ================= 4. GÓC TÌM TRỌ & CHÀO PHÒNG TRỰC TIẾP =================

@features_bp.route("/tim-tro")
def room_requests():
    district = (request.args.get("district") or "").strip()
    tier = (request.args.get("tier") or "").strip()
    stay_type = (request.args.get("stay_type") or "").strip()
    max_budget = (request.args.get("max_budget") or "").strip()
    only_open = (request.args.get("only_open") or "").strip()

    sql = """
        SELECT rq.*, u.username, u.full_name, u.role, COALESCE(u.is_verified, 0) AS is_verified
        FROM room_requests rq
        JOIN users u ON rq.user_id = u.id
        WHERE COALESCE(u.is_banned, 0) = 0
    """
    params = []
    if district:
        sql += " AND rq.area_district = %s"
        params.append(district)
    if tier in ("re", "vua", "xin"):
        sql += " AND rq.tier = %s"
        params.append(tier)
    if stay_type:
        sql += " AND rq.stay_type = %s"
        params.append(stay_type)
    if max_budget and max_budget.isdigit():
        sql += " AND rq.max_budget <= %s"
        params.append(int(max_budget))
    if only_open == "1":
        sql += " AND rq.status = 'open'"

    sql += " ORDER BY (rq.status = 'open') DESC, rq.created_at DESC"

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, tuple(params))
    reqs = cur.fetchall()

    comments_map = {}
    if reqs:
        req_ids = [r["id"] for r in reqs]
        placeholders = ",".join(["%s"] * len(req_ids))
        cur.execute(f"""
            SELECT rc.*, u.username, u.full_name, u.role, COALESCE(u.is_verified, 0) AS is_verified,
                   rm.title AS room_title, rm.price AS room_price
            FROM request_comments rc
            JOIN users u ON rc.user_id = u.id
            LEFT JOIN rooms rm ON rc.room_id = rm.id AND COALESCE(rm.is_hidden, 0) = 0
            WHERE rc.request_id IN ({placeholders})
            ORDER BY rc.created_at ASC
        """, tuple(req_ids))
        for c in cur.fetchall():
            c["time_str"] = fmt_vn_time(c.get("created_at"))
            comments_map.setdefault(c["request_id"], []).append(c)

    for r in reqs:
        r["time_str"] = fmt_vn_time(r.get("created_at"))
        r["comments"] = comments_map.get(r["id"], [])

    my_rooms = []
    uid = session.get("user_id")
    if uid:
        cur.execute("""
            SELECT id, title, price FROM rooms
            WHERE owner_id = %s AND COALESCE(is_hidden, 0) = 0
            ORDER BY COALESCE(is_available, 1) DESC, created_at DESC
        """, (uid,))
        my_rooms = cur.fetchall()

    cur.close()
    conn.close()
    return render_template(
        "room_requests.html",
        requests=reqs,
        my_rooms=my_rooms,
        selected_district=district,
        selected_tier=tier,
        selected_stay=stay_type,
        max_budget=max_budget,
        only_open=only_open,
    )


@features_bp.route("/tim-tro/create", methods=["POST"])
def create_room_request():
    uid = session.get("user_id")
    if not uid:
        flash("Vui lòng đăng nhập để đăng tin tìm trọ.", "warning")
        return redirect(url_for("login"))

    title = (request.form.get("title") or "").strip()
    area_district = (request.form.get("area_district") or "").strip()
    tier = (request.form.get("tier") or "vua").strip()
    raw_budget = (request.form.get("max_budget") or "").strip()
    stay_type = (request.form.get("stay_type") or "Ở riêng").strip()
    move_in_date = (request.form.get("move_in_date") or "").strip()
    description = (request.form.get("description") or "").strip()

    if tier not in ("re", "vua", "xin"):
        tier = "vua"
    if not title or not area_district or not raw_budget.isdigit():
        flash("Vui lòng nhập đầy đủ tiêu đề, khu vực và ngân sách tối đa hợp lệ.", "warning")
        return redirect(url_for("features.room_requests"))

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO room_requests (user_id, title, area_district, tier, max_budget, stay_type, move_in_date, description)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (uid, title, area_district, tier, int(raw_budget), stay_type, move_in_date, description))
    conn.commit()
    cur.close()
    conn.close()
    flash("Đã đăng tin tìm trọ thành công!", "success")
    return redirect(url_for("features.room_requests"))


@features_bp.route("/tim-tro/<int:req_id>/comment", methods=["POST"])
def comment_room_request(req_id):
    uid = session.get("user_id")
    if not uid:
        flash("Vui lòng đăng nhập để bình luận hoặc chào phòng.", "warning")
        return redirect(url_for("login"))

    comment = (request.form.get("comment") or "").strip()
    raw_room_id = (request.form.get("room_id") or "").strip()
    if not comment:
        flash("Vui lòng nhập nội dung bình luận.", "warning")
        return redirect(url_for("features.room_requests"))

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    valid_room_id = None
    if raw_room_id.isdigit():
        cur.execute("SELECT id FROM rooms WHERE id = %s AND owner_id = %s", (int(raw_room_id), uid))
        if cur.fetchone():
            valid_room_id = int(raw_room_id)

    cur.execute(
        "INSERT INTO request_comments (request_id, user_id, room_id, comment) VALUES (%s, %s, %s, %s)",
        (req_id, uid, valid_room_id, comment)
    )
    conn.commit()
    cur.close()
    conn.close()
    flash("Đã gửi bình luận!", "success")
    return redirect(url_for("features.room_requests") + f"#req-{req_id}")


@features_bp.route("/tim-tro/<int:req_id>/toggle-status", methods=["POST"])
def toggle_request_status(req_id):
    uid = session.get("user_id")
    if not uid:
        abort(403)
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT user_id, status FROM room_requests WHERE id = %s", (req_id,))
    rq = cur.fetchone()
    if not rq or (rq["user_id"] != uid and not _check_admin()):
        cur.close()
        conn.close()
        abort(403)
    new_st = "found" if rq["status"] == "open" else "open"
    cur.execute("UPDATE room_requests SET status = %s WHERE id = %s", (new_st, req_id))
    conn.commit()
    cur.close()
    conn.close()
    flash("Đã cập nhật trạng thái tin tìm trọ.", "success")
    return redirect(url_for("features.room_requests") + f"#req-{req_id}")


@features_bp.route("/tim-tro/<int:req_id>/delete", methods=["POST"])
def delete_room_request(req_id):
    uid = session.get("user_id")
    if not uid:
        abort(403)
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT user_id FROM room_requests WHERE id = %s", (req_id,))
    rq = cur.fetchone()
    if not rq or (rq["user_id"] != uid and not _check_admin()):
        cur.close()
        conn.close()
        abort(403)
    cur.execute("DELETE FROM room_requests WHERE id = %s", (req_id,))
    conn.commit()
    cur.close()
    conn.close()
    flash("Đã xóa tin tìm trọ.", "info")
    return redirect(url_for("features.room_requests"))


@features_bp.route("/tim-tro/<int:req_id>/chat")
def chat_with_requester(req_id):
    uid = session.get("user_id")
    if not uid:
        flash("Vui lòng đăng nhập để nhắn tin trực tiếp.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM room_requests WHERE id = %s", (req_id,))
    rq = cur.fetchone()
    if not rq:
        cur.close()
        conn.close()
        flash("Tin tìm trọ không tồn tại.", "danger")
        return redirect(url_for("features.room_requests"))

    target_uid = rq["user_id"]
    if target_uid == uid:
        cur.close()
        conn.close()
        flash("Đây là tin tìm trọ của chính bạn.", "info")
        return redirect(url_for("features.room_requests"))

    # Uu tien gan phong cua chu tro (neu co) de mo dung hoi thoai
    cur.execute("""
        SELECT id FROM rooms
        WHERE owner_id = %s AND COALESCE(is_hidden, 0) = 0
        ORDER BY COALESCE(is_available, 1) DESC, created_at DESC LIMIT 1
    """, (uid,))
    own_room = cur.fetchone()
    if not own_room:
        cur.execute("SELECT id FROM rooms ORDER BY id ASC LIMIT 1")
        own_room = cur.fetchone()
    if not own_room:
        cur.close()
        conn.close()
        flash("Hệ thống chưa có phòng mẫu để khởi tạo hội thoại.", "warning")
        return redirect(url_for("features.room_requests"))

    room_id = own_room["id"]
    cur.execute("""
        SELECT id FROM conversations
        WHERE room_id = %s AND student_id = %s AND landlord_id = %s
    """, (room_id, target_uid, uid))
    conv = cur.fetchone()

    is_new = False
    if conv:
        conv_id = conv["id"]
    else:
        cur.execute("""
            INSERT INTO conversations (room_id, student_id, landlord_id)
            VALUES (%s, %s, %s)
        """, (room_id, target_uid, uid))
        conn.commit()
        conv_id = cur.lastrowid
        is_new = True

    if is_new:
        try:
            cur.execute("DESCRIBE messages")
            mcols = [r["Field"] for r in cur.fetchall()]
            txt_col = next((c for c in ("content", "message", "body", "text") if c in mcols), None)
            if txt_col and "conversation_id" in mcols and "sender_id" in mcols:
                intro = f"[Góc tìm trọ: {rq['title']}] Chào bạn, mình thấy tin tìm trọ của bạn và muốn trao đổi chi tiết!"
                cur.execute(
                    f"INSERT INTO messages (conversation_id, sender_id, {txt_col}) VALUES (%s, %s, %s)",
                    (conv_id, uid, intro)
                )
                conn.commit()
        except Exception:
            pass

    cur.close()
    conn.close()
    return redirect(url_for("features.messages", conv_id=conv_id))
