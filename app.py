import os
import re
import csv
import io
import secrets
import logging
import time
from datetime import datetime, timedelta, date
from decimal import Decimal, InvalidOperation

from flask import Flask, abort, send_from_directory, render_template, request, redirect, url_for, flash, make_response, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

import pacotes
from pacotes import PLANOS, TESTE_DIAS, MAX_POR_VERIFICAR, valor

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Estrutura plana: todos os ficheiros ficam na raiz do repositório (sem pastas).
app = Flask(__name__, template_folder=BASE_DIR, static_folder=None)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)  # Render: https correto no sitemap e no robots.txt

@app.route("/static/<path:filename>", endpoint="static")
def static_files(filename):
    # Só o CSS é público; app.py e os restantes ficheiros nunca são servidos.
    if filename != "style.css":
        abort(404)
    return send_from_directory(BASE_DIR, "style.css", max_age=3600)

# Canais de pagamento: o número móvel foi indicado pelo responsável do projeto.
DONO = os.environ.get("DONO_EMAIL", "").strip().lower()
# WhatsApp só com dígitos (wa.me não aceita +, espaços nem traços). Se a variável WHATSAPP não existir, usa o número comercial.
WHATSAPP = re.sub(r"\D", "", os.environ.get("WHATSAPP", "") or "244947463471")
UNITEL_MONEY_NUMBER = os.environ.get("UNITEL_MONEY_NUMBER", "947 463 471")
BAI_PAYMENT_DETAILS = os.environ.get("BAI_PAYMENT_DETAILS", "")

# Em produção, PostgreSQL e uma chave persistente são obrigatórios.
# Localmente, SQLite continua disponível para desenvolvimento.
is_render = bool(os.environ.get("RENDER"))
raw_database_url = (os.environ.get("DATABASE_URL") or os.environ.get("NEON_DATABASE_URL") or "").strip()
if raw_database_url:
    database_url = raw_database_url
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
else:
    database_url = "sqlite:///cotafacil.db"
    if is_render:
        logging.getLogger(__name__).error("DATABASE_URL não configurada: a usar SQLite temporário (os dados perdem-se a cada deploy).")

secret_key = os.environ.get("SECRET_KEY", "").strip()
if not secret_key:
    # Apenas para desenvolvimento local; nunca é usado no Render.
    secret_key = secrets.token_urlsafe(48)

app.config["SECRET_KEY"] = secret_key
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True, "pool_recycle": 280}
if database_url.startswith("postgresql"):
    # sem isto, uma base de dados parada deixa cada pedido pendurado até o Render dar 502
    app.config["SQLALCHEMY_ENGINE_OPTIONS"]["connect_args"] = {"connect_timeout": 8}
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "1" if os.environ.get("RENDER") else "0") == "1"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
app.config["REMEMBER_COOKIE_DURATION"] = timedelta(days=30)
app.config["REMEMBER_COOKIE_HTTPONLY"] = True
app.config["REMEMBER_COOKIE_SAMESITE"] = "Lax"
app.config["REMEMBER_COOKIE_SECURE"] = app.config["SESSION_COOKIE_SECURE"]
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
    plano = db.Column(db.String(20))
    plano_ate = db.Column(db.DateTime)
    @property
    def trial_end(self):
        return self.trial_started_at + timedelta(days=30)

class Pagamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    plano = db.Column(db.String(20), nullable=False)
    meses = db.Column(db.Integer, nullable=False)
    valor = db.Column(db.Integer, nullable=False)
    estado = db.Column(db.String(20), default="pendente", nullable=False)
    criado = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    ref = db.Column(db.String(60))
    prev_plano = db.Column(db.String(20))
    prev_ate = db.Column(db.DateTime)

class Parceiro(db.Model):
    """Tabela pública de resultados dos parceiros comerciais (editada só pelo dono)."""
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    clientes = db.Column(db.Integer, default=0, nullable=False)
    faturacao = db.Column(db.Integer, default=0, nullable=False)  # Kz
    atualizado = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


