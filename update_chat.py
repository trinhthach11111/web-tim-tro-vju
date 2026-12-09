import os

# 1. Ngan xoa day chuyen tin nhan khi phong tro bi xoa
try:
    from db import get_db_connection
    db = get_db_connection()
    cur = db.cursor()
    cur.execute("""
        SELECT CONSTRAINT_NAME FROM information_schema.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'conversations'
          AND COLUMN_NAME = 'room_id' AND REFERENCED_TABLE_NAME = 'rooms'
    """)
    for (fk_name,) in cur.fetchall():
        cur.execute(f"ALTER TABLE conversations DROP FOREIGN KEY `{fk_name}`")
    cur.execute("ALTER TABLE conversations MODIFY room_id INT NULL")
    cur.execute("""
        ALTER TABLE conversations ADD CONSTRAINT fk_conv_room_keep
        FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE SET NULL
    """)
    db.commit()
    cur.close()
    db.close()
    print("DB_KEEP_HISTORY_OK")
except Exception as e:
    print("DB_FK_NOTE:", e)

# 2. Cap nhat features.py (gio VN UTC+7, hien anh, nen anh, xoa tin nhan chu dong)
with open("features.py", "r", encoding="utf-8") as f:
    c = f.read()

old_save = '''def save_chat_image(f):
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
    return name'''

new_save = '''def fmt_vn_time(dt):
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
    if not f or not getattr(f, "filename", ""):
        return None
    raw_name = secure_filename(f.filename) or "upload.jpg"
    ext = os.path.splitext(raw_name)[1].lower()
    mime = (getattr(f, "mimetype", "") or "").lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif"}:
        if mime.startswith("image/"):
            ext = ".jpg"
        else:
            return None
    folder = os.path.join("static", "uploads", "chat")
    os.makedirs(folder, exist_ok=True)
    if ext == ".gif":
        name = f"{uuid.uuid4().hex}.gif"
        f.save(os.path.join(folder, name))
        return name
    try:
        from PIL import Image, ImageOps
        f.stream.seek(0)
        with Image.open(f.stream) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", im.size, (255, 255, 255))
                if im.mode == "P":
                    im = im.convert("RGBA")
                bg.paste(im, mask=im.split()[-1] if im.mode in ("RGBA", "LA") else None)
                im = bg
            elif im.mode != "RGB":
                im = im.convert("RGB")
            im.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            name = f"{uuid.uuid4().hex}.jpg"
            im.save(os.path.join(folder, name), format="JPEG", quality=82, optimize=True)
            return name
    except Exception:
        fallback_ext = ext if ext in {".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
        name = f"{uuid.uuid4().hex}{fallback_ext}"
        f.stream.seek(0)
        f.save(os.path.join(folder, name))
        return name'''

old_query = '''    cursor.execute("""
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
    """, (user_id, user_id, user_id))'''

new_query = '''    cursor.execute("""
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
    """, (user_id, user_id, user_id))'''

old_render = '''    return render_template(
        "messages.html",'''

new_render = '''    for _m in chat_messages:
        _m["time_str"] = fmt_vn_time(_m.get("created_at"))
    return render_template(
        "messages.html",'''

old_api = '''    cursor.execute("""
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
    ]'''

new_api = '''    cursor.execute("""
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
    ]'''

old_send_end = '''    cur.execute("INSERT INTO messages (conversation_id, sender_id, content, image_url) VALUES (%s, %s, %s, %s)", (conv_id, user_id, content, saved))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"success": True})'''

new_send_end = '''    cur.execute("INSERT INTO messages (conversation_id, sender_id, content, image_url) VALUES (%s, %s, %s, %s)", (conv_id, user_id, content, saved))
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
        img_path = os.path.join("static", "uploads", "chat", os.path.basename(msg["image_url"]))
        if os.path.exists(img_path):
            try:
                os.remove(img_path)
            except Exception:
                pass
    return jsonify({"success": True})'''

assert old_save in c, "Khong tim thay save_chat_image"
assert old_query in c, "Khong tim thay query conversations"
assert old_render in c, "Khong tim thay render_template"
assert old_api in c, "Khong tim thay api_get_messages"
assert old_send_end in c, "Khong tim thay api_send_message"

c = (c.replace(old_save, new_save, 1)
      .replace(old_query, new_query, 1)
      .replace(old_render, new_render, 1)
      .replace(old_api, new_api, 1)
      .replace(old_send_end, new_send_end, 1))

with open("features.py", "w", encoding="utf-8") as f:
    f.write(c)

