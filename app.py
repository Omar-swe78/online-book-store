from __future__ import annotations

import json
import os
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Dict, List, Optional

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "books.json"
USERS_FILE = BASE_DIR / "data" / "users.json"
ORDERS_FILE = BASE_DIR / "data" / "orders.json"


def load_books() -> List[dict]:
    with DATA_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_books(books: List[dict]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with DATA_FILE.open("w", encoding="utf-8") as fh:
        json.dump(books, fh, indent=2)


def load_orders() -> List[dict]:
    if not ORDERS_FILE.exists():
        return []
    with ORDERS_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_orders(orders: List[dict]) -> None:
    ORDERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with ORDERS_FILE.open("w", encoding="utf-8") as fh:
        json.dump(orders, fh, indent=2)


BOOKS = load_books()
BOOK_LOOKUP = {book["id"]: book for book in BOOKS}


def load_users() -> List[dict]:
    if not USERS_FILE.exists():
        return []
    with USERS_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_users(users: List[dict]) -> None:
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with USERS_FILE.open("w", encoding="utf-8") as fh:
        json.dump(users, fh, indent=2)


def find_user(email: str) -> Optional[dict]:
    email = email.strip().lower()
    for user in load_users():
        if user["email"] == email:
            return user
    return None


def ensure_book(func):
    @wraps(func)
    def wrapper(book_id: str, *args, **kwargs):
        book = BOOK_LOOKUP.get(book_id)
        if not book:
            abort(404, description="Book not found")
        return func(book, *args, **kwargs)

    return wrapper


def get_cart() -> Dict[str, int]:
    return session.setdefault("cart", {})


def cart_stats():
    cart = get_cart()
    items = []
    total = 0.0
    for book_id, quantity in cart.items():
        book = BOOK_LOOKUP.get(book_id)
        if not book:
            continue
        subtotal = book["price"] * quantity
        total += subtotal
        items.append(
            {
                "book": book,
                "quantity": quantity,
                "subtotal": subtotal,
            }
        )
    return items, total


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")


@app.context_processor
def inject_globals():
    cart = get_cart()
    count = sum(cart.values())
    current_user = session.get("user")
    return {"cart_count": count, "current_user": current_user}


def is_admin():
    """Check if current user is admin (simple check - can be enhanced)"""
    user = session.get("user")
    if not user:
        return False
    # For demo: admin email is admin@bookstore.com
    return user.get("email") == "admin@bookstore.com"


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_admin():
            flash("Admin access required.", "error")
            return redirect(url_for("home"))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/")
def home():
    """Home page with featured books and categories"""
    # Featured books (top rated)
    featured = sorted(BOOKS, key=lambda x: x.get("rating", 0), reverse=True)[:6]
    # Get all categories/tags
    categories = sorted({tag for book in BOOKS for tag in book.get("tags", [])})
    return render_template("home.html", featured=featured, categories=categories)


@app.route("/catalog")
def catalog():
    """Catalog page with filters and search"""
    query = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "").strip()
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")
    sort_by = request.args.get("sort", "title")  # title, price_low, price_high, rating
    
    books = BOOKS.copy()
    
    # Search filter
    if query:
        books = [
            book
            for book in books
            if query in book["title"].lower() 
            or query in book["author"].lower()
            or query in book.get("description", "").lower()
        ]
    
    # Category filter
    if category:
        books = [book for book in books if category in book.get("tags", [])]
    
    # Price filters
    if min_price:
        try:
            min_val = float(min_price)
            books = [book for book in books if book["price"] >= min_val]
        except ValueError:
            pass
    
    if max_price:
        try:
            max_val = float(max_price)
            books = [book for book in books if book["price"] <= max_val]
        except ValueError:
            pass
    
    # Sorting
    if sort_by == "price_low":
        books.sort(key=lambda x: x["price"])
    elif sort_by == "price_high":
        books.sort(key=lambda x: x["price"], reverse=True)
    elif sort_by == "rating":
        books.sort(key=lambda x: x.get("rating", 0), reverse=True)
    else:  # title
        books.sort(key=lambda x: x["title"])
    
    categories = sorted({tag for book in BOOKS for tag in book.get("tags", [])})
    return render_template(
        "catalog.html", 
        books=books, 
        query=query, 
        category=category,
        min_price=min_price,
        max_price=max_price,
        sort_by=sort_by,
        categories=categories
    )


