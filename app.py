import os
import secrets
import logging
from datetime import datetime, timedelta, date
from decimal import Decimal, InvalidOperation

from flask import Flask, abort, send_from_directory, render_template, request, redirect, url_for, flash, make_response, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Estrutura plana: todos os ficheiros ficam na raiz do repositório (sem pastas).
app = Flask(__name__, template_folder=BASE_DIR, static_folder=None)

@app.route("/static/<path:filename>", endpoint="static")
def static_files(filename):
    # Só o CSS é público; app.py e os restantes ficheiros nunca são servidos.
    if filename != "style.css":
        abort(404)
    return send_from_directory(BASE_DIR, "style.css", max_age=3600)

# Canais de pagamento: o número móvel foi indicado pelo responsável do projeto.
UNITEL_MONEY_NUMBER = os.environ.get("UNITEL_MONEY_NUMBER", "947 463 471")
BAI_PAYMENT_DETAILS = os.environ.get("BAI_PAYMENT_DETAILS", "")

# Em produção, PostgreSQL e uma chave persistente são obrigatórios.
# Localmente, SQLite continua disponível para desenvolvimento.
is_render = bool(os.environ.get("RENDER"))
raw_database_url = os.environ.get("DATABASE_URL", "").strip()
if raw_database_url:
    database_url = raw_database_url
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
elif is_render:
    raise RuntimeError(
        "DATABASE_URL não configurada. Liga uma base PostgreSQL existente ao serviço CotaFácil no Render."
    )
else:
    database_url = "sqlite:///cotafacil.db"

secret_key = os.environ.get("SECRET_KEY", "").strip()
if not secret_key and is_render:
    raise RuntimeError(
        "SECRET_KEY não configurada. Define uma chave privada e persistente em Render > Environment."
    )
if not secret_key:
    # Apenas para desenvolvimento local; nunca é usado no Render.
    secret_key = secrets.token_urlsafe(48)

app.config["SECRET_KEY"] = secret_key
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "1" if os.environ.get("RENDER") else "0") == "1"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Inicia sessão para continuares."
login_manager.login_message_category = "warning"

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    trial_started_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    @property
    def trial_end(self):
        return self.trial_started_at + timedelta(days=30)

