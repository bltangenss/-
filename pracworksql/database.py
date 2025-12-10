import sqlite3
from werkzeug.security import generate_password_hash

def execute_query(conn, query, params=()):
    cursor = conn.cursor()
    try:
        cursor.execute(query, params)
        conn.commit()
        print("Сұратым сәтті орындалды")
    except sqlite3.Error as e:
        print(f"SQLite қатесі: {e}")

def execute_read_query(conn, query, params=()):
    cursor = conn.cursor()
    try:
        cursor.execute(query, params)
        return cursor.fetchall()
    except sqlite3.Error as e:
        print(f"SQLite қатесі: {e}")
        return []

def insert_if_empty(conn, table_name, insert_query, params=()):
    cursor = conn.cursor()
    try:
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        if count == 0:
            execute_query(conn, insert_query, params)
            print(f"Кестеге деректер енгізілді: {table_name}")
        else:
            print(f"'{table_name}' кестесінде деректер бар — өткізіп жіберілді.")
    except sqlite3.Error as e:
        # Егер кесте жоқ болса, кейін құрылады
        print(f"Кесте {table_name} табылмады, кейінірек құрылады")

# Базаға қосылу
conn = sqlite3.connect("souvenir_shop.db")
print("Деректер базасына қосылу сәтті өтті")

# Ескі кестелерді өшіру
tables = ["Reviews", "Categories", "Payments", "Order_Items", "Orders", "Products", "Customers", "Users", "Employees"]
cursor = conn.cursor()
for t in tables:
    cursor.execute(f"DROP TABLE IF EXISTS {t}")
conn.commit()
print("Ескі кестелер жойылды — база жаңадан басталды!")

# === ЖАҢА СХЕМА БОЙЫНША КЕСТЕЛЕР ===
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

# Кестелерді құру
cursor.executescript(SCHEMA_SQL)
conn.commit()
print("Барлық кестелер жаңа схема бойынша құрылды!")

# === ДЕРЕКТЕРДІ ЕНГІЗУ ===

# Пайдаланушыларды енгізу (Users)
admin_hash = generate_password_hash("admin123")
user1_hash = generate_password_hash("құпиясөз123")
user2_hash = generate_password_hash("құпиясөз123")

execute_query(conn, """
INSERT OR IGNORE INTO Users (username, email, password_hash, first_name, last_name, role) 
VALUES (?, ?, ?, ?, ?, ?)
""", ("admin", "admin@souvenir.kz", admin_hash, "Әкімші", "Жүйе", "admin"))

execute_query(conn, """
INSERT OR IGNORE INTO Users (username, email, password_hash, first_name, last_name, phone) 
VALUES (?, ?, ?, ?, ?, ?)
""", ("aigerim", "aigerim@gmail.com", user1_hash, "Айгерім", "Қуаныш", "+77081234567"))

execute_query(conn, """
INSERT OR IGNORE INTO Users (username, email, password_hash, first_name, last_name, phone) 
VALUES (?, ?, ?, ?, ?, ?)
""", ("denis", "denis@mail.ru", user2_hash, "Денис", "Цой", "+77079876543"))

print("Пайдаланушылар енгізілді")