@app.route("/book/<book_id>")
@ensure_book
def book_detail(book):
    return render_template("book_detail.html", book=book)


@app.post("/cart/add/<book_id>")
@ensure_book
def add_to_cart(book):
    quantity = request.form.get("quantity", "1")
    cart = get_cart()
    try:
        quantity = max(1, int(quantity))
    except ValueError:
        quantity = 1
    cart[book["id"]] = cart.get(book["id"], 0) + quantity
    session.modified = True
    return redirect(url_for("cart_view"))


@app.post("/cart/remove/<book_id>")
@ensure_book
def remove_from_cart(book):
    cart = get_cart()
    if book["id"] in cart:
        del cart[book["id"]]
        session.modified = True
    return redirect(url_for("cart_view"))


@app.post("/cart/update/<book_id>")
@ensure_book
def update_cart_quantity(book):
    cart = get_cart()
    quantity = request.form.get("quantity", "0")
    try:
        quantity = max(0, int(quantity))
        if quantity == 0:
            if book["id"] in cart:
                del cart[book["id"]]
        else:
            # Ensure quantity doesn't exceed inventory
            quantity = min(quantity, book.get("inventory", 999))
            cart[book["id"]] = quantity
        session.modified = True
    except ValueError:
        pass
    return redirect(url_for("cart_view"))


@app.route("/cart")
def cart_view():
    items, total = cart_stats()
    return render_template("cart.html", items=items, total=total)


def normalize_email(email: str) -> str:
    return email.strip().lower()