PROVINCIAS_ANGOLA = [
    "Cabinda", "Zaire", "Uíge", "Bengo", "Luanda", "Icolo e Bengo",
    "Cuanza-Norte", "Malanje", "Lunda-Norte", "Lunda-Sul", "Cuanza-Sul",
    "Benguela", "Huambo", "Bié", "Moxico", "Moxico Leste", "Namibe",
    "Huíla", "Cunene", "Cubango", "Cuando"
]

class DadosProvincia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    provincia = db.Column(db.String(80), unique=True, nullable=False, index=True)
    clientes = db.Column(db.Integer, default=0, nullable=False)
    produtos_vendidos = db.Column(db.Text, default="", nullable=False)
    produtos_em_falta = db.Column(db.Text, default="", nullable=False)
    atualizado = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class CancelamentoProvincia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    provincia = db.Column(db.String(80), nullable=False, index=True)
    cliente = db.Column(db.String(120), nullable=False)
    produto = db.Column(db.String(140), default="", nullable=False)
    motivo = db.Column(db.String(240), default="", nullable=False)
    data = db.Column(db.Date, default=date.today, nullable=False)
    detalhes = db.Column(db.Text, default="", nullable=False)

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
    if current_user.is_authenticated:  # dados da conta não ficam guardados no telemóvel
        response.headers["Cache-Control"] = "private, no-store"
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
    pl = plano_user(current_user) if current_user.is_authenticated else None
    return {"today": date.today(), "pl": pl, "dono": is_dono(), "PLANOS": PLANOS, "valor": valor, "TESTE_DIAS": TESTE_DIAS, "whatsapp": WHATSAPP}

@app.template_filter("kzi")
def kzi(value):
    return f"{int(value):,}".replace(",", " ") + " Kz"

def plano_user(u):
    return pacotes.info(u.plano, u.plano_ate, u.trial_end, datetime.utcnow())

def is_dono():
    return bool(DONO and current_user.is_authenticated and (current_user.email or "").lower() == DONO)

def inicio_mes():
    return datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

def uso_atual(u):
    sims = Simulation.query.filter(Simulation.user_id == u.id, Simulation.created_at >= inicio_mes()).count()
    return {"sim": sims, "stock": StockItem.query.filter_by(user_id=u.id).count()}

def estender(u, k, meses):
    """Dá o pacote k por meses*30 dias a partir do fim atual. Devolve (pacote_antes, validade_antes)."""
    antes = (u.plano, u.plano_ate)
    u.plano = k
    u.plano_ate = pacotes.estender(u.plano_ate or u.trial_end, meses, datetime.utcnow())
    return antes

# Estas páginas nunca tocam na base de dados: o Google e o serviço de "acordar" têm de receber resposta sempre.
RAPIDAS = {"robots_txt", "sitemap_xml", "ping", "favicon", "favicon_ico", "google_site_verification", "health_check", "static"}
_limpeza = [None]
@app.before_request
def limpeza_diaria():
    """Uma vez por dia apaga os dados de contas que nunca pagaram e expiraram há mais de 90 dias."""
    if request.endpoint in RAPIDAS or _limpeza[0] == date.today():
        return
    _limpeza[0] = date.today()
    try:
        agora = datetime.utcnow()
        for u in User.query.all():
            ate = u.plano_ate or u.trial_end
            pags = Pagamento.query.filter_by(user_id=u.id).all()
            pagou = any(p.estado in ("ativo", "verificar") for p in pags)
            if pacotes.deve_apagar(ate, agora, pagou, bool(DONO and (u.email or "").lower() == DONO)):
                for m in (Simulation, StockItem, Pagamento):
                    for x in m.query.filter_by(user_id=u.id).all():
                        db.session.delete(x)
                db.session.delete(u)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Limpeza diária falhou.")

@app.route("/google4a5cd989738543d6.html", methods=["GET"])
def google_site_verification():
    # Token preserved from the user's earlier Mukanda/MacTech Google verification file.
    # Google only accepts it for the Search Console property for which it was issued.
    response = make_response("google-site-verification: google4a5cd989738543d6.html", 200)
    response.headers["Content-Type"] = "text/html; charset=utf-8"
    response.headers["Cache-Control"] = "public, max-age=300"
    return response

