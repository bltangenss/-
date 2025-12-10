from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import sqlite3

register_bp = Blueprint("register", __name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "souvenir_shop.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads", "avatars")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file):
    if not file or file.filename == "" or not allowed_file(file.filename):
        return None
    filename = secure_filename(file.filename)
    ts = datetime.now().strftime("%Y%m%d%H%M%S%f")
    name, ext = os.path.splitext(filename)
    final_name = f"{name}_{ts}{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, final_name)
    file.save(filepath)
    return f"uploads/avatars/{final_name}"

@register_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        avatar = save_uploaded_file(request.files.get("avatar"))

        if not name or not email:
            flash("Аты-жөні және Email міндетті", "қате")
            return redirect(url_for("register.register"))

        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO Customers (name, phone, email, avatar_path) VALUES (?, ?, ?, ?)",
            (name, phone, email, avatar)
        )
        conn.commit()
        customer_id = cur.lastrowid
        conn.close()

        session["customer_id"] = customer_id
        flash("Тіркелу сәтті аяқталды!", "сәтті")
        return redirect(url_for("home"))

    return render_template("register.html")