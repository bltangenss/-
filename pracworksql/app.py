from __future__ import annotations
import os
import sqlite3
from datetime import datetime
from typing import Iterable, Tuple, List, Dict, Any, Optional
from werkzeug.security import generate_password_hash, check_password_hash

from flask import (
    Flask, request, jsonify, render_template, redirect, url_for,
    flash, send_from_directory, abort, session
)
from flask_cors import CORS
from werkzeug.utils import secure_filename
from functools import wraps

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_NAME = os.path.join(BASE_DIR, "souvenir_shop.db")

UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
CORS(app)

app.config["SECRET_KEY"] = "super-secret-key-қазақстан-2024"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB


# ========== Дерекқор функциялары ==========
def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def q_all(sql: str, params: Iterable[Any] = ()) -> List[sqlite3.Row]:
    with get_db_connection() as conn:
        cur = conn.execute(sql, tuple(params))
        return cur.fetchall()


def q_one(sql: str, params: Iterable[Any] = ()) -> Optional[sqlite3.Row]:
    with get_db_connection() as conn:
        cur = conn.execute(sql, tuple(params))
        return cur.fetchone()


def q_run(sql: str, params: Iterable[Any] = ()) -> int:
    with get_db_connection() as conn:
        cur = conn.execute(sql, tuple(params))
        conn.commit()
        return cur.lastrowid


# ========== Дерекқор схемасы ==========
SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    first_name TEXT,
    last_name TEXT,
    phone TEXT,
    role TEXT DEFAULT 'user',
    avatar_path TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    last_login TEXT
);