@app.route("/ping")
def ping():
    return make_response("ok", 200, {"Content-Type": "text/plain; charset=utf-8"})  # sem base de dados: serve para o serviço de "acordar" (UptimeRobot)

FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#1d1a16"/>'
           '<path d="M14 18h24l14 14-14 14H14z" fill="#ffd84d"/><circle cx="23" cy="32" r="4" fill="#1d1a16"/>'
           '<path d="M33 24l8 8-8 8" fill="none" stroke="#e4572e" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>')
@app.route("/favicon.svg")
def favicon():
    return make_response(FAVICON, 200, {"Content-Type": "image/svg+xml", "Cache-Control": "public, max-age=86400"})

@app.route("/favicon.ico")
def favicon_ico():
    return redirect(url_for("favicon"), code=301)

@app.route("/privacidade")
def privacidade():
    return render_template("legal.html", tipo="privacidade", whatsapp=WHATSAPP)

@app.route("/termos")
def termos():
    return render_template("legal.html", tipo="termos", whatsapp=WHATSAPP)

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
    response = make_response("User-agent: *\nAllow: /\nDisallow: /painel\nDisallow: /calculadora\nDisallow: /historico\nDisallow: /stock\nDisallow: /pagamentos\nDisallow: /dono\nDisallow: /conta\nDisallow: /mapa\nDisallow: /parceiros\nSitemap: " + request.url_root.rstrip("/") + "/sitemap.xml\n", 200)
    response.headers["Content-Type"] = "text/plain; charset=utf-8"
    return response

@app.route("/sitemap.xml")
def sitemap_xml():
    root = request.url_root.rstrip("/")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           f'<url><loc>{root}/</loc></url>'
           f'<url><loc>{root}/planos</loc></url>'
           f'<url><loc>{root}/privacidade</loc></url>'
           f'<url><loc>{root}/termos</loc></url>'
           '</urlset>')
    response = make_response(xml, 200)
    response.headers["Content-Type"] = "application/xml; charset=utf-8"
    return response

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

FALHAS = {}
def bloqueado(ip):
    return len([t for t in FALHAS.get(ip, []) if t > time.time() - 600]) >= 8

def falha(ip):
    agora = time.time()
    FALHAS[ip] = [t for t in FALHAS.get(ip, []) if t > agora - 600] + [agora]
    if len(FALHAS) > 2000:
        for k in [k for k, v in FALHAS.items() if not v or v[-1] < agora - 600]:
            FALHAS.pop(k, None)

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
            user = User(name=name, email=email, password_hash=generate_password_hash(password), plano_ate=datetime.utcnow() + timedelta(days=TESTE_DIAS))
            db.session.add(user)
            db.session.commit()
            login_user(user, remember=True)
            flash(f"Conta criada. Tens {TESTE_DIAS} dias de teste grátis.", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")

@app.route("/entrar", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        ip = (request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0] or "").strip()
        if bloqueado(ip):
            flash("Demasiadas tentativas. Espera 10 minutos.", "danger")
            return render_template("auth.html", mode="login")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user, remember=True)
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("dashboard"))
        falha(ip)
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
    return render_template("dashboard.html", simulations=simulations, stock=stock,
                           total_stock=total_stock, total_simulations=total_simulations, uso=uso_atual(current_user))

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
            motivo = pacotes.motivo_sim(plano_user(current_user), uso_atual(current_user)["sim"])
            if motivo:
                flash(motivo, "warning")
            else:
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
    corte = pacotes.corte_historico(plano_user(current_user), datetime.utcnow())
    if corte:
        simulations = [x for x in simulations if x.created_at >= corte]
    return render_template("history.html", simulations=simulations, hist_meses=plano_user(current_user)["cfg"]["hist"])

