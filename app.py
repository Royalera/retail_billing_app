"""
Retail Shop Billing System - Python backend

Tech Stack: Python (http.server, sqlite3, datetime), HTML, CSS, JavaScript
Extra technology added: PDF bill generation (built with Python only,
no external library) + printable bill layout.

EASIEST WAY TO RUN ON MAC (single file):
  1. Open Terminal (or VS Code Terminal)
  2. Type:  python3  then press Space
  3. Drag this file into the Terminal window
  4. Press Enter. Your browser will open automatically.
  Do NOT use VS Code Live Server (Go Live / port 5500) - it cannot run Python.

Features:
- Add products with price and stock; stock reduces automatically on billing
- Create a customer bill in seconds: subtotal, discount, GST, final amount
- Every bill saved in SQLite with bill number and date; search old bills
- Print the bill, or download it as a formatted text file or PDF

No download / pip install is needed. Everything used here comes
built into Python 3.
"""

import json
import os
import sqlite3
import threading
import webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "shop.db")
PORT = 8003
SHOP_NAME = "Shree General Store"

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}

SAMPLE_PRODUCTS = [
    ("Tata Salt 1kg", "Groceries", 28, 50),
    ("Amul Milk 500ml", "Dairy", 27, 40),
    ("Aashirvaad Atta 5kg", "Groceries", 245, 20),
    ("Parle-G Biscuits", "Snacks", 10, 100),
    ("Tata Tea Gold 250g", "Groceries", 145, 25),
    ("Colgate Toothpaste 150g", "Personal Care", 95, 30),
    ("Surf Excel 1kg", "Household", 118, 18),
    ("Maggi Noodles 70g", "Snacks", 14, 80),
    ("Fortune Sunflower Oil 1L", "Groceries", 135, 22),
    ("Notebook A4", "Stationery", 60, 35),
]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS products (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   name TEXT NOT NULL,
                   category TEXT NOT NULL DEFAULT 'General',
                   price REAL NOT NULL,
                   stock INTEGER NOT NULL DEFAULT 0,
                   created_at TEXT NOT NULL
               )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS bills (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   bill_no TEXT NOT NULL UNIQUE,
                   customer_name TEXT NOT NULL DEFAULT 'Walk-in Customer',
                   customer_phone TEXT NOT NULL DEFAULT '',
                   payment_method TEXT NOT NULL DEFAULT 'Cash',
                   subtotal REAL NOT NULL,
                   discount_percent REAL NOT NULL DEFAULT 0,
                   discount_amount REAL NOT NULL DEFAULT 0,
                   gst_percent REAL NOT NULL DEFAULT 0,
                   gst_amount REAL NOT NULL DEFAULT 0,
                   total REAL NOT NULL,
                   created_at TEXT NOT NULL
               )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS bill_items (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   bill_id INTEGER NOT NULL,
                   product_name TEXT NOT NULL,
                   price REAL NOT NULL,
                   quantity INTEGER NOT NULL,
                   amount REAL NOT NULL,
                   FOREIGN KEY (bill_id) REFERENCES bills (id)
               )"""
        )
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            now = datetime.now().isoformat(timespec="seconds")
            conn.executemany(
                "INSERT INTO products (name, category, price, stock, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                [(n, c, p, s, now) for n, c, p, s in SAMPLE_PRODUCTS],
            )


def bill_with_items(conn, bill_row):
    bill = dict(bill_row)
    items = conn.execute(
        "SELECT product_name, price, quantity, amount FROM bill_items "
        "WHERE bill_id = ? ORDER BY id",
        (bill["id"],),
    ).fetchall()
    bill["items"] = [dict(i) for i in items]
    return bill


def get_data():
    today = date.today().isoformat()
    month = today[:7]
    with get_connection() as conn:
        products = [dict(r) for r in conn.execute(
            "SELECT * FROM products ORDER BY name").fetchall()]
        bill_rows = conn.execute(
            "SELECT * FROM bills ORDER BY id DESC").fetchall()
        bills = [bill_with_items(conn, r) for r in bill_rows]
    today_bills = [b for b in bills if b["created_at"].startswith(today)]
    month_bills = [b for b in bills if b["created_at"].startswith(month)]
    top = {}
    for b in bills:
        for item in b["items"]:
            entry = top.setdefault(item["product_name"], {"name": item["product_name"],
                                                          "quantity": 0, "amount": 0})
            entry["quantity"] += item["quantity"]
            entry["amount"] += item["amount"]
    return {
        "shop_name": SHOP_NAME,
        "products": products,
        "bills": bills,
        "stats": {
            "today_sales": round(sum(b["total"] for b in today_bills), 2),
            "today_bills": len(today_bills),
            "month_sales": round(sum(b["total"] for b in month_bills), 2),
            "month_bills": len(month_bills),
            "total_products": len(products),
            "low_stock": [p for p in products if p["stock"] <= 5],
            "top_products": sorted(top.values(), key=lambda x: -x["quantity"])[:5],
        },
    }


def format_bill_text(bill):
    lines = []
    lines.append("=" * 46)
    lines.append(SHOP_NAME.center(46))
    lines.append("Retail Shop Billing System".center(46))
    lines.append("=" * 46)
    lines.append(f"Bill No : {bill['bill_no']}")
    lines.append(f"Date    : {bill['created_at'].replace('T', ' ')}")
    lines.append(f"Customer: {bill['customer_name']}")
    if bill["customer_phone"]:
        lines.append(f"Phone   : {bill['customer_phone']}")
    lines.append(f"Payment : {bill['payment_method']}")
    lines.append("-" * 46)
    lines.append(f"{'Item':<24}{'Qty':>4}{'Price':>8}{'Amount':>10}")
    lines.append("-" * 46)
    for item in bill["items"]:
        lines.append(
            f"{item['product_name'][:24]:<24}{item['quantity']:>4}"
            f"{item['price']:>8.2f}{item['amount']:>10.2f}"
        )
    lines.append("-" * 46)
    lines.append(f"{'Subtotal':<36}{bill['subtotal']:>10.2f}")
    if bill["discount_amount"]:
        label = f"Discount ({bill['discount_percent']:g}%)"
        lines.append(f"{label:<36}{-bill['discount_amount']:>10.2f}")
    if bill["gst_amount"]:
        label = f"GST ({bill['gst_percent']:g}%)"
        lines.append(f"{label:<36}{bill['gst_amount']:>10.2f}")
    lines.append("=" * 46)
    lines.append(f"{'TOTAL PAYABLE (Rs.)':<36}{bill['total']:>10.2f}")
    lines.append("=" * 46)
    lines.append("Thank you for shopping with us!".center(46))
    return "\n".join(lines) + "\n"


def make_pdf(text):
    """Create a simple one-page PDF from bill text using only Python."""
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_lines = ["BT", "/F1 11 Tf", "50 790 Td", "14 TL"]
    for line in text.splitlines():
        stream_lines.append(f"({esc(line)}) Tj")
        stream_lines.append("T*")
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n".encode()
    pdf += b"0000000000 65535 f \n"
    for off in offsets:
        pdf += f"{off:010d} 00000 n \n".encode()
    pdf += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF").encode()
    return bytes(pdf)


class BillingHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"{self.command} {self.path}")

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def do_GET(self):
        path = urlparse(self.path).path
        if path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            file_path = os.path.join(BASE_DIR, filename)
            if not os.path.exists(file_path):
                self.send_json({"error": "File not found."}, 404)
                return
            with open(file_path, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/data":
            self.send_json(get_data())
            return
        if path.startswith("/api/bills/") and (path.endswith(".txt") or path.endswith(".pdf")):
            bill_id = path.split("/")[3].split(".")[0]
            with get_connection() as conn:
                row = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
                if row is None:
                    self.send_json({"error": "Bill not found."}, 404)
                    return
                bill = bill_with_items(conn, row)
            text = format_bill_text(bill)
            if path.endswith(".pdf"):
                body = make_pdf(text)
                content_type = "application/pdf"
                filename = bill["bill_no"] + ".pdf"
            else:
                body = text.encode("utf-8")
                content_type = "text/plain; charset=utf-8"
                filename = bill["bill_no"] + ".txt"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_json({"error": "Page not found."}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            data = self.read_json()
        except (ValueError, UnicodeDecodeError):
            self.send_json({"error": "Invalid data sent."}, 400)
            return
        if path == "/api/products":
            self.save_product(data)
        elif path == "/api/bills":
            self.create_bill(data)
        else:
            self.send_json({"error": "Page not found."}, 404)

    def do_PUT(self):
        path = urlparse(self.path).path
        try:
            data = self.read_json()
        except (ValueError, UnicodeDecodeError):
            self.send_json({"error": "Invalid data sent."}, 400)
            return
        if path.startswith("/api/products/"):
            self.save_product(data, product_id=path.split("/")[3])
        else:
            self.send_json({"error": "Page not found."}, 404)

    def do_DELETE(self):
        path = urlparse(self.path).path
        if path.startswith("/api/products/"):
            with get_connection() as conn:
                conn.execute("DELETE FROM products WHERE id = ?", (path.split("/")[3],))
            self.send_json({"message": "Product deleted."})
        else:
            self.send_json({"error": "Page not found."}, 404)

    def save_product(self, data, product_id=None):
        name = str(data.get("name", "")).strip()
        category = str(data.get("category", "General")).strip() or "General"
        try:
            price = float(data.get("price", 0))
            stock = int(data.get("stock", 0))
        except (TypeError, ValueError):
            self.send_json({"error": "Please enter a valid price and stock."}, 400)
            return
        if not name or price <= 0 or stock < 0:
            self.send_json({"error": "Enter product name, price above 0, and stock."}, 400)
            return
        with get_connection() as conn:
            if product_id:
                conn.execute(
                    "UPDATE products SET name=?, category=?, price=?, stock=? WHERE id=?",
                    (name, category, price, stock, product_id),
                )
                self.send_json({"message": f"Product '{name}' updated."})
            else:
                conn.execute(
                    "INSERT INTO products (name, category, price, stock, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (name, category, price, stock,
                     datetime.now().isoformat(timespec="seconds")),
                )
                self.send_json({"message": f"Product '{name}' added."}, 201)

    def create_bill(self, data):
        items = data.get("items") or []
        if not items:
            self.send_json({"error": "Add at least one product to the bill."}, 400)
            return
        try:
            discount_percent = float(data.get("discount_percent", 0) or 0)
            gst_percent = float(data.get("gst_percent", 0) or 0)
        except (TypeError, ValueError):
            self.send_json({"error": "Discount and GST must be numbers."}, 400)
            return
        if not (0 <= discount_percent <= 100) or not (0 <= gst_percent <= 100):
            self.send_json({"error": "Discount and GST must be between 0 and 100."}, 400)
            return
        customer = str(data.get("customer_name", "")).strip() or "Walk-in Customer"
        phone = str(data.get("customer_phone", "")).strip()
        payment = str(data.get("payment_method", "Cash")).strip() or "Cash"

        with get_connection() as conn:
            bill_items = []
            subtotal = 0.0
            for entry in items:
                try:
                    product_id = int(entry.get("product_id"))
                    quantity = int(entry.get("quantity", 0))
                except (TypeError, ValueError):
                    self.send_json({"error": "Invalid product in bill."}, 400)
                    return
                product = conn.execute(
                    "SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
                if product is None:
                    self.send_json({"error": "One product was not found."}, 400)
                    return
                if quantity <= 0:
                    self.send_json({"error": "Quantity must be at least 1."}, 400)
                    return
                if quantity > product["stock"]:
                    self.send_json(
                        {"error": f"Only {product['stock']} left in stock for "
                                  f"'{product['name']}'."}, 400)
                    return
                amount = round(product["price"] * quantity, 2)
                subtotal += amount
                bill_items.append((product, quantity, amount))

            subtotal = round(subtotal, 2)
            discount_amount = round(subtotal * discount_percent / 100, 2)
            taxable = subtotal - discount_amount
            gst_amount = round(taxable * gst_percent / 100, 2)
            total = round(taxable + gst_amount, 2)

            today = date.today()
            count_today = conn.execute(
                "SELECT COUNT(*) FROM bills WHERE created_at LIKE ?",
                (today.isoformat() + "%",)).fetchone()[0]
            bill_no = f"INV-{today.strftime('%Y%m%d')}-{count_today + 1:04d}"
            now = datetime.now().isoformat(timespec="seconds")
            cursor = conn.execute(
                """INSERT INTO bills (bill_no, customer_name, customer_phone,
                       payment_method, subtotal, discount_percent, discount_amount,
                       gst_percent, gst_amount, total, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (bill_no, customer, phone, payment, subtotal, discount_percent,
                 discount_amount, gst_percent, gst_amount, total, now),
            )
            bill_id = cursor.lastrowid
            for product, quantity, amount in bill_items:
                conn.execute(
                    "INSERT INTO bill_items (bill_id, product_name, price, quantity, amount) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (bill_id, product["name"], product["price"], quantity, amount),
                )
                conn.execute(
                    "UPDATE products SET stock = stock - ? WHERE id = ?",
                    (quantity, product["id"]),
                )
            row = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
            bill = bill_with_items(conn, row)
        self.send_json({"message": f"Bill {bill_no} created successfully.",
                        "bill": bill}, 201)


def main():
    init_db()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), BillingHandler)
    print("=" * 50)
    print("        RETAIL SHOP BILLING SYSTEM")
    print("=" * 50)
    print(f"Open this in your browser:  http://localhost:{PORT}")
    print("Press Control + C in this terminal to stop the server.")
    threading.Timer(0.8, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped. Bye!")


if __name__ == "__main__":
    main()