@app.route("/signup", methods=["GET", "POST"])
def signup():
    error = None
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = normalize_email(request.form.get("email", ""))
        password = request.form.get("password", "")
        if not all([name, email, password]):
            error = "All fields are required."
        elif find_user(email):
            error = "An account with that email already exists."
        else:
            users = load_users()
            users.append(
                {
                    "name": name,
                    "email": email,
                    "password": generate_password_hash(password),
                }
            )
            save_users(users)
            session["user"] = {"name": name, "email": email}
            session.modified = True
            flash("Welcome! Your account was created.", "success")
            return redirect(url_for("home"))
    return render_template("signup.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        email = normalize_email(request.form.get("email", ""))
        password = request.form.get("password", "")
        user = find_user(email)
        if not user or not check_password_hash(user["password"], password):
            error = "Invalid email or password."
        else:
            session["user"] = {"name": user["name"], "email": user["email"]}
            session.modified = True
            flash("Signed in successfully.", "success")
            return redirect(url_for("home"))
    return render_template("login.html", error=error)


@app.post("/logout")
def logout():
    session.pop("user", None)
    session.modified = True
    flash("Signed out.", "info")
    return redirect(url_for("home"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    """Checkout page for placing orders"""
    items, total = cart_stats()
    
    if not items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart_view"))
    
    if request.method == "POST":
        # Get shipping information
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state", "").strip()
        zip_code = request.form.get("zip", "").strip()
        
        if not all([name, email, address, city, state, zip_code]):
            flash("All shipping fields are required.", "error")
            return render_template("checkout.html", items=items, total=total)
        
        # Create order
        orders = load_orders()
        order_id = f"ORD{len(orders) + 1:04d}"
        order = {
            "id": order_id,
            "user_email": session.get("user", {}).get("email", email),
            "date": datetime.now().isoformat(),
            "shipping": {
                "name": name,
                "email": email,
                "address": address,
                "city": city,
                "state": state,
                "zip": zip_code,
            },
            "items": [
                {
                    "book_id": item["book"]["id"],
                    "title": item["book"]["title"],
                    "quantity": item["quantity"],
                    "price": item["book"]["price"],
                    "subtotal": item["subtotal"],
                }
                for item in items
            ],
            "total": total,
            "status": "pending",
        }
        orders.append(order)
        save_orders(orders)
        
        # Clear cart
        session["cart"] = {}
        session.modified = True
        
        flash(f"Order {order_id} placed successfully! Thank you for your purchase.", "success")
        return redirect(url_for("order_history"))
    
    # Pre-fill with user info if logged in
    user = session.get("user", {})
    return render_template(
        "checkout.html", 
        items=items, 
        total=total,
        user_name=user.get("name", ""),
        user_email=user.get("email", "")
    )


@app.route("/orders")
def order_history():
    """Order history page for logged-in users"""
    user = session.get("user")
    if not user:
        flash("Please log in to view your order history.", "error")
        return redirect(url_for("login"))
    
    user_email = user.get("email")
    all_orders = load_orders()
    # Ensure all_orders is a list
    if not isinstance(all_orders, list):
        all_orders = []
    
    # Filter orders by user email
    user_orders = [order for order in all_orders if isinstance(order, dict) and order.get("user_email") == user_email]
    # Sort by date (newest first)
    user_orders.sort(key=lambda x: x.get("date", ""), reverse=True)
    
    return render_template("order_history.html", user_orders=user_orders)


@app.route("/admin")
@admin_required
def admin_dashboard():
    """Admin dashboard for managing books, categories, and users"""
    books = BOOKS
    users = load_users()
    orders = load_orders()
    categories = sorted({tag for book in BOOKS for tag in book.get("tags", [])})
    
    # Stats
    total_books = len(books)
    total_users = len(users)
    total_orders = len(orders)
    total_revenue = sum(order.get("total", 0) for order in orders)
    
    return render_template(
        "admin.html",
        books=books,
        users=users,
        orders=orders,
        categories=categories,
        stats={
            "total_books": total_books,
            "total_users": total_users,
            "total_orders": total_orders,
            "total_revenue": total_revenue,
        }
    )


@app.route("/admin/book/add", methods=["GET", "POST"])
@admin_required
def admin_add_book():
    """Add a new book"""
    if request.method == "POST":
        books = load_books()
        new_id = f"b{len(books) + 1}"
        book = {
            "id": new_id,
            "title": request.form.get("title", "").strip(),
            "author": request.form.get("author", "").strip(),
            "price": float(request.form.get("price", 0)),
            "rating": float(request.form.get("rating", 0)),
            "cover": request.form.get("cover", "").strip(),
            "tags": [tag.strip() for tag in request.form.get("tags", "").split(",") if tag.strip()],
            "description": request.form.get("description", "").strip(),
            "inventory": int(request.form.get("inventory", 0)),
        }
        books.append(book)
        save_books(books)
        # Reload BOOKS and BOOK_LOOKUP
        global BOOKS, BOOK_LOOKUP
        BOOKS = books
        BOOK_LOOKUP = {b["id"]: b for b in BOOKS}
        flash("Book added successfully!", "success")
        return redirect(url_for("admin_dashboard"))
    
    categories = sorted({tag for book in BOOKS for tag in book.get("tags", [])})
    return render_template("admin_add_book.html", categories=categories)


@app.route("/admin/book/<book_id>/edit", methods=["GET", "POST"])
@admin_required
@ensure_book
def admin_edit_book(book):
    """Edit an existing book"""
    if request.method == "POST":
        books = load_books()
        for i, b in enumerate(books):
            if b["id"] == book["id"]:
                books[i] = {
                    "id": book["id"],
                    "title": request.form.get("title", "").strip(),
                    "author": request.form.get("author", "").strip(),
                    "price": float(request.form.get("price", 0)),
                    "rating": float(request.form.get("rating", 0)),
                    "cover": request.form.get("cover", "").strip(),
                    "tags": [tag.strip() for tag in request.form.get("tags", "").split(",") if tag.strip()],
                    "description": request.form.get("description", "").strip(),
                    "inventory": int(request.form.get("inventory", 0)),
                }
                break
        save_books(books)
        # Reload BOOKS and BOOK_LOOKUP
        global BOOKS, BOOK_LOOKUP
        BOOKS = books
        BOOK_LOOKUP = {b["id"]: b for b in BOOKS}
        flash("Book updated successfully!", "success")
        return redirect(url_for("admin_dashboard"))
    
    categories = sorted({tag for book in BOOKS for tag in book.get("tags", [])})
    return render_template("admin_edit_book.html", book=book, categories=categories)


@app.post("/admin/book/<book_id>/delete")
@admin_required
@ensure_book
def admin_delete_book(book):
    """Delete a book"""
    books = load_books()
    books = [b for b in books if b["id"] != book["id"]]
    save_books(books)
    # Reload BOOKS and BOOK_LOOKUP
    global BOOKS, BOOK_LOOKUP
    BOOKS = books
    BOOK_LOOKUP = {b["id"]: b for b in BOOKS}
    flash("Book deleted successfully!", "success")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
