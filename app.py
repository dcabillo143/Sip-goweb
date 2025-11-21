from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy

# ==========================================================
# APP SETUP
# ==========================================================
app = Flask(__name__)
app.secret_key = "sip_and_go_secret_key"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///sipandgo.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ==========================================================
# MODELS
# ==========================================================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))
    price = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_email = db.Column(db.String(120), nullable=False)
    items = db.Column(db.String(500), nullable=False)
    total_price = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default="Pending")
    # pickup_time and created_at removed

# ==========================================================
# ROUTES
# ==========================================================
@app.route("/")
def home():
    return render_template("index.html", title="Sip&Go - Home")

@app.route("/about")
def about():
    return render_template("about.html", title="Sip&Go - About")

@app.route("/contact")
def contact():
    return render_template("contact.html", title="Sip&Go - Contact")

@app.route("/menu", methods=["GET", "POST"])
def menu():
    items = MenuItem.query.all()
    if request.method == "POST":
        cart = session.get("cart", {})
        for item in items:
            qty_str = request.form.get(f"qty_{item.id}", "0")
            try:
                qty = int(qty_str)
            except ValueError:
                qty = 0
            if qty > 0:
                cart[item.name] = cart.get(item.name, 0) + qty
        session["cart"] = cart
        flash("Items added to cart.")
        return redirect(url_for("cart"))
    return render_template("menu.html", title="Sip&Go - Menu", items=items)

@app.route("/cart")
def cart():
    cart = session.get("cart", {})
    return render_template("cart.html", title="Sip&Go - Your Cart", cart=cart)

@app.route("/checkout")
def checkout():
    cart = session.get("cart", {})
    if not session.get("user"):
        flash("Please login to place an order.")
        return redirect(url_for("login"))

    if cart:
        total_price = sum(5.0 for _ in cart)  # simple placeholder
        new_order = Order(
            customer_email=session["user"],
            items=", ".join(cart.keys()),
            total_price=total_price
        )
        db.session.add(new_order)
        db.session.commit()
        session["cart"] = {}
        flash("Order placed successfully!")
        return redirect(url_for("my_orders"))
    else:
        flash("Your cart is empty.")
        return redirect(url_for("menu"))

# ==========================================================
# AUTHENTICATION
# ==========================================================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        if not email or not password:
            flash("Email and password are required.")
            return redirect(url_for("register"))

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("Email already registered.")
            return redirect(url_for("register"))

        new_user = User(email=email, password=password)
        db.session.add(new_user)
        db.session.commit()

        session["user"] = new_user.email
        session["is_admin"] = new_user.is_admin
        flash("Registered successfully.")
        return redirect(url_for("home"))

    return render_template("register.html", title="Register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email, password=password).first()
        if user:
            session["user"] = user.email
            session["is_admin"] = user.is_admin
            flash("Login successful.")
            return redirect(url_for("home"))
        else:
            flash("Invalid email or password.")
            return redirect(url_for("login"))

    return render_template("login.html", title="Login")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("home"))

# ==========================================================
# ADMIN PANEL
# ==========================================================
@app.route("/admin")
def admin():
    if not session.get("is_admin"):
        flash("Access denied.")
        return redirect(url_for("login"))

    items = MenuItem.query.all()
    users = User.query.all()
    orders = Order.query.all()
    return render_template("admin.html", title="Admin Dashboard", items=items, users=users, orders=orders)

@app.route("/admin/create_order", methods=["POST"])
def create_order():
    if not session.get("is_admin"):
        flash("Access denied.")
        return redirect(url_for("login"))

    email = request.form.get("email")
    items = request.form.get("items")
    price_str = request.form.get("price")

    if not email or not items or not price_str:
        flash("Please fill in all fields.")
        return redirect(url_for("admin"))

    try:
        total_price = float(price_str)
    except ValueError:
        flash("Invalid price format.")
        return redirect(url_for("admin"))

    new_order = Order(
        customer_email=email,
        items=items,
        total_price=total_price
    )
    db.session.add(new_order)
    db.session.commit()
    flash("Order created successfully.")
    return redirect(url_for("admin"))

@app.route("/admin/update_order/<int:order_id>", methods=["POST"])
def update_order(order_id):
    if not session.get("is_admin"):
        flash("Access denied.")
        return redirect(url_for("login"))

    order = Order.query.get(order_id)
    if not order:
        flash("Order not found.")
        return redirect(url_for("admin"))

    order.status = request.form.get("status", order.status)
    db.session.commit()
    flash("Order updated successfully.")
    return redirect(url_for("admin"))

@app.route("/admin/delete_order/<int:order_id>")
def delete_order(order_id):
    if not session.get("is_admin"):
        flash("Access denied.")
        return redirect(url_for("login"))

    order = Order.query.get(order_id)
    if order:
        db.session.delete(order)
        db.session.commit()
        flash("Order deleted.")
    return redirect(url_for("admin"))

# ==========================================================
# USER ORDERS
# ==========================================================
@app.route("/my_orders")
def my_orders():
    if not session.get("user"):
        flash("Please login first.")
        return redirect(url_for("login"))

    email = session.get("user")
    orders = Order.query.filter_by(customer_email=email).all()
    return render_template("my_orders.html", title="My Orders", orders=orders)

# ==========================================================
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        # Create default admin if missing
        if not User.query.filter_by(email="admin@sipandgo.com").first():
            admin_user = User(email="admin@sipandgo.com", password="admin123", is_admin=True)
            db.session.add(admin_user)
            db.session.commit()
            print("✅ Default admin: admin@sipandgo.com / admin123")

    app.run(debug=True)