# 3. Cap nhat templates/messages.html
html = '''{% extends "base.html" %}
{% block content %}
<div class="container py-4">
  <div class="card shadow-sm border-0" style="min-height: 72vh;">
    <div class="row g-0 h-100">
      <!-- Cột trái: Danh sách người nhắn -->
      <div class="col-md-4 border-end bg-light">
        <div class="p-3 border-bottom bg-white fw-bold d-flex justify-content-between align-items-center">
          <span>Hộp thư trao đổi thuê trọ</span>
          <span class="badge bg-secondary">{{ conversations|length }} người</span>
        </div>
        <div class="list-group list-group-flush" style="max-height: 65vh; overflow-y: auto;">
          {% if conversations %}
            {% for c in conversations %}
              {% set is_student = (c.student_id == current_user_id) %}
              {% set partner_name = (c.landlord_fullname or c.landlord_name) if is_student else (c.student_fullname or c.student_name) %}
              {% set partner_role = 'Chủ trọ' if is_student else 'Sinh viên' %}
              <a href="{{ url_for('features.messages', conv_id=c.id) }}"
                 class="list-group-item list-group-item-action py-3 {{ 'active' if active_conv and active_conv.id == c.id else '' }}">
                <div class="d-flex justify-content-between align-items-center">
                  <span class="fw-semibold">{{ partner_name }} <small class="opacity-75">({{ partner_role }})</small></span>
                  {% if c.unread_count > 0 %}
                    <span class="badge bg-danger rounded-pill">Mới</span>
                  {% endif %}
                </div>
                <div class="small text-truncate mt-1 opacity-75">Phòng: {{ c.room_title }}</div>
                <div class="small text-truncate mt-1 fst-italic opacity-75">
                  {{ c.last_message or 'Chưa có tin nhắn nào...' }}
                </div>
              </a>
            {% endfor %}
          {% else %}
            <div class="p-4 text-center text-muted small">
              Chưa có cuộc trò chuyện nào.<br>Hãy mở một phòng trọ và bấm <b>"Nhắn tin trực tiếp với chủ trọ"</b> để bắt đầu.
            </div>
          {% endif %}
        </div>
      </div>

      <!-- Cột phải: Khung nội dung chat -->
      <div class="col-md-8 d-flex flex-column">
        {% if active_conv %}
          {% set is_student = (active_conv.student_id == current_user_id) %}
          {% set partner_name = (active_conv.landlord_fullname or active_conv.landlord_name) if is_student else (active_conv.student_fullname or active_conv.student_name) %}
          {% set partner_phone = active_conv.landlord_phone if is_student else active_conv.student_phone %}

          <div class="p-3 border-bottom bg-white d-flex justify-content-between align-items-center flex-wrap gap-2">
            <div>
              <div class="fw-bold">{{ partner_name }}
                {% if partner_phone %}
                  <span class="badge bg-light text-dark border ms-1">SĐT: {{ partner_phone }}</span>
                {% endif %}
              </div>
              <div class="small text-muted">
                Đang trao đổi về:
                {% if active_conv.room_id %}
                  <a href="{{ url_for('room_detail', room_id=active_conv.room_id) }}" class="text-decoration-none">
                    {{ active_conv.room_title }}
                  </a>
                {% else %}
                  <span>{{ active_conv.room_title }}</span>
                {% endif %}
              </div>
            </div>
          </div>

          <div id="chatBox" class="p-3 flex-grow-1" style="height: 48vh; overflow-y: auto; background: #f8f9fa;">
            {% for m in chat_messages %}
              {% set is_me = (m.sender_id == current_user_id) %}
              <div class="d-flex flex-column mb-2 {{ 'align-items-end' if is_me else 'align-items-start' }}">
                <div class="px-3 py-2 rounded-3 shadow-sm {{ 'bg-primary text-white' if is_me else 'bg-white text-dark border' }}"
                     style="max-width: min(78%, 340px);">
                  {% if m.image_url %}
                    <img src="{{ url_for('static', filename='uploads/chat/' + m.image_url) }}"
                         class="img-fluid rounded-2 mb-1 d-block"
                         style="max-height: 220px; width: auto; max-width: 100%; cursor: zoom-in;"
                         onclick="openChatImg(this.src)">
                  {% endif %}
                  {% if m.content %}
                    <div style="white-space:pre-wrap;word-break:break-word;">{{ m.content }}</div>
                  {% endif %}
                  <div class="text-end mt-1" style="font-size: 0.7rem; opacity: 0.75;">
                    {{ m.time_str or '' }}
                  </div>
                </div>
                {% if is_me %}
                  <div class="d-flex align-items-center gap-2 mt-1 px-1">
                    <small class="{{ 'text-primary fw-semibold' if m.is_read else 'text-muted' }}" style="font-size: 0.72rem;">
                      {% if m.is_read %}
                        <i class="bi bi-check2-all"></i> Đã xem
                      {% else %}
                        <i class="bi bi-check2"></i> Đã gửi
                      {% endif %}
                    </small>
                    <button type="button" class="btn btn-link btn-sm p-0 text-danger text-decoration-none" style="font-size: 0.72rem;" onclick="delMsg({{ m.id }})">Xóa</button>
                  </div>
                {% endif %}
              </div>
            {% endfor %}
          </div>

          <div id="chatPrevBar" class="px-3 py-2 border-top bg-light d-none align-items-center justify-content-between">
            <div class="d-flex align-items-center gap-2">
              <img id="chatPrevImg" src="" class="rounded border" style="height:50px;width:50px;object-fit:cover;">
              <small id="chatPrevMeta" class="text-muted"></small>
            </div>
            <button type="button" id="btnDelPrev" class="btn btn-sm btn-outline-danger">Hủy ảnh</button>
          </div>
          <form id="chatForm" class="p-2 p-sm-3 border-top bg-white d-flex align-items-center gap-2">
            <input type="file" id="chatCam" accept="image/*" capture="environment" data-no-global="1" class="d-none">
            <input type="file" id="chatGal" accept="image/*" data-no-global="1" class="d-none">
            <button type="button" id="btnCam" class="btn btn-outline-secondary px-2 px-sm-3" title="Chụp ảnh"><i class="bi bi-camera-fill"></i></button>
            <button type="button" id="btnGal" class="btn btn-outline-secondary px-2 px-sm-3" title="Chọn ảnh"><i class="bi bi-image"></i></button>
            <input type="text" id="msgInput" class="form-control" placeholder="Nhập tin nhắn hoặc chú thích ảnh..." autocomplete="off">
            <button type="submit" id="btnSend" class="btn btn-primary px-3 px-sm-4 flex-shrink-0">Gửi</button>
          </form>
          <div id="chatModal" class="d-none position-fixed top-0 start-0 w-100 h-100 align-items-center justify-content-center" style="background:rgba(15,23,42,.88);z-index:1080;" onclick="this.classList.replace('d-flex','d-none')">
            <img id="chatModalImg" src="" class="rounded shadow-lg" style="max-width:92vw;max-height:88vh;object-fit:contain;">
          </div>

          <script>
const convId = {{ active_conv.id }}, currentUserId = {{ current_user_id }}, chatBox = document.getElementById("chatBox");
chatBox.scrollTop = chatBox.scrollHeight;
let pickedImg = null, isPicking = false, lastSig = "";

function openChatImg(src) {
  document.getElementById("chatModalImg").src = src;
  document.getElementById("chatModal").classList.replace("d-none", "d-flex");
}

function esc(t) {
  const d = document.createElement("div");
  d.textContent = t;
  return d.innerHTML;
}

function shrinkImg(file) {
  return new Promise(res => {
    if (!file || !file.type.startsWith("image/") || file.size < 350 * 1024) return res(file);
    let doneFlag = false;
    const finish = r => { if (!doneFlag) { doneFlag = true; res(r); } };
    setTimeout(() => finish(file), 4500);
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      try {
        const maxSide = 1280;
        let w = img.naturalWidth || img.width, h = img.naturalHeight || img.height;
        if (w > maxSide || h > maxSide) {
          if (w >= h) { h = Math.round(h * maxSide / w); w = maxSide; }
          else { w = Math.round(w * maxSide / h); h = maxSide; }
        }
        const c = document.createElement("canvas");
        c.width = w; c.height = h;
        c.getContext("2d").drawImage(img, 0, 0, w, h);
        URL.revokeObjectURL(url);
        c.toBlob(bl => finish(bl ? new File([bl], "chat.jpg", { type: "image/jpeg" }) : file), "image/jpeg", 0.8);
      } catch (e) {
        URL.revokeObjectURL(url);
        finish(file);
      }
    };
    img.onerror = () => { URL.revokeObjectURL(url); finish(file); };
    img.src = url;
  });
}

async function onPick(inp) {
  const f = inp.files && inp.files[0];
  if (!f) return;
  isPicking = true;
  const btn = document.getElementById("btnSend");
  const bar = document.getElementById("chatPrevBar");
  const meta = document.getElementById("chatPrevMeta");
  btn.disabled = true;
  bar.classList.replace("d-none", "d-flex");
  meta.textContent = "Đang tối ưu ảnh...";
  try {
    pickedImg = await shrinkImg(f);
    document.getElementById("chatPrevImg").src = URL.createObjectURL(pickedImg);
    meta.textContent = Math.max(1, Math.round(pickedImg.size / 1024)) + " KB";
  } finally {
    inp.value = "";
    isPicking = false;
    btn.disabled = false;
  }
}

async function delMsg(id) {
  if (!confirm("Bạn có chắc muốn xóa tin nhắn này?")) return;
  const res = await fetch(`/api/delete-message/${id}`, { method: "POST" });
  if (res.ok) await loadMessages(true);
}

document.getElementById("btnCam").onclick = () => document.getElementById("chatCam").click();
document.getElementById("btnGal").onclick = () => document.getElementById("chatGal").click();
document.getElementById("chatCam").onchange = e => onPick(e.target);
document.getElementById("chatGal").onchange = e => onPick(e.target);
document.getElementById("btnDelPrev").onclick = () => {
  pickedImg = null;
  document.getElementById("chatPrevBar").classList.replace("d-flex", "d-none");
};

async function loadMessages(force = false) {
  try {
    const res = await fetch(`/api/messages/${convId}`, { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();
    const sig = JSON.stringify(data.messages);
    if (sig === lastSig && !force) return;
    lastSig = sig;
    const atBot = force || (chatBox.scrollHeight - chatBox.scrollTop <= chatBox.clientHeight + 90);
    chatBox.innerHTML = data.messages.map(m => {
      const me = m.sender_id === currentUserId;
      const img = (m.image_url || "").replace(/[^a-zA-Z0-9._-]/g, "");
      const imgH = img ? `<img src="/static/uploads/chat/${img}" class="img-fluid rounded-2 mb-1 d-block" style="max-height:220px;width:auto;max-width:100%;cursor:zoom-in;" onclick="openChatImg(this.src)">` : "";
      const txtH = m.content ? `<div style="white-space:pre-wrap;word-break:break-word;">${esc(m.content)}</div>` : "";
      const st = me ? `<div class="d-flex align-items-center gap-2 mt-1 px-1">${m.is_read
        ? `<small class="text-primary fw-semibold" style="font-size:.72rem"><i class="bi bi-check2-all"></i> Đã xem</small>`
        : `<small class="text-muted" style="font-size:.72rem"><i class="bi bi-check2"></i> Đã gửi</small>`}<button type="button" class="btn btn-link btn-sm p-0 text-danger text-decoration-none" style="font-size:.72rem" onclick="delMsg(${m.id})">Xóa</button></div>` : "";
      return `<div class="d-flex flex-column mb-2 ${me ? 'align-items-end' : 'align-items-start'}"><div class="px-3 py-2 rounded-3 shadow-sm ${me ? 'bg-primary text-white' : 'bg-white text-dark border'}" style="max-width:min(78%, 340px);">${imgH}${txtH}<div class="text-end mt-1" style="font-size:.7rem;opacity:.75">${esc(m.time_str || '')}</div></div>${st}</div>`;
    }).join("");
    if (atBot) chatBox.scrollTop = chatBox.scrollHeight;
  } catch (e) {}
}

document.getElementById("chatForm").onsubmit = async e => {
  e.preventDefault();
  if (isPicking) return;
  const inp = document.getElementById("msgInput"), btn = document.getElementById("btnSend");
  const txt = inp.value.trim(), fileToSend = pickedImg;
  if (!txt && !fileToSend) return;
  btn.disabled = true;
  const oldLabel = btn.textContent;
  btn.textContent = fileToSend ? "Đang gửi..." : "...";
  const fd = new FormData();
  fd.append("conversation_id", convId);
  fd.append("content", txt);
  if (fileToSend) fd.append("image", fileToSend, fileToSend.name || "chat.jpg");
  inp.value = "";
  pickedImg = null;
  document.getElementById("chatPrevBar").classList.replace("d-flex", "d-none");
  try {
    const res = await fetch("/api/send-message", { method: "POST", body: fd });
    if (!res.ok) {
      alert("Gửi tin nhắn/ảnh thất bại, vui lòng thử lại.");
    } else {
      await loadMessages(true);
    }
  } catch (err) {
    alert("Lỗi kết nối mạng khi gửi tin nhắn.");
  } finally {
    btn.disabled = false;
    btn.textContent = oldLabel;
  }
};

loadMessages(true);
setInterval(() => loadMessages(false), 2500);
</script>
        {% else %}
          <div class="d-flex align-items-center justify-content-center h-100 text-muted p-5">
            Chọn một cuộc trò chuyện bên trái để bắt đầu nhắn tin.
          </div>
        {% endif %}
      </div>
    </div>
  </div>
</div>
{% endblock %}
'''

with open("templates/messages.html", "w", encoding="utf-8") as f:
    f.write(html)

print("ALL_UPDATED_OK!")
