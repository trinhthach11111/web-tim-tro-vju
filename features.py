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
    return {"unread_msg_count": count_unread_senders(session.get("user_id"))}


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
    cursor.close()
    conn.close()
    return render_template("profile.html", user=user)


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


def save_chat_image(f):
    if not f or not getattr(f, "filename", ""):
        return None
    ext = os.path.splitext(secure_filename(f.filename))[1].lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        ext = ".jpg" if (getattr(f, "mimetype", "") or "").startswith("image/") else ""
    if not ext:
        return None
    folder = os.path.join("static", "uploads", "chat")
    os.makedirs(folder, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    f.save(os.path.join(folder, name))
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
        SELECT c.*, r.title AS room_title, r.price AS room_price,
               u_stu.username AS student_name, u_stu.full_name AS student_fullname, u_stu.phone AS student_phone,
               u_lan.username AS landlord_name, u_lan.full_name AS landlord_fullname, u_lan.phone AS landlord_phone,
               (SELECT CASE WHEN content IS NOT NULL AND content != '' THEN content WHEN image_url IS NOT NULL AND image_url != '' THEN '[Hình ảnh]' ELSE '' END FROM messages WHERE conversation_id = c.id ORDER BY id DESC LIMIT 1) AS last_message,
               (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id AND sender_id != %s AND is_read = 0) AS unread_count
        FROM conversations c
        JOIN rooms r ON c.room_id = r.id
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
        SELECT m.id, m.sender_id, m.content, m.is_read, m.created_at
        FROM messages m
        WHERE m.conversation_id = %s
        ORDER BY m.id ASC
    """, (conv_id,))
    msgs = [
        {
            "id": r["id"],
            "sender_id": r["sender_id"],
            "content": r["content"] or "", "image_url": r.get("image_url") or "",
            "is_read": r["is_read"],
            "time_str": r["created_at"].strftime("%H:%M %d/%m") if r.get("created_at") else ""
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
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"success": True})