# Тұтынушыларды енгізу (Customers)
insert_customers = """
INSERT OR IGNORE INTO Customers (name, phone, email, address, city) VALUES
('Айгерім Қ.', '+77081234567', 'aigerim@gmail.com', 'Толе би 59', 'Алматы'),
('Денис Т.', '+77079876543', 'denis@mail.ru', 'Абай 89', 'Алматы'),
('Әлия С.', '+77070001122', 'aliya@outlook.com', 'Достық 12', 'Астана'),
('Санжар Б.', '+77478598271', 'sanzharb@gmail.com', 'Жандосова 45', 'Алматы'),
('Бекзат Ж.', '+77478596271', 'bekzatj@gmail.com', 'Розыбакиева 78', 'Алматы'),
('Дамир К.', '+77478594771', 'damir099@gmail.com', 'Абая 112', 'Шымкент'),
('Диас А.', '+77478591471', 'diko02@gmail.com', 'Ауэзова 56', 'Астана'),
('Тәнирберді Б.', '+77478595571', 'tonib@gmail.com', 'Сейфуллина 34', 'Алматы'),
('Аружан М.', '+77075557777', 'aruzhan@gmail.com', 'Гоголя 23', 'Атырау'),
('Әділ К.', '+77078889999', 'adilkz@gmail.com', 'Байтурсынова 67', 'Қарағанды'),
('Мадина Р.', '+77773456789', 'madina@gmail.com', 'Мәңгілік ел 45', 'Астана'),
('Мирас С.', '+77771234567', 'miras@mail.ru', 'Абылай хана 89', 'Алматы'),
('Нұрсұлтан Е.', '+77775678901', 'nurs@mail.kz', 'Тәуелсіздік 34', 'Ақтөбе'),
('Жанель Д.', '+77071231231', 'zhanel@mail.ru', 'Желтоқсан 56', 'Алматы'),
('Аружан Қ.', '+77075551212', 'aru_kz@gmail.com', 'Әйтеке би 78', 'Шымкент'),
('Мұрат З.', '+77077778888', 'muratzz@gmail.com', 'Момышулы 23', 'Астана'),
('Сабина Ы.', '+77074561234', 'sabina@gmail.com', 'Қабанбай батыра 45', 'Алматы'),
('Ерасыл Н.', '+77071239876', 'yeras@mail.ru', 'Сатпаева 67', 'Қызылорда'),
('Айнұр А.', '+77075674567', 'ainura@gmail.com', 'Шевченко 34', 'Өскемен'),
('Данель Р.', '+77075557755', 'danelr@gmail.com', 'Пушкина 56', 'Павлодар');
"""
execute_query(conn, insert_customers)
print("Тұтынушылар енгізілді")

# Өнімдерді енгізу (Products)
insert_products = """
INSERT OR IGNORE INTO Products (name, price, quantity, category, description) VALUES
('Алтын білезік', 120000, 10, 'Зергерлік бұйымдар', 'Қолмен жасалған сәнді алтын білезік'),
('SAFI әтірі 30мл', 15500, 25, 'Әтірлер', 'Гүл иісті нәзік әтір'),
('Гауһар жүзік', 250000, 5, 'Зергерлік бұйымдар', 'Күміс негіздегі жарқыраған гауһар жүзік'),
('Алтын жүзік', 130000, 8, 'Зергерлік бұйымдар', 'Классикалық алтын жүзік үлгісі'),
('Кілтке ілгіш', 2000, 70, 'Аксессуарлар', 'Қазақстан символы бар естелік ілгіш'),
('SAFI әтірі 50мл', 23000, 15, 'Әтірлер', 'Ұзаққа сақталатын хош иіс'),
('Ағаш қорап', 9500, 10, 'Сувенир', 'Қолмен ойылған ағаш әшекей қорабы'),
('Тері әмиян', 18000, 12, 'Аксессуарлар', 'Сапалы былғары әмиян'),
('Күміс алқа', 32000, 10, 'Зергерлік бұйымдар', 'Әйелдерге арналған күміс алқа'),
('Естелік кесе', 3500, 40, 'Ас ідіс ыдыстары', 'Қазақстан логотипі бар кружка'),
('Футболка', 7500, 30, 'Киім', 'Қазақстан бейнеленген естелік футболка'),
('Мини ту', 1500, 60, 'Сувенир', 'Қазақстан туының үстелдік үлгісі'),
('Магнит', 1200, 80, 'Сувенир', 'Бәйтерек бейнесі бар магнит'),
('Күміс білезік', 28000, 15, 'Зергерлік бұйымдар', 'Күнделікті тағуға арналған күміс білезік'),
('Кристалл әтір 100мл', 42000, 5, 'Әтірлер', 'Сәнді кристалл бөтелкедегі эксклюзив әтір');
"""
execute_query(conn, insert_products)
print("Өнімдер енгізілді")