CREATE TABLE IF NOT EXISTS Customers (
    customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE,
    name TEXT NOT NULL,
    phone TEXT,
    email TEXT UNIQUE,
    avatar_path TEXT,
    address TEXT,
    city TEXT,
    country TEXT DEFAULT 'Қазақстан',
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Products (
    product_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    price REAL NOT NULL CHECK (price >= 0),
    quantity INTEGER DEFAULT 0 CHECK (quantity >= 0),
    image_path TEXT,
    category TEXT DEFAULT 'Сувенир',
    description TEXT,
    created_by INTEGER,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (created_by) REFERENCES Users(user_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Orders (
    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL,
    user_id INTEGER,
    order_date TEXT DEFAULT (datetime('now')),
    total REAL NOT NULL DEFAULT 0,
    status TEXT DEFAULT 'күтілуде',
    shipping_address TEXT,
    notes TEXT,
    FOREIGN KEY (customer_id) REFERENCES Customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Order_Items (
    order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    price_each REAL NOT NULL CHECK (price_each >= 0),
    FOREIGN KEY (order_id) REFERENCES Orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES Products(product_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS Payments (
    payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    payment_date TEXT DEFAULT (datetime('now')),
    amount REAL NOT NULL CHECK (amount >= 0),
    method TEXT NOT NULL DEFAULT 'Қолма-қол ақша',
    transaction_id TEXT,
    status TEXT DEFAULT 'аяқталды',
    FOREIGN KEY (order_id) REFERENCES Orders(order_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS Reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    rating INTEGER CHECK (rating >= 1 AND rating <= 5),
    comment TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (product_id) REFERENCES Products(product_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
);
"""

# ========== Бастапқы деректер ==========
SEED_SQL = [
    # Әкімші пайдаланушы
    ("INSERT OR IGNORE INTO Users (user_id, username, email, password_hash, first_name, last_name, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (1, "admin", "admin@souvenir.kz", generate_password_hash("admin123"), "Әкімші", "Жүйе", "admin")),

    # Кәдімгі пайдаланушылар
    ("INSERT OR IGNORE INTO Users (user_id, username, email, password_hash, first_name, last_name, phone) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (2, "aigerim", "aigerim@gmail.com", generate_password_hash("құпиясөз123"), "Айгерім", "Қуаныш", "+77081234567")),

    ("INSERT OR IGNORE INTO Users (user_id, username, email, password_hash, first_name, last_name, phone) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (3, "denis", "denis@mail.ru", generate_password_hash("құпиясөз123"), "Денис", "Цой", "+77079876543")),

    # Тұтынушылар
    ("INSERT OR IGNORE INTO Customers (customer_id, user_id, name, phone, email, address, city) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (1, 2, "Айгерім Қ.", "+77081234567", "aigerim@gmail.com", "Төле би 59", "Алматы")),

    ("INSERT OR IGNORE INTO Customers (customer_id, user_id, name, phone, email, address, city) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (2, 3, "Денис Ц.", "+77079876543", "denis@mail.ru", "Абай 89", "Алматы")),

    ("INSERT OR IGNORE INTO Customers (customer_id, name, phone, email, city) VALUES (?, ?, ?, ?, ?)",
     (3, "Әлия С.", "+77070001122", "aliya@outlook.com", "Астана")),

    # Тауарлар - қазақша атаулары
    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (1, "Алтын білезік", 120000.0, 10, "Дәстүрлі қазақ өрнегімен қолдан жасалған алтын білезік", "Зергерлік бұйымдар", 1)),

    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (2, "SAFI әтірі 30мл", 45500.0, 20, "Қазақ дала гүлдерінің иісі бар бірегей әтір", "Әтірлер", 1)),

    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (3, "Гауһар жүзік", 250000.0, 5, "Ұлттық өрнекпен күміс негіздегі жарқыраған гауһар жүзік", "Зергерлік бұйымдар", 1)),

    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (4, "Дәстүрлі қазақ кесесі", 130000.0, 15, "Ұлттық өрнектерімен қолдан жасалған керамикалық кесе", "Ас ідіс ыдыстары", 1)),

    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (5, "Шанырақ кілтшеңбері", 24000.0, 8, "Шанырақ символымен күміс кілтшеңбер", "Аксессуарлар", 1)),

    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (6, "Кілтшеңбер сувенир", 5000.0, 50, "Қазақстан туы бар магнит/кілтшеңбер", "Аксессуарлар", 1)),

    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (7, "Қазақстан туы", 15000.0, 30, "Қазақстан ұлттық туы (30x45см)", "Тулар", 1)),

    ("INSERT OR IGNORE INTO Products (product_id, name, price, quantity, description, category, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
     (8, "Ұлттық қуыршақ", 35000.0, 12, "Ұлттық киімдегі дәстүрлі қазақ қуыршағы", "Ойыншықтар", 1)),

    # Санаттар - қазақша
    ("INSERT OR IGNORE INTO Categories (category_id, name, description) VALUES (?, ?, ?)",
     (1, "Зергерлік бұйымдар", "Дәстүрлі қазақ зергерлік бұйымдары және аксессуарлары")),

    ("INSERT OR IGNORE INTO Categories (category_id, name, description) VALUES (?, ?, ?)",
     (2, "Әтірлер", "Қазақ иістері мен әтірлері")),

    ("INSERT OR IGNORE INTO Categories (category_id, name, description) VALUES (?, ?, ?)",
     (3, "Аксессуарлар", "Кілтшеңберлер, магниттер және шағын сувенирлер")),

    ("INSERT OR IGNORE INTO Categories (category_id, name, description) VALUES (?, ?, ?)",
     (4, "Ас ідіс ыдыстары", "Дәстүрлі кеселер, тәрелкелер және керамика")),
]


def init_db() -> None:
    """Базаны схема және бастапқы деректермен инициализациялау"""
    with get_db_connection() as conn:
        conn.executescript(SCHEMA_SQL)
        for sql, params in SEED_SQL:
            try:
                conn.execute(sql, params)
            except sqlite3.IntegrityError:
                pass  # Егер бар болса, өткізіп жіберу
        conn.commit()


# ========== Көмекші функциялар ==========
def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_uploaded_file(field_name: str, subdir: str = "") -> Optional[str]:
    """
    Жүктелген файлды сақтау және салыстырмалы жолды қайтару "uploads/<subdir>/<filename>"
    """
    file = request.files.get(field_name)
    if not file or file.filename == "":
        return None
    if not allowed_file(file.filename):
        flash("Файл форматы қолдауы жоқ (рұқсат етілген: png, jpg, jpeg, gif, webp)", "қате")
        return None

    filename = secure_filename(file.filename)
    if subdir:
        dest_dir = os.path.join(app.config["UPLOAD_FOLDER"], subdir)
    else:
        dest_dir = app.config["UPLOAD_FOLDER"]
    os.makedirs(dest_dir, exist_ok=True)

    # Файл атауының қайталануын болдырмау үшін уақыт белгісін қосу
    name, ext = os.path.splitext(filename)
    ts = datetime.now().strftime("%Y%m%d%H%M%S%f")
    filename = f"{name}_{ts}{ext}"
    filepath = os.path.join(dest_dir, filename)
    file.save(filepath)

    # Статикалық папкадан салыстырмалы жолды қайтару
    rel = os.path.relpath(filepath, app.static_folder).replace("\\", "/")
    return rel


def paginate(total: int, page: int, per_page: int) -> Dict[str, Any]:
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, pages))
    return {
        "total": total,
        "pages": pages,
        "page": page,
        "per_page": per_page,
        "has_prev": page > 1,
        "has_next": page < pages,
        "prev": page - 1 if page > 1 else None,
        "next": page + 1 if page < pages else None,
    }


# ========== Аутентификация декораторлары ==========
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Бұл бетке кіру үшін жүйеге кіріңіз", "қате")
            return redirect(url_for("login", next=request.url))
        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Авторизация қажет", "қате")
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Әкімші құқықтары қажет", "қате")
            return redirect(url_for("home"))
        return f(*args, **kwargs)

    return decorated_function


# ========== Аутентификация жолдары ==========
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    # Форма деректерін алу
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    phone = request.form.get("phone", "").strip()

    # Валидация
    қателер = []
    if not username or len(username) < 3:
        қателер.append("Пайдаланушы аты кемінде 3 таңбадан тұруы керек")
    if not email or "@" not in email:
        қателер.append("Дұрыс email енгізіңіз")
    if not password or len(password) < 6:
        қателер.append("Құпия сөз кемінде 6 таңбадан тұруы керек")
    if password != confirm_password:
        қателер.append("Құпия сөздер сәйкес келмейді")

    # Пайдаланушы аты немесе email бос екенін тексеру
    existing_user = q_one("SELECT user_id FROM Users WHERE username = ? OR email = ?", (username, email))
    if existing_user:
        қателер.append("Бұл пайдаланушы аты немесе email бос емес")

    if қателер:
        for қате in қателер:
            flash(қате, "қате")
        return render_template("register.html",
                               username=username, email=email, first_name=first_name,
                               last_name=last_name, phone=phone)

    # Сурет жүктелуі болса, сақтау
    avatar_path = save_uploaded_file("avatar", subdir="avatars")

    # Пайдаланушыны құру
    password_hash = generate_password_hash(password)
    user_id = q_run(
        """INSERT INTO Users (username, email, password_hash, first_name, last_name, phone, avatar_path) 
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (username, email, password_hash, first_name, last_name, phone, avatar_path)
    )

    # Сәйкес тұтынушы жазбасын құру
    customer_name = f"{first_name} {last_name}".strip() if first_name or last_name else username
    q_run(
        """INSERT INTO Customers (user_id, name, phone, email) VALUES (?, ?, ?, ?)""",
        (user_id, customer_name, phone, email)
    )

    # Тіркелгеннен кейін автоматты түрде кіру
    session["user_id"] = user_id
    session["username"] = username
    session["email"] = email
    session["role"] = "user"
    session["first_name"] = first_name
    session["last_name"] = last_name

    flash("Тіркелу сәтті аяқталды! Қош келдіңіз!", "сәтті")
    return redirect(url_for("home"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    remember = request.form.get("remember") == "on"

    if not username or not password:
        flash("Пайдаланушы аты мен құпия сөзді енгізіңіз", "қате")
        return render_template("login.html", username=username)

    # Пайдаланушыны пайдаланушы аты немесе email бойынша іздеу
    user = q_one(
        "SELECT * FROM Users WHERE username = ? OR email = ?",
        (username, username)
    )

    if not user or not check_password_hash(user["password_hash"], password):
        flash("Пайдаланушы аты немесе құпия сөз дұрыс емес", "қате")
        return render_template("login.html", username=username)

    # Соңғы кіруді жаңарту
    q_run(
        "UPDATE Users SET last_login = ? WHERE user_id = ?",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user["user_id"])
    )

    # Сессияны орнату
    session["user_id"] = user["user_id"]
    session["username"] = user["username"]
    session["email"] = user["email"]
    session["role"] = user["role"] or "user"
    session["first_name"] = user["first_name"]
    session["last_name"] = user["last_name"]

    # Мені есте сақтау
    if remember:
        session.permanent = True
    else:
        session.permanent = False

    flash(f"Қош келдіңіз, {user['username']}!", "сәтті")

    # Келесі бет көрсетілген болса, оған бағыттау
    next_page = request.args.get("next")
    if next_page and next_page.startswith("/"):
        return redirect(next_page)

    return redirect(url_for("home"))


@app.route("/logout")
def logout():
    session.clear()
    flash("Сіз жүйеден сәтті шықтыңыз", "ақпарат")
    return redirect(url_for("home"))


@app.route("/profile")
@login_required
def profile():
    user = q_one(
        """SELECT u.*, c.customer_id, c.address, c.city, c.country 
           FROM Users u 
           LEFT JOIN Customers c ON u.user_id = c.user_id 
           WHERE u.user_id = ?""",
        (session["user_id"],)
    )

    # Пайдаланушының тапсырыстарын алу
    orders = q_all(
        """SELECT o.*, c.name as customer_name 
           FROM Orders o 
           JOIN Customers c ON o.customer_id = c.customer_id 
           WHERE c.user_id = ? 
           ORDER BY o.order_date DESC 
           LIMIT 10""",
        (session["user_id"],)
    )

    return render_template("profile.html", user=user, orders=orders)


@app.route("/profile/edit", methods=["GET", "POST"])
@login_required
def profile_edit():
    if request.method == "GET":
        user = q_one("SELECT * FROM Users WHERE user_id = ?", (session["user_id"],))
        customer = q_one("SELECT * FROM Customers WHERE user_id = ?", (session["user_id"],))
        return render_template("profile_edit.html", user=user, customer=customer)

    # Пайдаланушы ақпаратын жаңарту
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()

    # Email бірегейлігін тексеру
    existing = q_one(
        "SELECT user_id FROM Users WHERE email = ? AND user_id != ?",
        (email, session["user_id"])
    )
    if existing:
        flash("Бұл email басқа пайдаланушымен пайдаланылуда", "қате")
        return redirect(url_for("profile_edit"))

    # Сурет жүктеу болса, жаңарту
    avatar_path = save_uploaded_file("avatar", subdir="avatars")

    if avatar_path:
        q_run(
            "UPDATE Users SET first_name = ?, last_name = ?, phone = ?, email = ?, avatar_path = ? WHERE user_id = ?",
            (first_name, last_name, phone, email, avatar_path, session["user_id"])
        )
    else:
        q_run(
            "UPDATE Users SET first_name = ?, last_name = ?, phone = ?, email = ? WHERE user_id = ?",
            (first_name, last_name, phone, email, session["user_id"])
        )

    # Тұтынушы ақпаратын жаңарту
    address = request.form.get("address", "").strip()
    city = request.form.get("city", "").strip()
    country = request.form.get("country", "").strip()

    customer_name = f"{first_name} {last_name}".strip() if first_name or last_name else session["username"]

    q_run(
        """INSERT OR REPLACE INTO Customers (user_id, name, phone, email, address, city, country) 
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (session["user_id"], customer_name, phone, email, address, city, country)
    )

    # Сессияны жаңарту
    session["first_name"] = first_name
    session["last_name"] = last_name
    session["email"] = email

    flash("Профиль сәтті жаңартылды", "сәтті")
    return redirect(url_for("profile"))


# ========== Негізгі жолдар ==========
@app.route("/")
def home():
    stats = {
        "customers": q_one("SELECT COUNT(*) c FROM Customers")["c"],
        "products": q_one("SELECT COUNT(*) c FROM Products")["c"],
        "orders": q_one("SELECT COUNT(*) c FROM Orders")["c"],
        "revenue": q_one("SELECT IFNULL(SUM(total),0) s FROM Orders")["s"],
    }

    # Ұсынылатын тауарларды алу
    featured_products = q_all(
        "SELECT * FROM Products WHERE quantity > 0 ORDER BY RANDOM() LIMIT 6"
    )

    return render_template("index.html", stats=stats, featured_products=featured_products)


@app.route("/manage")
@admin_required
def manage_all():
    customers = q_all("SELECT * FROM Customers ORDER BY created_at DESC LIMIT 20")
    products = q_all("SELECT * FROM Products ORDER BY created_at DESC LIMIT 20")

    orders = q_all("""
        SELECT o.*, c.name AS customer_name, u.username 
        FROM Orders o
        JOIN Customers c ON c.customer_id = o.customer_id
        LEFT JOIN Users u ON u.user_id = o.user_id
        ORDER BY o.order_date DESC 
        LIMIT 20
    """)

    # Тапсырыстар үшін элементтерді жүктеу
    items = q_all("""
        SELECT oi.*, p.name, p.image_path
        FROM Order_Items oi
        JOIN Products p ON p.product_id = oi.product_id
        WHERE oi.order_id IN (SELECT order_id FROM Orders ORDER BY order_date DESC LIMIT 20)
    """)

    items_by_order = {}
    for it in items:
        oid = it["order_id"]
        if oid not in items_by_order:
            items_by_order[oid] = []
        items_by_order[oid].append(it)

    return render_template(
        "manage_all.html",
        rows=customers,
        products_rows=products,
        orders_rows=orders,
        items_by_order=items_by_order
    )


# ========== Тұтынушы жолдары ==========
@app.route("/customers")
@login_required
def customers_page():
    if session.get("role") != "admin":
        flash("Әкімші құқықтары қажет", "қате")
        return redirect(url_for("home"))

    q = (request.args.get("q") or "").strip()
    page = int(request.args.get("page", 1))
    per_page = 15

    params = []
    where = ""
    if q:
        where = "WHERE name LIKE ? OR phone LIKE ? OR email LIKE ? OR address LIKE ?"
        like = f"%{q}%"
        params = [like, like, like, like]

    total = q_one(f"SELECT COUNT(*) c FROM Customers {where}", params)["c"]
    pager = paginate(total, page, per_page)
    offset = (pager["page"] - 1) * per_page

    rows = q_all(
        f"""SELECT c.*, u.username, u.created_at as user_created
            FROM Customers c 
            LEFT JOIN Users u ON c.user_id = u.user_id
            {where} 
            ORDER BY c.created_at DESC 
            LIMIT ? OFFSET ?""",
        (*params, per_page, offset)
    )
    return render_template("customers.html", rows=rows, q=q, pager=pager)


@app.post("/customers/create")
@admin_required
def customers_create():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    address = request.form.get("address", "").strip()
    city = request.form.get("city", "").strip()

    if not name:
        flash("Аты міндетті түрде толтырылуы керек", "қате")
        return redirect(url_for("customers_page"))

    # Email бірегейлігін тексеру
    existing = q_one("SELECT customer_id FROM Customers WHERE email = ?", (email,))
    if existing:
        flash("Бұл email-мен тұтынушы бар", "қате")
        return redirect(url_for("customers_page"))

    avatar = save_uploaded_file("avatar", subdir="avatars")

    q_run(
        """INSERT INTO Customers (name, phone, email, avatar_path, address, city) 
           VALUES (?, ?, ?, ?, ?, ?)""",
        (name, phone, email, avatar, address, city)
    )

    flash("Тұтынушы сәтті құрылды", "сәтті")
    return redirect(url_for("customers_page"))


@app.post("/customers/<int:id>/edit")
@admin_required
def customers_edit(id: int):
    row = q_one("SELECT * FROM Customers WHERE customer_id = ?", (id,))
    if not row:
        abort(404)

    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    address = request.form.get("address", "").strip()
    city = request.form.get("city", "").strip()

    if not name:
        flash("Аты міндетті түрде толтырылуы керек", "қате")
        return redirect(url_for("customers_page"))

    # Email бірегейлігін тексеру (ағымдағы тұтынушыдан басқа)
    existing = q_one(
        "SELECT customer_id FROM Customers WHERE email = ? AND customer_id != ?",
        (email, id)
    )
    if existing:
        flash("Бұл email-мен тұтынушы бар", "қате")
        return redirect(url_for("customers_page"))

    avatar = save_uploaded_file("avatar", subdir="avatars")

    if avatar:
        q_run(
            """UPDATE Customers 
               SET name = ?, phone = ?, email = ?, avatar_path = ?, address = ?, city = ? 
               WHERE customer_id = ?""",
            (name, phone, email, avatar, address, city, id)
        )
    else:
        q_run(
            """UPDATE Customers 
               SET name = ?, phone = ?, email = ?, address = ?, city = ? 
               WHERE customer_id = ?""",
            (name, phone, email, address, city, id)
        )

    flash("Тұтынушы деректері жаңартылды", "сәтті")
    return redirect(url_for("customers_page"))


@app.get("/customers/<int:id>/delete")
@admin_required
def customers_delete(id: int):
    q_run("DELETE FROM Customers WHERE customer_id = ?", (id,))
    flash("Тұтынушы жойылды", "сәтті")
    return redirect(url_for("customers_page"))


# ========== Өнім жолдары ==========
@app.route("/products")
def products_page():
    q = (request.args.get("q") or "").strip()
    category = request.args.get("category", "")
    sort = request.args.get("sort", "created_at_desc")
    page = int(request.args.get("page", 1))
    per_page = 12

    sort_map = {
        "created_at_desc": "created_at DESC",
        "created_at_asc": "created_at ASC",
        "price_desc": "price DESC",
        "price_asc": "price ASC",
        "name_asc": "name ASC",
        "name_desc": "name DESC",
        "qty_desc": "quantity DESC",
        "qty_asc": "quantity ASC",
    }
    order_by = sort_map.get(sort, "created_at DESC")

    params = []
    where_clauses = []

    if q:
        where_clauses.append("(name LIKE ? OR description LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like])

    if category:
        where_clauses.append("category = ?")
        params.append(category)

    where = " AND ".join(where_clauses) if where_clauses else ""
    if where:
        where = "WHERE " + where

    # Сүзгі үшін санаттарды алу
    categories = q_all("SELECT DISTINCT category FROM Products WHERE category IS NOT NULL ORDER BY category")

    total = q_one(f"SELECT COUNT(*) c FROM Products {where}", params)["c"]
    pager = paginate(total, page, per_page)
    offset = (pager["page"] - 1) * per_page

    rows = q_all(
        f"SELECT * FROM Products {where} ORDER BY {order_by} LIMIT ? OFFSET ?",
        (*params, per_page, offset)
    )

    return render_template("products.html", rows=rows, q=q, category=category,
                           sort=sort, pager=pager, categories=categories)


@app.post("/products/create")
@admin_required
def products_create():
    name = request.form.get("name", "").strip()
    price = request.form.get("price", "0")
    quantity = request.form.get("quantity", "0")
    category = request.form.get("category", "Сувенир")
    description = request.form.get("description", "").strip()

    if not name or not price:
        flash("Атауы мен бағасы міндетті түрде толтырылуы керек", "қате")
        return redirect(url_for("products_page"))

    try:
        price_f = float(price)
        qty_i = int(quantity)
    except ValueError:
        flash("Баға немесе санының форматы дұрыс емес", "қате")
        return redirect(url_for("products_page"))

    image = save_uploaded_file("image", subdir="goods")

    q_run(
        """INSERT INTO Products (name, price, quantity, category, description, image_path, created_by) 
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (name, price_f, qty_i, category, description, image, session.get("user_id"))
    )

    flash("Өнім сәтті құрылды", "сәтті")
    return redirect(url_for("products_page"))


@app.post("/products/<int:id>/edit")
@admin_required
def products_edit(id: int):
    row = q_one("SELECT * FROM Products WHERE product_id = ?", (id,))
    if not row:
        abort(404)

    name = request.form.get("name", "").strip()
    price = request.form.get("price", "0")
    quantity = request.form.get("quantity", "0")
    category = request.form.get("category", "Сувенир")
    description = request.form.get("description", "").strip()

    if not name or not price:
        flash("Атауы мен бағасы міндетті түрде толтырылуы керек", "қате")
        return redirect(url_for("products_page"))

    try:
        price_f = float(price)
        qty_i = int(quantity)
    except ValueError:
        flash("Баға немесе санының форматы дұрыс емес", "қате")
        return redirect(url_for("products_page"))

    new_image = save_uploaded_file("image", subdir="goods")

    if new_image:
        q_run(
            """UPDATE Products 
               SET name = ?, price = ?, quantity = ?, category = ?, description = ?, 
                   image_path = ?, updated_at = datetime('now') 
               WHERE product_id = ?""",
            (name, price_f, qty_i, category, description, new_image, id)
        )
    else:
        q_run(
            """UPDATE Products 
               SET name = ?, price = ?, quantity = ?, category = ?, description = ?, 
                   updated_at = datetime('now') 
               WHERE product_id = ?""",
            (name, price_f, qty_i, category, description, id)
        )

    flash("Өнім сәтті жаңартылды", "сәтті")
    return redirect(url_for("products_page"))


@app.get("/products/<int:id>/delete")
@admin_required
def products_delete(id: int):
    # Өнім кез келген тапсырыста бар ма тексереміз
    in_order = q_one(
        "SELECT 1 FROM Order_Items WHERE product_id = ? LIMIT 1",
        (id,)
    )

    if in_order:
        flash("Тапсырыста бар өнімді жоюға болмайды. Алдымен байланысты тапсырыстарды жойыңыз.", "қате")
        return redirect(url_for("products_page"))

    q_run("DELETE FROM Products WHERE product_id = ?", (id,))
    flash("Өнім жойылды", "сәтті")
    return redirect(url_for("products_page"))


# ========== Тапсырыс жолдары ==========
@app.route("/orders")
@login_required
def orders_page():
    # Әкімші барлық тапсырыстарды көреді, пайдаланушы тек өз тапсырыстарын көреді
    if session.get("role") == "admin":
        rows = q_all("""
            SELECT o.*, c.name AS customer_name, u.username
            FROM Orders o
            JOIN Customers c ON c.customer_id = o.customer_id
            LEFT JOIN Users u ON u.user_id = o.user_id
            ORDER BY o.order_date DESC
        """)
    else:
        rows = q_all("""
            SELECT o.*, c.name AS customer_name
            FROM Orders o
            JOIN Customers c ON c.customer_id = o.customer_id
            WHERE c.user_id = ?
            ORDER BY o.order_date DESC
        """, (session["user_id"],))

    return render_template("orders.html", rows=rows)


@app.get("/orders/new")
@login_required
def orders_new():
    customers = q_all("SELECT * FROM Customers ORDER BY name ASC")
    products = q_all("SELECT * FROM Products WHERE quantity > 0 ORDER BY name ASC")
    return render_template("order_new.html", customers=customers, products=products)


@app.post("/orders/create")
@login_required
def orders_create():
    try:
        customer_id = int(request.form.get("customer_id", 0))
    except (TypeError, ValueError):
        flash("Тұтынушыны таңдаңыз", "қате")
        return redirect(url_for("orders_new"))

    # Тұтынушы бар екенін тексеру
    customer = q_one("SELECT * FROM Customers WHERE customer_id = ?", (customer_id,))
    if not customer:
        flash("Тұтынушы табылмады", "қате")
        return redirect(url_for("orders_new"))

    # Элементтерді жинау
    items = []
    for key, value in request.form.items():
        if key.startswith("qty_"):
            try:
                pid = int(key.split("_", 1)[1])
                qty = int(value or "0")
                if qty > 0:
                    items.append((pid, qty))
            except ValueError:
                continue

    if not items:
        flash("Кем дегенде бір тауар қосыңыз", "қате")
        return redirect(url_for("orders_new"))

    # Өнім ақпаратын алу және жалпы соманы есептеу
    product_ids = [pid for pid, _ in items]
    placeholders = ",".join("?" * len(product_ids))
    products = q_all(
        f"SELECT * FROM Products WHERE product_id IN ({placeholders})",
        product_ids
    )

    products_map = {p["product_id"]: p for p in products}
    total = 0.0

    # Санын тексеру және жалпы соманы есептеу
    for pid, qty in items:
        product = products_map.get(pid)
        if not product:
            flash(f"Өнім #{pid} табылмады", "қате")
            return redirect(url_for("orders_new"))
        if product["quantity"] < qty:
            flash(f"'{product['name']}' өнімінің қоймада жеткіліксіз саны бар", "қате")
            return redirect(url_for("orders_new"))
        total += float(product["price"]) * qty

    # Тапсырыс құру
    order_id = q_run(
        """INSERT INTO Orders (customer_id, user_id, total, status, shipping_address, notes) 
           VALUES (?, ?, ?, ?, ?, ?)""",
        (customer_id, session.get("user_id"), total, "күтілуде",
         request.form.get("shipping_address", ""), request.form.get("notes", ""))
    )

    # Тапсырыс элементтерін құру және қойманы жаңарту
    for pid, qty in items:
        price_each = float(products_map[pid]["price"])
        q_run(
            "INSERT INTO Order_Items (order_id, product_id, quantity, price_each) VALUES (?, ?, ?, ?)",
            (order_id, pid, qty, price_each)
        )
        q_run(
            "UPDATE Products SET quantity = quantity - ? WHERE product_id = ?",
            (qty, pid)
        )

    flash(f"Тапсырыс #{order_id} сәтті құрылды. Жалпы сома: {total:.2f} ₸", "сәтті")
    return redirect(url_for("orders_page"))


@app.get("/orders/<int:id>")
@login_required
def orders_view(id: int):
    # Құқықтарды тексеру
    order = q_one("""
        SELECT o.*, c.name AS customer_name, c.phone, c.email, c.address, c.city,
               u.username as created_by_username
        FROM Orders o
        JOIN Customers c ON c.customer_id = o.customer_id
        LEFT JOIN Users u ON u.user_id = o.user_id
        WHERE o.order_id = ?
    """, (id,))

    if not order:
        abort(404)

    # Пайдаланушыға рұқсат бар ма (әкімші немесе иесі)
    if session.get("role") != "admin":
        customer = q_one("SELECT user_id FROM Customers WHERE customer_id = ?", (order["customer_id"],))
        if not customer or customer["user_id"] != session.get("user_id"):
            flash("Сізге бұл тапсырысты қарауға рұқсат жоқ", "қате")
            return redirect(url_for("orders_page"))

    items = q_all("""
        SELECT oi.*, p.name, p.image_path, p.category
        FROM Order_Items oi
        JOIN Products p ON p.product_id = oi.product_id
        WHERE oi.order_id = ?
    """, (id,))

    payments = q_all("""
        SELECT * FROM Payments 
        WHERE order_id = ? 
        ORDER BY payment_date DESC
    """, (id,))

    paid = sum(float(p["amount"]) for p in payments)
    due = float(order["total"]) - paid

    return render_template("order_view.html", order=order, items=items,
                           payments=payments, paid=paid, due=due)


@app.post("/orders/<int:id>/pay")
@login_required
def orders_pay(id: int):
    # Тапсырыс бар екенін және пайдаланушыға рұқсат бар екенін тексеру
    order = q_one("SELECT * FROM Orders WHERE order_id = ?", (id,))
    if not order:
        abort(404)

    if session.get("role") != "admin":
        customer = q_one("SELECT user_id FROM Customers WHERE customer_id = ?", (order["customer_id"],))
        if not customer or customer["user_id"] != session.get("user_id"):
            flash("Төлем жасау үшін сізде құқық жоқ", "қате")
            return redirect(url_for("orders_view", id=id))

    amount = request.form.get("amount", "0")
    method = request.form.get("method", "Қолма-қол ақша")
    transaction_id = request.form.get("transaction_id", "").strip()

    try:
        amt = float(amount)
        if amt <= 0:
            raise ValueError
    except ValueError:
        flash("Сома оң сан болуы керек", "қате")
        return redirect(url_for("orders_view", id=id))

    # Төлем тапсырыс жалпы сомасынан аспауын тексеру
    payments = q_all("SELECT SUM(amount) as total_paid FROM Payments WHERE order_id = ?", (id,))
    total_paid = payments[0]["total_paid"] or 0

    if total_paid + amt > float(order["total"]):
        flash("Төлем сомасы тапсырыстың қалған сомасынан асып кетті", "қате")
        return redirect(url_for("orders_view", id=id))

    q_run(
        """INSERT INTO Payments (order_id, amount, method, transaction_id) 
           VALUES (?, ?, ?, ?)""",
        (id, amt, method, transaction_id if transaction_id else None)
    )

    # Егер толық төленсе, тапсырыс күйін жаңарту
    if total_paid + amt >= float(order["total"]):
        q_run(
            "UPDATE Orders SET status = 'аяқталды' WHERE order_id = ?",
            (id,)
        )

    flash("Төлем сәтті қосылды", "сәтті")
    return redirect(url_for("orders_view", id=id))


@app.get("/orders/<int:id>/delete")
@admin_required
def orders_delete(id: int):
    q_run("DELETE FROM Orders WHERE order_id = ?", (id,))
    flash("Тапсырыс жойылды", "сәтті")
    return redirect(url_for("orders_page"))


# ========== API жолдары ==========
@app.get("/api/health")
def api_health():
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


@app.get("/api/products")
def api_products():
    limit = min(int(request.args.get("limit", 100)), 1000)
    rows = q_all("SELECT * FROM Products ORDER BY created_at DESC LIMIT ?", (limit,))
    return jsonify([dict(r) for r in rows])


@app.get("/api/customers")
@login_required
def api_customers():
    if session.get("role") != "admin":
        return jsonify({"қате": "Тыйым салынған"}), 403

    limit = min(int(request.args.get("limit", 100)), 1000)
    rows = q_all("SELECT * FROM Customers ORDER BY created_at DESC LIMIT ?", (limit,))
    return jsonify([dict(r) for r in rows])


@app.get("/api/orders/<int:id>")
@login_required
def api_order(id: int):
    order = q_one("SELECT * FROM Orders WHERE order_id = ?", (id,))
    if not order:
        return jsonify({"қате": "табылмады"}), 404

    # Қатынауды тексеру
    if session.get("role") != "admin":
        customer = q_one("SELECT user_id FROM Customers WHERE customer_id = ?", (order["customer_id"],))
        if not customer or customer["user_id"] != session.get("user_id"):
            return jsonify({"қате": "тыйым салынған"}), 403

    items = q_all("SELECT * FROM Order_Items WHERE order_id = ?", (id,))
    payments = q_all("SELECT * FROM Payments WHERE order_id = ?", (id,))

    return jsonify({
        "order": dict(order),
        "items": [dict(x) for x in items],
        "payments": [dict(x) for x in payments],
    })


# ========== СУРЕТТЕРДІ ЖУКТЕУ ==========

@app.route("/admin/upload_images")
@admin_required
def admin_upload_images():
    """Суреттерді қайта жүктеу функциясы"""

    # Суреттер тізімі (бұрынғы суреттердің аттары)
    images_data = [
        (1, "bilezik.jpg", "Алтын білезік"),
        (2, "safi30.jpg", "SAFI әтірі 30мл"),
        (3, "gauhar.jpg", "Гауһар жүзік"),
        (4, "altyn_ring.jpg", "Алтын жүзік"),
        (5, "keychain.jpg", "Шанырақ кілтшеңбері"),
        (6, "safi50.jpg", "SAFI әтірі 50мл"),
        (7, "box.jpg", "Ағаш қорап"),
        (8, "wallet.jpg", "Тері әмиян"),
        (9, "alka.jpg", "Күміс алқа"),
        (10, "mug.jpg", "Естелік кесе"),
        (11, "tshirt.jpg", "Футболка"),
        (12, "flag.jpg", "Мини ту"),
        (13, "magnet.jpg", "Магнит"),
        (14, "silver_bracelet.jpg", "Күміс білезік"),
        (15, "perfume100.jpg", "Кристалл әтір 100мл")
    ]

    updated_count = 0
    for product_id, image_name, product_name in images_data:
        # Суреттің жолын жасау (бұрынғы жолмен бірдей)
        image_path = f"images/{image_name}"

        # Сурет файлы бар ма тексереміз
        full_path = os.path.join(app.static_folder, image_path)

        if os.path.exists(full_path):
            # Базда жаңарту
            q_run(
                "UPDATE Products SET image_path = ? WHERE product_id = ?",
                (image_path, product_id)
            )
            updated_count += 1
            print(f"Сурет орнатылды: {product_name} -> {image_path}")
        else:
            # Сурет жоқ болса, базадан жолды өшірмейміз
            print(f"Сурет табылмады: {image_path} - өткізіп жіберілді")

    if updated_count > 0:
        flash(f"{updated_count} суреттің жолдары жаңартылды", "сәтті")
    else:
        flash("Суреттер табылмады. Суреттерді 'static/images/' папкасына салыңыз.", "ескерту")

    return redirect(url_for("products_page"))


# ========== File Upload Route ==========
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


# ========== Template Filters ==========
@app.template_filter("kzt")
def kzt_filter(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return value
    return f"{int(round(n)):,}".replace(",", " ") + " ₸"


@app.template_filter("date_format")
def date_format_filter(value, format="%d.%m.%Y %H:%M"):
    if not value:
        return ""
    try:
        dt = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return dt.strftime(format)
    except ValueError:
        return value


# ========== Error Handlers ==========
@app.errorhandler(404)
def _404(e):
    if request.path.startswith("/api/"):
        return jsonify({"қате": "Табылмады"}), 404
    return render_template("errors/404.html"), 404


@app.errorhandler(413)
def _413(e):
    msg = "Файл тым үлкен (максимум 16MB)"
    if request.path.startswith("/api/"):
        return jsonify({"қате": msg}), 413
    flash(msg, "қате")
    return redirect(request.referrer or url_for("home"))


@app.errorhandler(500)
def _500(e):
    if request.path.startswith("/api/"):
        return jsonify({"қате": "Ішкі сервер қатесі"}), 500
    return render_template("errors/500.html"), 500


@app.errorhandler(403)
def _403(e):
    if request.path.startswith("/api/"):
        return jsonify({"қате": "Тыйым салынған"}), 403
    flash("Қатынау тыйым салынған", "қате")
    return redirect(url_for("home"))


# ========== Debug Routes ==========
@app.route("/debug/schema")
@admin_required
def debug_schema():
    tables = q_all("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    info = []

    for t in tables:
        name = t["name"]
        cols = q_all(f"PRAGMA table_info({name})")
        count = q_one(f"SELECT COUNT(*) c FROM {name}")["c"]
        info.append({"name": name, "columns": cols, "count": count})

    return render_template("debug_schema.html", tables=info)


@app.route("/debug/clear-test-data")
@admin_required
def debug_clear_test_data():
    """Тест деректерін тазалау (пайдаланушылар мен маңызды жазбаларды қоспағанда)"""
    tables = ["Order_Items", "Payments", "Orders", "Products", "Customers"]

    with get_db_connection() as conn:
        for table in tables:
            conn.execute(f"DELETE FROM {table}")

        # Авто-инкремент санағыштарын қалпына келтіру
        for table in tables:
            conn.execute(f"DELETE FROM sqlite_sequence WHERE name='{table}'")

        conn.commit()

    flash("Тест деректері тазаланды", "ақпарат")
    return redirect(url_for("debug_schema"))


# ========== Initialization ==========
if __name__ == "__main__":
    # Бірінші іске қосқанда дерекқорды инициализациялау
    if not os.path.exists(DB_NAME):
        print("Дерекқор инициализациялануда...")
        init_db()
        print("Дерекқор сәтті инициализацияланды!")

    # Қажетті каталогтарды құру
    os.makedirs(os.path.join(UPLOAD_FOLDER, "avatars"), exist_ok=True)
    os.makedirs(os.path.join(UPLOAD_FOLDER, "goods"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "templates", "errors"), exist_ok=True)

    # Суреттер каталогын тексеру
    images_dir = os.path.join(BASE_DIR, "static", "images")
    if not os.path.exists(images_dir):
        os.makedirs(images_dir, exist_ok=True)
        print(f"Суреттер каталогы құрылды: {images_dir}")

        # Placeholder сурет жасау
        placeholder_path = os.path.join(images_dir, "placeholder.jpg")
        if not os.path.exists(placeholder_path):
            print("Ескерту: static/images/ қалтасында placeholder.jpg суретін жасаңыз")

    app.run(debug=True, host="0.0.0.0", port=5000)