@app.route("/historico/<int:sim_id>/eliminar", methods=["POST"])
@login_required
def delete_simulation(sim_id):
    sim = Simulation.query.filter_by(id=sim_id, user_id=current_user.id).first_or_404()
    db.session.delete(sim)
    db.session.commit()
    flash("Simulação removida do histórico.", "success")
    return redirect(url_for("history"))

def csv_resposta(nome, linhas):
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    for l in linhas:
        w.writerow(l)
    r = make_response("\ufeff" + out.getvalue())
    r.headers["Content-Type"] = "text/csv; charset=utf-8"
    r.headers["Content-Disposition"] = f"attachment; filename={nome}"
    return r

def csv_permitido():
    pl = plano_user(current_user)
    if pl["ativo"] and pl["cfg"]["csv"]:
        return True
    flash("Exportar CSV está disponível a partir do pacote Max.", "warning")
    return False

@app.route("/historico.csv")
@login_required
def history_csv():
    if not csv_permitido():
        return redirect(url_for("payments"))
    sims = Simulation.query.filter_by(user_id=current_user.id).order_by(Simulation.created_at.desc()).all()
    corte = pacotes.corte_historico(plano_user(current_user), datetime.utcnow())
    linhas = [["Data", "Produto", "Unidades", "Custo total (Kz)", "Venda total (Kz)", "Lucro estimado (Kz)"]]
    linhas += [[x.created_at.strftime("%d/%m/%Y"), x.product, x.quantity, str(x.total_cost_kz), str(x.revenue_kz), str(x.estimated_profit_kz)]
               for x in sims if not corte or x.created_at >= corte]
    return csv_resposta("cotafacil-historico.csv", linhas)

@app.route("/stock.csv")
@login_required
def stock_csv():
    if not csv_permitido():
        return redirect(url_for("payments"))
    items = StockItem.query.filter_by(user_id=current_user.id).order_by(StockItem.created_at.desc()).all()
    linhas = [["Produto", "Quantidade", "Custo unitário (Kz)", "Valor total (Kz)"]]
    linhas += [[i.product, i.quantity, str(i.unit_cost_kz), str(i.total_value)] for i in items]
    return csv_resposta("cotafacil-stock.csv", linhas)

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
            motivo = pacotes.motivo_stock(plano_user(current_user), StockItem.query.filter_by(user_id=current_user.id).count())
            if motivo:
                raise ValueError(motivo)
            db.session.add(StockItem(user_id=current_user.id, product=product, quantity=quantity, unit_cost_kz=unit_cost))
            db.session.commit()
            flash("Produto adicionado ao stock.", "success")
            return redirect(url_for("stock_page"))
        except (ValueError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "danger")
    items = StockItem.query.filter_by(user_id=current_user.id).order_by(StockItem.created_at.desc()).all()
    return render_template("stock.html", items=items, uso=uso_atual(current_user))

@app.route("/stock/<int:item_id>/quantidade", methods=["POST"])
@login_required
def update_stock(item_id):
    item = StockItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    try:
        qty = int(request.form.get("quantity", "-1"))
        if qty < 0 or qty > 10000000:
            raise ValueError
    except ValueError:
        flash("Indica uma quantidade válida (0 ou mais).", "danger")
        return redirect(url_for("stock_page"))
    item.quantity = qty
    db.session.commit()
    flash("Quantidade atualizada.", "success")
    return redirect(url_for("stock_page"))

@app.route("/stock/<int:item_id>/eliminar", methods=["POST"])
@login_required
def delete_stock(item_id):
    item = StockItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    flash("Produto removido do stock.", "success")
    return redirect(url_for("stock_page"))

@app.route("/mapa")
def map_page():
    return render_template("map.html")

@app.route("/api/mapa-angola")
def mapa_dados_publicos():
    dados = {x.provincia: {"clientes": x.clientes, "produtos_vendidos": x.produtos_vendidos,
             "produtos_em_falta": x.produtos_em_falta, "atualizado": x.atualizado.strftime("%d/%m/%Y")}
             for x in DadosProvincia.query.all()}
    cancelamentos = {}
    for c in CancelamentoProvincia.query.all():
        cancelamentos[c.provincia] = cancelamentos.get(c.provincia, 0) + 1
    return jsonify({"provincias": dados, "cancelamentos": cancelamentos})

