import os
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # App remains runnable if optional .env support is absent.
    def load_dotenv():
        return False
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from modules.prediction import feedback_factor, predict_servings
from modules.vision import analyze_food_waste

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-change-this-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///dswar.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = str(BASE_DIR / "static" / "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(30), default="Kitchen Staff")

class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    meal = db.Column(db.String(30), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    active = db.Column(db.Boolean, default=True)

class InventoryItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=False)
    reorder_level = db.Column(db.Float, nullable=False)

class DailyOperation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    operation_date = db.Column(db.Date, nullable=False)
    meal = db.Column(db.String(30), nullable=False)
    predicted_servings = db.Column(db.Integer, nullable=False)
    actual_servings = db.Column(db.Integer, nullable=False)
    correction_factor = db.Column(db.Float, default=1.0)
    notes = db.Column(db.String(300))

class WasteAudit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    audit_date = db.Column(db.Date, nullable=False, default=date.today)
    meal = db.Column(db.String(30), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    waste_kg = db.Column(db.Float, nullable=False)
    image_filename = db.Column(db.String(150))
    ai_confidence = db.Column(db.Integer)
    ai_note = db.Column(db.String(300))

@login_manager.user_loader
def load_user(user_id): return db.session.get(User, int(user_id))

def current_correction():
    last = DailyOperation.query.order_by(DailyOperation.operation_date.desc(), DailyOperation.id.desc()).first()
    return last.correction_factor if last else 1.0

def historical_average(meal):
    ops = DailyOperation.query.filter_by(meal=meal).all()
    return round(sum(o.actual_servings for o in ops) / len(ops)) if ops else 180

@app.route("/")
@login_required
def dashboard():
    today = date.today()
    total_waste = db.session.query(db.func.coalesce(db.func.sum(WasteAudit.waste_kg), 0)).scalar()
    week_start = today - timedelta(days=6)
    week_waste = db.session.query(db.func.coalesce(db.func.sum(WasteAudit.waste_kg), 0)).filter(WasteAudit.audit_date >= week_start).scalar()
    lunch_prediction = predict_servings(today, "Lunch", current_correction(), historical_average("Lunch"))
    recent = DailyOperation.query.order_by(DailyOperation.operation_date.desc()).limit(6).all()
    low_stock = InventoryItem.query.filter(InventoryItem.quantity <= InventoryItem.reorder_level).all()
    audits = WasteAudit.query.order_by(WasteAudit.audit_date.desc()).limit(4).all()
    return render_template("dashboard.html", today=today, lunch_prediction=lunch_prediction, total_waste=total_waste,
                           week_waste=week_waste, recent=recent, low_stock=low_stock, audits=audits,
                           correction=current_correction())

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    if request.method == "POST":
        user = User.query.filter_by(email=request.form.get("email", "").lower()).first()
        if user and check_password_hash(user.password_hash, request.form.get("password", "")):
            login_user(user); return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout(): logout_user(); return redirect(url_for("login"))

@app.route("/operations", methods=["GET", "POST"])
@login_required
def operations():
    if request.method == "POST":
        d = datetime.strptime(request.form["operation_date"], "%Y-%m-%d").date()
        meal, predicted, actual = request.form["meal"], int(request.form["predicted"]), int(request.form["actual"])
        related_waste = db.session.query(db.func.coalesce(db.func.sum(WasteAudit.waste_kg), 0)).filter_by(audit_date=d, meal=meal).scalar()
        op = DailyOperation(operation_date=d, meal=meal, predicted_servings=predicted, actual_servings=actual,
            correction_factor=feedback_factor(predicted, actual, related_waste), notes=request.form.get("notes"))
        db.session.add(op); db.session.commit(); flash("Daily operation saved and feedback factor updated.", "success")
        return redirect(url_for("operations"))
    entries = DailyOperation.query.order_by(DailyOperation.operation_date.desc()).limit(15).all()
    return render_template("operations.html", entries=entries, today=date.today().isoformat())

@app.route("/api/predict")
@login_required
def api_predict():
    d = datetime.strptime(request.args.get("date", date.today().isoformat()), "%Y-%m-%d").date()
    meal = request.args.get("meal", "Lunch")
    return jsonify(prediction=predict_servings(d, meal, current_correction(), historical_average(meal)), correction=current_correction())

@app.route("/waste", methods=["GET", "POST"])
@login_required
def waste():
    if request.method == "POST":
        image = request.files.get("image"); filename = None
        analysis = {"category": request.form.get("category", "Mixed food waste"), "confidence": 0, "note": "Manual category selection."}
        if image and image.filename:
            ext = Path(secure_filename(image.filename)).suffix.lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                flash("Please upload a JPG, PNG, or WEBP image.", "danger"); return redirect(url_for("waste"))
            filename = f"{uuid.uuid4().hex}{ext}"; image.save(Path(app.config["UPLOAD_FOLDER"]) / filename)
            analysis = analyze_food_waste(Path(app.config["UPLOAD_FOLDER"]) / filename)
        audit = WasteAudit(audit_date=datetime.strptime(request.form["audit_date"], "%Y-%m-%d").date(), meal=request.form["meal"],
            category=request.form.get("category") or analysis["category"], waste_kg=float(request.form["waste_kg"]), image_filename=filename,
            ai_confidence=analysis["confidence"], ai_note=analysis["note"])
        db.session.add(audit); db.session.commit(); flash("Waste audit recorded. The weight remains a manual measurement.", "success")
        return redirect(url_for("waste"))
    audits = WasteAudit.query.order_by(WasteAudit.audit_date.desc()).all()
    return render_template("waste.html", audits=audits, today=date.today().isoformat())

@app.route("/menu", methods=["GET", "POST"])
@login_required
def menu():
    if request.method == "POST":
        db.session.add(MenuItem(name=request.form["name"], meal=request.form["meal"], category=request.form["category"])); db.session.commit()
        flash("Menu item added.", "success"); return redirect(url_for("menu"))
    return render_template("menu.html", items=MenuItem.query.order_by(MenuItem.meal, MenuItem.name).all())

@app.route("/inventory", methods=["GET", "POST"])
@login_required
def inventory():
    if request.method == "POST":
        db.session.add(InventoryItem(name=request.form["name"], quantity=float(request.form["quantity"]), unit=request.form["unit"], reorder_level=float(request.form["reorder_level"])))
        db.session.commit(); flash("Inventory item added.", "success"); return redirect(url_for("inventory"))
    return render_template("inventory.html", items=InventoryItem.query.order_by(InventoryItem.name).all())

@app.route("/analytics")
@login_required
def analytics():
    operations_data = DailyOperation.query.order_by(DailyOperation.operation_date).all()
    waste_data = WasteAudit.query.order_by(WasteAudit.audit_date).all()
    category_rows = db.session.query(WasteAudit.category, db.func.sum(WasteAudit.waste_kg)).group_by(WasteAudit.category).all()
    return render_template("analytics.html", operations_data=operations_data, waste_data=waste_data, category_rows=category_rows)

def seed_data():
    if User.query.first(): return
    db.session.add(User(name="Demo Admin", email="admin@dswar.local", password_hash=generate_password_hash("demo123"), role="Administrator"))
    db.session.add(User(name="Kitchen Team", email="kitchen@dswar.local", password_hash=generate_password_hash("demo123"), role="Kitchen Staff"))
    for name, meal, category in [("Vegetable Pulao", "Lunch", "Grains"), ("Dal Tadka", "Lunch", "Protein"), ("Idli & Sambar", "Breakfast", "South Indian"), ("Chapati & Curry", "Dinner", "Main course")]: db.session.add(MenuItem(name=name, meal=meal, category=category))
    for row in [("Rice", 42, "kg", 25), ("Tomatoes", 9, "kg", 12), ("Lentils", 18, "kg", 10), ("Cooking Oil", 7, "L", 8)]: db.session.add(InventoryItem(name=row[0], quantity=row[1], unit=row[2], reorder_level=row[3]))
    base = date.today() - timedelta(days=7)
    for i in range(7):
        predicted = 176 + (i % 3) * 5; actual = predicted + [-8, 5, -3, 7, -12, -18, -20][i]; waste = [5.2, 4.1, 5.8, 3.5, 6.4, 3.0, 2.8][i]
        db.session.add(DailyOperation(operation_date=base + timedelta(days=i), meal="Lunch", predicted_servings=predicted, actual_servings=actual, correction_factor=feedback_factor(predicted, actual, waste), notes="Seeded demo record"))
        db.session.add(WasteAudit(audit_date=base + timedelta(days=i), meal="Lunch", category=["Rice / grains", "Vegetable / salad", "Prepared food / curry"][i % 3], waste_kg=waste, ai_confidence=68, ai_note="Seeded demo visual result."))
    db.session.commit()

with app.app_context():
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    db.create_all(); seed_data()

if __name__ == "__main__": app.run(debug=True)