# Тапсырыстарды енгізу (Orders)
insert_orders = """
INSERT OR IGNORE INTO Orders (customer_id, order_date, total, status) VALUES
(1, '2025-10-01', 155500, 'аяқталды'),
(2, '2025-10-02', 300000, 'аяқталды'),
(3, '2025-10-03', 45500, 'аяқталды'),
(4, '2025-10-04', 220000, 'аяқталды'),
(5, '2025-10-05', 90000, 'аяқталды'),
(6, '2025-10-06', 410000, 'күтілуде'),
(7, '2025-10-07', 250000, 'аяқталды'),
(8, '2025-10-08', 130000, 'аяқталды'),
(9, '2025-10-09', 180000, 'өңделуде'),
(10, '2025-10-10', 75000, 'аяқталды');
"""
execute_query(conn, insert_orders)
print("Тапсырыстар енгізілді")

# Тапсырыс элементтерін енгізу (Order Items)
insert_order_items = """
INSERT OR IGNORE INTO Order_Items (order_id, product_id, quantity, price_each) VALUES
(1, 2, 1, 15500),
(1, 1, 1, 120000),
(2, 3, 1, 250000),
(3, 4, 2, 130000),
(4, 5, 5, 2000),
(5, 6, 1, 23000),
(6, 7, 3, 9500),
(7, 8, 1, 18000),
(8, 9, 1, 32000),
(9, 10, 2, 3500),
(10, 11, 1, 7500);
"""
execute_query(conn, insert_order_items)
print("Тапсырыс элементтері енгізілді")

# Төлемдерді енгізу (Payments)
insert_payments = """
INSERT OR IGNORE INTO Payments (order_id, payment_date, amount, method) VALUES
(1, '2025-10-01', 155500, 'Карта'),
(2, '2025-10-02', 300000, 'Қолма-қол'),
(3, '2025-10-03', 45500, 'Онлайн'),
(4, '2025-10-04', 220000, 'Карта'),
(5, '2025-10-05', 90000, 'Онлайн'),
(6, '2025-10-06', 410000, 'Қолма-қол'),
(7, '2025-10-07', 250000, 'Карта'),
(8, '2025-10-08', 130000, 'Карта'),
(9, '2025-10-09', 180000, 'Қолма-қол'),
(10, '2025-10-10', 75000, 'Онлайн');
"""
execute_query(conn, insert_payments)
print("Төлемдер енгізілді")

# Категорияларды енгізу (Categories)
insert_categories = """
INSERT OR IGNORE INTO Categories (name, description) VALUES
('Зергерлік бұйымдар', 'Дәстүрлі қазақ зергерлік бұйымдары'),
('Әтірлер', 'Қазақ иісі және әтірлер'),
('Сувенир', 'Естелік бұйымдары'),
('Аксессуарлар', 'Кілтшеңбер, магнит және шағын сувенирлер'),
('Ас ідіс ыдыстары', 'Дәстүрлі кеселер, тәрелкелер және керамика'),
('Киім', 'Киім және аксессуарлар');
"""
execute_query(conn, insert_categories)
print("Категориялар енгізілді")

print("\n" + "="*50)
print("✅ БАРЛЫҚ КЕСТЕЛЕР ҚҰРЫЛЫП, ДЕРЕКТЕР ЕНГІЗІЛДІ!")
print("="*50)
print("\nҚұрметті пайдаланушы, сіздің деректер базаңыз дайын!")
print("Енді сіз мынадан бастай аласыз:")
print("1. Браузерде http://localhost:5000 ашыңыз")
print("2. Тіркелу бетіне өтіңіз")
print("3. Жаңа тіркелгі жасаңыз немесе админмен кіріңіз:")
print("   - Логин: admin")
print("   - Пароль: admin123")

conn.close()