@app.route("/parceiros")
def partners():
    # Pública: os parceiros veem os seus resultados sem precisarem de conta.
    lista = Parceiro.query.order_by(Parceiro.clientes.desc(), Parceiro.nome).all()
    quando = max((p.atualizado for p in lista), default=None)
    return render_template("partners.html", parceiros=lista, atualizado=quando)

@app.route("/planos")
def planos():
    return render_template("planos.html")

@app.route("/conta", methods=["GET", "POST"])
@login_required
def conta():
    if request.method == "POST":
        f = request.form
        if not check_password_hash(current_user.password_hash, f.get("atual", "")):
            flash("A palavra-passe atual está incorreta.", "danger")
        elif len(f.get("nova", "")) < 8 or len(f.get("nova", "")) > 128:
            flash("A nova palavra-passe precisa de 8 a 128 caracteres.", "danger")
        elif f.get("nova") != f.get("nova2"):
            flash("As duas palavras-passe novas não são iguais.", "danger")
        else:
            current_user.password_hash = generate_password_hash(f.get("nova"))
            db.session.commit()
            flash("Palavra-passe alterada.", "success")
        return redirect(url_for("conta"))
    return render_template("conta.html")

@app.route("/pagamentos", methods=["GET", "POST"])
@login_required
def payments():
    uid = current_user.id
    if request.method == "POST":
        a, f = request.form.get("acao"), request.form
        pend = [p for p in Pagamento.query.filter_by(user_id=uid).order_by(Pagamento.id.desc()).all() if p.estado == "pendente"]
        if a == "novo" and f.get("plano") in PLANOS and f.get("meses") in ("1", "3"):
            for x in pend:
                db.session.delete(x)
            k, m = f.get("plano"), int(f.get("meses"))
            db.session.add(Pagamento(user_id=uid, plano=k, meses=m, valor=valor(k, m)))
            db.session.commit()
        elif a == "paguei" and pend:
            p, ref = pend[0], f.get("ref", "").strip()[:60]
            if any(x.estado == "recusado" for x in Pagamento.query.filter_by(user_id=uid).all()):
                p.estado, p.ref = "aguarda", ref
                flash("Recebemos o teu aviso. Como houve um pagamento não confirmado antes, o pacote só será ativado depois de verificarmos.", "warning")
            elif Pagamento.query.filter_by(user_id=uid, estado="verificar").count() >= MAX_POR_VERIFICAR:
                p.estado, p.ref = "aguarda", ref
                flash("Recebemos o teu aviso. Ainda estamos a verificar o pagamento anterior; este pacote será ativado assim que o confirmarmos.", "warning")
            else:
                u = db.session.get(User, uid)
                p.prev_plano, p.prev_ate = estender(u, p.plano, p.meses)
                p.estado, p.ref = "verificar", ref
                flash("O pagamento ainda não foi verificado, mas já liberámos o teu pacote. Se não for confirmado, o acesso será bloqueado.", "success")
            db.session.commit()
        elif a == "cancelar":
            for x in pend:
                db.session.delete(x)
            db.session.commit()
        return redirect(url_for("payments"))
    todos = Pagamento.query.filter_by(user_id=uid).order_by(Pagamento.id.desc()).all()
    pend = next((p for p in todos if p.estado == "pendente"), None)
    hist = [p for p in todos if p.estado != "pendente"][:10]
    return render_template("payments.html", pend=pend, hist=hist, whatsapp=WHATSAPP,
                           unitel_money_number=UNITEL_MONEY_NUMBER, bai_payment_details=BAI_PAYMENT_DETAILS)