class Simulation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    product = db.Column(db.String(140), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    purchase_total_kz = db.Column(db.Numeric(14, 2), nullable=False)
    freight_kz = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    other_costs_kz = db.Column(db.Numeric(14, 2), default=0, nullable=False)
    selling_price_unit_kz = db.Column(db.Numeric(14, 2), nullable=False)
    total_cost_kz = db.Column(db.Numeric(14, 2), nullable=False)
    unit_cost_kz = db.Column(db.Numeric(14, 2), nullable=False)
    revenue_kz = db.Column(db.Numeric(14, 2), nullable=False)
    estimated_profit_kz = db.Column(db.Numeric(14, 2), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class StockItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    product = db.Column(db.String(140), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_cost_kz = db.Column(db.Numeric(14, 2), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    @property
    def total_value(self):
        return Decimal(self.quantity) * Decimal(self.unit_cost_kz)

@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except Exception:
        app.logger.exception("Falha ao carregar sessão de utilizador; verifica a base de dados.")
        db.session.rollback()
        return None

@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.is_secure or app.config["SESSION_COOKIE_SECURE"]:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

@app.template_filter("kz")
def kz(value):
    try:
        return f"{Decimal(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "0,00"

@app.context_processor
def inject_globals():
    return {"today": date.today()}

@app.route("/google4a5cd989738543d6.html", methods=["GET"])
def google_site_verification():
    # Token preserved from the user's earlier Mukanda/MacTech Google verification file.
    # Google only accepts it for the Search Console property for which it was issued.
    response = make_response("google-site-verification: google4a5cd989738543d6.html", 200)
    response.headers["Content-Type"] = "text/html; charset=utf-8"
    response.headers["Cache-Control"] = "public, max-age=300"
    return response

@app.route("/saude")
def health_check():
    """Diagnóstico público sem expor URLs, credenciais ou dados dos utilizadores."""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "ok"}), 200
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Health check: base de dados indisponível.")
        return jsonify({"status": "degraded", "database": "unavailable", "hint": "Verifica DATABASE_URL e a ligação PostgreSQL no Render."}), 503

@app.route("/robots.txt")
def robots_txt():
    response = make_response("User-agent: *\nAllow: /\nDisallow: /painel\nDisallow: /calculadora\nDisallow: /historico\nDisallow: /stock\nSitemap: " + request.url_root.rstrip("/") + "/sitemap.xml\n", 200)
    response.headers["Content-Type"] = "text/plain; charset=utf-8"
    return response

@app.route("/sitemap.xml")
def sitemap_xml():
    root = request.url_root.rstrip("/")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           f'<url><loc>{root}/</loc></url>'
           f'<url><loc>{root}/registar</loc></url>'
           f'<url><loc>{root}/entrar</loc></url>'
           '</urlset>')
    response = make_response(xml, 200)
    response.headers["Content-Type"] = "application/xml; charset=utf-8"
    return response

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/registar", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or len(name) > 100 or not email or len(email) > 160 or "@" not in email or len(password) < 8 or len(password) > 128:
            flash("Confirma o nome, um email válido e uma palavra-passe entre 8 e 128 caracteres.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("Este email já está registado.", "warning")
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Conta criada. Tens 30 dias de utilização antes do primeiro acerto.", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")

@app.route("/entrar", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Email ou palavra-passe incorretos.", "danger")
    return render_template("auth.html", mode="login")

@app.route("/sair", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))

@app.route("/painel")
@login_required
def dashboard():
    simulations = Simulation.query.filter_by(user_id=current_user.id).order_by(Simulation.created_at.desc()).limit(5).all()
    stock = StockItem.query.filter_by(user_id=current_user.id).all()
    total_stock = sum((item.total_value for item in stock), Decimal("0"))
    total_simulations = Simulation.query.filter_by(user_id=current_user.id).count()
    days_left = max(0, (current_user.trial_end.date() - date.today()).days)
    return render_template("dashboard.html", simulations=simulations, stock=stock,
                           total_stock=total_stock, total_simulations=total_simulations, days_left=days_left)

def parse_money(field, label):
    raw = request.form.get(field, "0").strip().replace(" ", "").replace(",", ".")
    try:
        value = Decimal(raw)
        if not value.is_finite() or value < 0:
            raise InvalidOperation
        return value
    except (InvalidOperation, ValueError):
        raise ValueError(f"Valor inválido em {label}.")

@app.route("/calculadora", methods=["GET", "POST"])
@login_required
def calculator():
    result = None
    if request.method == "POST":
        try:
            product = request.form.get("product", "").strip()[:140]
            quantity = int(request.form.get("quantity", "0"))
            purchase = parse_money("purchase", "preço total de compra")
            freight = parse_money("freight", "frete")
            other = parse_money("other", "outros custos")
            selling = parse_money("selling", "preço de venda unitário")
            if not product or len(product) > 140 or quantity <= 0 or quantity > 10000000 or selling <= 0:
                raise ValueError("Indica o produto, uma quantidade válida e um preço de venda superior a zero.")
            total = purchase + freight + other
            unit = total / Decimal(quantity)
            revenue = selling * quantity
            profit = revenue - total
            margin = (profit / revenue * 100) if revenue else Decimal("0")
            result = {"product": product, "quantity": quantity, "total": total, "unit": unit,
                      "revenue": revenue, "profit": profit, "margin": margin}
            sim = Simulation(user_id=current_user.id, product=product, quantity=quantity,
                purchase_total_kz=purchase, freight_kz=freight, other_costs_kz=other,
                selling_price_unit_kz=selling, total_cost_kz=total, unit_cost_kz=unit,
                revenue_kz=revenue, estimated_profit_kz=profit)
            db.session.add(sim)
            db.session.commit()
        except (ValueError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "danger")
    return render_template("calculator.html", result=result)

@app.route("/historico")
@login_required
def history():
    simulations = Simulation.query.filter_by(user_id=current_user.id).order_by(Simulation.created_at.desc()).all()
    return render_template("history.html", simulations=simulations)

@app.route("/stock", methods=["GET", "POST"])
@login_required
def stock_page():
    if request.method == "POST":
        try:
            product = request.form.get("product", "").strip()[:140]
            quantity = int(request.form.get("quantity", "0"))
            unit_cost = parse_money("unit_cost", "custo unitário")
            if not product or len(product) > 140 or quantity <= 0 or quantity > 10000000 or unit_cost <= 0:
                raise ValueError("Indica o produto, quantidade e custo unitário válidos.")
            db.session.add(StockItem(user_id=current_user.id, product=product, quantity=quantity, unit_cost_kz=unit_cost))
            db.session.commit()
            flash("Produto adicionado ao stock.", "success")
            return redirect(url_for("stock_page"))
        except (ValueError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "danger")
    items = StockItem.query.filter_by(user_id=current_user.id).order_by(StockItem.created_at.desc()).all()
    return render_template("stock.html", items=items)

@app.route("/stock/<int:item_id>/eliminar", methods=["POST"])
@login_required
def delete_stock(item_id):
    item = StockItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    flash("Produto removido do stock.", "success")
    return redirect(url_for("stock_page"))

@app.route("/mapa")
@login_required
def map_page():
    return render_template("map.html")

@app.route("/parceiros")
@login_required
def partners():
    return render_template("partners.html")

@app.route("/pagamentos")
@login_required
def payments():
    return render_template("payments.html", unitel_money_number=UNITEL_MONEY_NUMBER, bai_payment_details=BAI_PAYMENT_DETAILS)

@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404

@app.errorhandler(SQLAlchemyError)
def database_error(error):
    db.session.rollback()
    app.logger.exception("Erro de base de dados ao processar pedido.")
    return render_template("500.html", reference="DATABASE"), 503

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    app.logger.exception("Erro interno não tratado no CotaFácil.")
    return render_template("500.html", reference="APP"), 500

# Não impedir o Gunicorn de abrir a porta se o PostgreSQL estiver temporariamente
# indisponível. A rota /saude mostra o estado real da ligação.
with app.app_context():
    try:
        db.create_all()
        app.logger.info("CotaFácil: tabelas verificadas/criadas. Nota: create_all não substitui migrações de esquema.")
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Não foi possível inicializar as tabelas. Verifica DATABASE_URL e a ligação PostgreSQL.")

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