@app.route("/dono", methods=["GET", "POST"])
@login_required
def dono_painel():
    if not is_dono():
        abort(404)
    if request.method == "POST" and request.form.get("acao") == "guardar_mapa":
        try:
            for nome in PROVINCIAS_ANGOLA:
                clientes_raw = request.form.get("clientes_" + nome, "0").strip()
                clientes = int(clientes_raw or "0")
                if clientes < 0 or clientes > 2000000000:
                    raise ValueError("Número de clientes inválido em " + nome + ".")
                reg = DadosProvincia.query.filter_by(provincia=nome).first()
                if not reg:
                    reg = DadosProvincia(provincia=nome)
                    db.session.add(reg)
                reg.clientes = clientes
                reg.produtos_vendidos = request.form.get("vendidos_" + nome, "").strip()[:5000]
                reg.produtos_em_falta = request.form.get("faltas_" + nome, "").strip()[:5000]
            db.session.commit()
            flash("Dados das 21 províncias guardados. O mapa público foi atualizado.", "success")
        except (ValueError, SQLAlchemyError) as exc:
            db.session.rollback()
            flash(str(exc)[:240] or "Não foi possível guardar os dados do mapa.", "danger")
        return redirect(url_for("dono_painel") + "#gestao-mapa")
    if request.method == "POST" and request.form.get("acao") == "novo_cancelamento":
        try:
            provincia = request.form.get("provincia", "").strip()
            cliente = request.form.get("cliente", "").strip()[:120]
            if provincia not in PROVINCIAS_ANGOLA or not cliente:
                raise ValueError("Seleciona uma província e indica o cliente.")
            raw_data = request.form.get("data", "").strip()
            data_cancel = datetime.strptime(raw_data, "%Y-%m-%d").date() if raw_data else date.today()
            db.session.add(CancelamentoProvincia(provincia=provincia, cliente=cliente,
                produto=request.form.get("produto", "").strip()[:140],
                motivo=request.form.get("motivo", "").strip()[:240], data=data_cancel,
                detalhes=request.form.get("detalhes", "").strip()[:3000]))
            db.session.commit()
            flash("Cancelamento registado.", "success")
        except (ValueError, SQLAlchemyError) as exc:
            db.session.rollback()
            flash(str(exc)[:240] or "Não foi possível registar o cancelamento.", "danger")
        return redirect(url_for("dono_painel") + "#cancelamentos")
    if request.method == "POST" and request.form.get("acao") == "editar_cancelamento":
        cid = request.form.get("id", "")
        reg = db.session.get(CancelamentoProvincia, int(cid)) if cid.isdigit() else None
        if reg:
            provincia = request.form.get("provincia", "").strip()
            cliente = request.form.get("cliente", "").strip()[:120]
            try:
                if provincia not in PROVINCIAS_ANGOLA or not cliente:
                    raise ValueError("Seleciona uma província e indica o cliente.")
                raw_data = request.form.get("data", "").strip()
                reg.provincia, reg.cliente = provincia, cliente
                reg.produto = request.form.get("produto", "").strip()[:140]
                reg.motivo = request.form.get("motivo", "").strip()[:240]
                reg.data = datetime.strptime(raw_data, "%Y-%m-%d").date() if raw_data else date.today()
                reg.detalhes = request.form.get("detalhes", "").strip()[:3000]
                db.session.commit(); flash("Cancelamento atualizado.", "success")
            except (ValueError, SQLAlchemyError) as exc:
                db.session.rollback(); flash(str(exc)[:240] or "Não foi possível atualizar o cancelamento.", "danger")
        return redirect(url_for("dono_painel") + "#cancelamentos")
    if request.method == "POST" and request.form.get("acao") == "eliminar_cancelamento":
        cid = request.form.get("id", "")
        reg = db.session.get(CancelamentoProvincia, int(cid)) if cid.isdigit() else None
        if reg:
            db.session.delete(reg); db.session.commit(); flash("Registo de cancelamento eliminado.", "success")
        return redirect(url_for("dono_painel") + "#cancelamentos")
    if request.method == "POST" and request.form.get("acao") == "repor":
        # o cliente esqueceu a palavra-passe: gera uma temporária para lhe enviares (por WhatsApp, por exemplo)
        email = request.form.get("email", "").strip().lower()
        alvo = User.query.filter_by(email=email).first()
        if alvo:
            tmp = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10))
            alvo.password_hash = generate_password_hash(tmp)
            db.session.commit()
            flash(f"Palavra-passe temporária de {email}: {tmp}  (envia-a ao cliente; ele deve mudá-la em Conta)", "success")
        else:
            flash("Não existe nenhuma conta com esse email.", "warning")
        return redirect(url_for("dono_painel"))
    if request.method == "POST" and request.form.get("acao") == "parceiros":
        # Substitui a tabela inteira pelo que está no formulário (como o botão "Atualizar tabela" do Mukanda).
        nomes = request.form.getlist("nome")
        clientes = request.form.getlist("clientes")
        fats = request.form.getlist("faturacao")
        novas, erro = [], False
        for i, n in enumerate(nomes[:60]):
            n = n.strip()[:100]
            if not n:
                if (clientes[i:i + 1] or [""])[0].strip() or (fats[i:i + 1] or [""])[0].strip():
                    erro = True  # linha com números mas sem nome
                continue
            def inteiro(v):
                try:
                    return max(0, min(int(float((v or "0").strip().replace(" ", "").replace(",", "."))), 2000000000))
                except (ValueError, OverflowError):
                    return 0
            novas.append(Parceiro(nome=n, clientes=inteiro((clientes[i:i + 1] or [""])[0]), faturacao=inteiro((fats[i:i + 1] or [""])[0])))
        if erro:
            flash("Há linhas com números mas sem nome do parceiro. Nada foi guardado.", "danger")
        else:
            Parceiro.query.delete()
            db.session.add_all(novas)
            db.session.commit()
            flash(f"Tabela de parceiros atualizada ({len(novas)} linhas). Já aparece na página pública.", "success")
        return redirect(url_for("dono_painel"))
    if request.method == "POST":
        pid, acao = request.form.get("id", ""), request.form.get("acao")
        p = db.session.get(Pagamento, int(pid)) if pid.isdigit() else None
        if p and p.estado in ("pendente", "aguarda", "verificar"):
            u = db.session.get(User, p.user_id)
            if acao == "confirmar":
                if p.estado != "verificar":
                    estender(u, p.plano, p.meses)
                p.estado = "ativo"
                flash("Pagamento confirmado.", "success")
            elif acao == "recusar":
                if p.estado == "verificar":
                    u.plano, u.plano_ate = p.prev_plano, p.prev_ate
                p.estado = "recusado"
                flash("Marcado como não pago. O acesso foi bloqueado.", "warning")
            db.session.commit()
        return redirect(url_for("dono_painel"))
    users = {u.id: u for u in User.query.all()}
    ordem = {"verificar": 0, "aguarda": 1, "pendente": 2}
    pend = sorted([p for p in Pagamento.query.all() if p.estado in ordem], key=lambda p: (ordem[p.estado], p.id))
    contas = [(u, plano_user(u)) for u in sorted(users.values(), key=lambda u: u.id, reverse=True)[:100]]
    parceiros = Parceiro.query.order_by(Parceiro.clientes.desc(), Parceiro.nome).all()
    mapa = {x.provincia: x for x in DadosProvincia.query.all()}
    cancelamentos = CancelamentoProvincia.query.order_by(CancelamentoProvincia.data.desc(), CancelamentoProvincia.id.desc()).all()
    return render_template("dono.html", pend=pend, users=users, contas=contas, parceiros=parceiros,
                           provincias=PROVINCIAS_ANGOLA, mapa=mapa, cancelamentos=cancelamentos)

@app.errorhandler(CSRFError)
def csrf_error(error):
    return render_template("400.html"), 400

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
        for col in ("plano VARCHAR(20)", "plano_ate TIMESTAMP"):
            try:
                db.session.execute(text('ALTER TABLE "user" ADD COLUMN ' + col))
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
        app.logger.info("CotaFácil: tabelas verificadas/criadas. Nota: create_all não substitui migrações de esquema.")
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Não foi possível inicializar as tabelas. Verifica DATABASE_URL e a ligação PostgreSQL.")

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
