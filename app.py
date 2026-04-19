import os
import secrets
from collections import defaultdict
from datetime import datetime
from functools import wraps
from time import time
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-troca-em-producao')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///aumigo.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

TELEGRAM_BOT    = "https://t.me/AumigosDeLivrosBot"
ADMIN_PASSWORD  = os.environ.get('ADMIN_PASSWORD')
if not ADMIN_PASSWORD:
    raise RuntimeError(
        "Variável de ambiente ADMIN_PASSWORD não definida. "
        "Defina-a antes de iniciar a aplicação. "
        "Exemplo: export ADMIN_PASSWORD='sua-senha-aqui'"
    )

# ── CSRF ──────────────────────────────────────────────────────────────────────

def _get_csrf_token():
    """Cria (na primeira vez) e retorna o token CSRF da sessão."""
    if '_csrf' not in session:
        session['_csrf'] = secrets.token_hex(32)
    return session['_csrf']

def _check_csrf():
    """Aborta com 403 se o token CSRF do form não corresponder à sessão."""
    token     = session.get('_csrf', '')
    submitted = request.form.get('_csrf', '')
    if not token or not secrets.compare_digest(token, submitted):
        abort(403)

# Disponibiliza csrf_token() em todos os templates
app.jinja_env.globals['csrf_token'] = _get_csrf_token


# ── Rate limiting (login) ─────────────────────────────────────────────────────

_failed_logins: dict = defaultdict(list)
_MAX_ATTEMPTS  = 5
_WINDOW_SECS   = 300  # 5 minutos

def _is_rate_limited(ip: str) -> bool:
    now      = time()
    attempts = [t for t in _failed_logins[ip] if now - t < _WINDOW_SECS]
    _failed_logins[ip] = attempts
    return len(attempts) >= _MAX_ATTEMPTS

def _record_failed_login(ip: str) -> None:
    _failed_logins[ip].append(time())


# ── Security headers ──────────────────────────────────────────────────────────

@app.after_request
def _security_headers(response):
    response.headers['X-Frame-Options']        = 'SAMEORIGIN'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection']       = '1; mode=block'
    response.headers['Referrer-Policy']        = 'strict-origin-when-cross-origin'
    response.headers['Permissions-Policy']     = 'geolocation=(), microphone=(), camera=()'
    return response


# ── Model ─────────────────────────────────────────────────────────────────────

class Livro(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    titulo     = db.Column(db.String(200), nullable=False)
    autor      = db.Column(db.String(200), nullable=False)
    preco      = db.Column(db.Float, nullable=False)
    categoria  = db.Column(db.String(100), nullable=False)
    descricao  = db.Column(db.Text, default='')
    disponivel = db.Column(db.Boolean, default=True)
    destaque   = db.Column(db.Boolean, default=False)
    criado_em  = db.Column(db.DateTime, default=datetime.utcnow)


# ── Seed inicial (executa uma vez se o banco estiver vazio) ───────────────────

_SEED = [
    dict(titulo="O Pequeno Príncipe",              autor="Antoine de Saint-Exupéry", preco=25.00, categoria="Clássico",   destaque=True),
    dict(titulo="Memórias Póstumas de Brás Cubas", autor="Machado de Assis",         preco=18.00, categoria="Clássico",   destaque=True),
    dict(titulo="A Vida Porca",                    autor="Roberto Arlt",             preco=22.00, categoria="Literatura", destaque=True),
    dict(titulo="Peça e Será Atendido",            autor="Esther & Jerry Hicks",     preco=20.00, categoria="Autoajuda",  destaque=False),
    dict(titulo="Dom Casmurro",                    autor="Machado de Assis",         preco=17.00, categoria="Clássico",   destaque=False),
    dict(titulo="Grande Sertão: Veredas",          autor="Guimarães Rosa",           preco=30.00, categoria="Literatura", destaque=False),
]


# ── Dados estáticos ───────────────────────────────────────────────────────────

POSTS_BLOG = [
    {
        "id": 1,
        "titulo": "Lili encontrou seu lar para sempre 🐾",
        "data": "10 de abril, 2025",
        "resumo": "Depois de 8 meses sob nossos cuidados, Lili foi adotada pela família Souza em Vitória. Uma história de amor e paciência que aquece o coração.",
        "categoria": "Adoção",
        "emoji": "🏡",
        "cor": "destaque",
    },
    {
        "id": 2,
        "titulo": "Kiara: do abandono à recuperação",
        "data": "02 de abril, 2025",
        "resumo": "Kiara chegou até nós em estado crítico, desnutrida e com ferimentos. Acompanhe sua jornada de recuperação e como os livros doados financiaram seu tratamento.",
        "categoria": "Resgate",
        "emoji": "💛",
        "cor": "amarelo",
    },
    {
        "id": 3,
        "titulo": "Novos pontos de coleta de livros em Vila Velha",
        "data": "25 de março, 2025",
        "resumo": "Expandimos nossa rede de coleta! Agora temos 3 novos pontos em Vila Velha para você deixar seus livros usados e transformar histórias em vidas salvas.",
        "categoria": "Notícia",
        "emoji": "📚",
        "cor": "vinho",
    },
    {
        "id": 4,
        "titulo": "30 animais resgatados em março",
        "data": "18 de março, 2025",
        "resumo": "Com a renda das vendas de livros deste mês, conseguimos resgatar e tratar 30 animais em situação de abandono no Espírito Santo. Obrigado a cada leitor!",
        "categoria": "Relatório",
        "emoji": "🐕",
        "cor": "destaque",
    },
]

STATS = [
    {"numero": "847",    "label": "Animais resgatados", "emoji": "🐾"},
    {"numero": "4.200+", "label": "Livros vendidos",    "emoji": "📚"},
    {"numero": "11.7K",  "label": "Seguidores",         "emoji": "❤️"},
    {"numero": "320",    "label": "Adoções realizadas", "emoji": "🏡"},
]


# ── Decorador de autenticação ─────────────────────────────────────────────────

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated


# ── Rotas públicas ────────────────────────────────────────────────────────────

@app.route("/")
def index():
    livros_destaque = Livro.query.filter_by(destaque=True, disponivel=True).all()
    return render_template("index.html",
                           livros_destaque=livros_destaque,
                           posts=POSTS_BLOG[:3],
                           stats=STATS,
                           telegram_bot=TELEGRAM_BOT)


@app.route("/loja")
def loja():
    categoria = request.args.get("categoria", "Todos")
    cats = (db.session.query(Livro.categoria)
            .filter_by(disponivel=True)
            .distinct()
            .order_by(Livro.categoria)
            .all())
    categorias = ["Todos"] + [c[0] for c in cats]
    if categoria == "Todos":
        livros = (Livro.query
                  .filter_by(disponivel=True)
                  .order_by(Livro.destaque.desc(), Livro.criado_em.desc())
                  .all())
    else:
        livros = (Livro.query
                  .filter_by(disponivel=True, categoria=categoria)
                  .order_by(Livro.criado_em.desc())
                  .all())
    return render_template("loja.html",
                           livros=livros,
                           categorias=categorias,
                           categoria_ativa=categoria,
                           telegram_bot=TELEGRAM_BOT)


@app.route("/blog")
def blog():
    return render_template("blog.html", posts=POSTS_BLOG)


@app.route("/adocao")
def adocao():
    return render_template("adocao.html")


@app.route("/sobre")
def sobre():
    return render_template("sobre.html")


@app.route("/contato", methods=["GET", "POST"])
def contato():
    enviado = False
    if request.method == "POST":
        enviado = True
    return render_template("contato.html", enviado=enviado)


# ── Rotas admin ───────────────────────────────────────────────────────────────

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_livros'))
    erro = None
    if request.method == "POST":
        _check_csrf()
        ip = request.remote_addr
        if _is_rate_limited(ip):
            erro = "Muitas tentativas. Aguarde alguns minutos."
        elif request.form.get('senha') == ADMIN_PASSWORD:
            _failed_logins.pop(ip, None)
            session.clear()                    # previne session fixation
            session['admin_logged_in'] = True
            return redirect(url_for('admin_livros'))
        else:
            _record_failed_login(ip)
            erro = "Senha incorreta."
    return render_template("admin_login.html", erro=erro)


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    _check_csrf()
    session.clear()
    return redirect(url_for('admin_login'))


@app.route("/admin")
@app.route("/admin/livros")
@admin_required
def admin_livros():
    livros = Livro.query.order_by(Livro.disponivel.desc(), Livro.criado_em.desc()).all()
    return render_template("admin_livros.html", livros=livros)


@app.route("/admin/livros/novo", methods=["GET", "POST"])
@admin_required
def admin_novo():
    if request.method == "POST":
        _check_csrf()
        try:
            preco = float(request.form['preco'])
            if preco <= 0:
                raise ValueError
        except (ValueError, KeyError):
            flash('Preço inválido.', 'error')
            return render_template("admin_form.html", livro=None, acao="Cadastrar")
        livro = Livro(
            titulo=request.form['titulo'].strip(),
            autor=request.form['autor'].strip(),
            preco=preco,
            categoria=request.form['categoria'].strip(),
            descricao=request.form.get('descricao', '').strip(),
            destaque='destaque' in request.form,
        )
        db.session.add(livro)
        db.session.commit()
        flash('Livro cadastrado com sucesso!', 'ok')
        return redirect(url_for('admin_livros'))
    return render_template("admin_form.html", livro=None, acao="Cadastrar")


@app.route("/admin/livros/<int:id>/editar", methods=["GET", "POST"])
@admin_required
def admin_editar(id):
    livro = db.get_or_404(Livro, id)
    if request.method == "POST":
        _check_csrf()
        try:
            preco = float(request.form['preco'])
            if preco <= 0:
                raise ValueError
        except (ValueError, KeyError):
            flash('Preço inválido.', 'error')
            return render_template("admin_form.html", livro=livro, acao="Editar")
        livro.titulo    = request.form['titulo'].strip()
        livro.autor     = request.form['autor'].strip()
        livro.preco     = preco
        livro.categoria = request.form['categoria'].strip()
        livro.descricao = request.form.get('descricao', '').strip()
        livro.destaque  = 'destaque' in request.form
        db.session.commit()
        flash('Livro atualizado com sucesso!', 'ok')
        return redirect(url_for('admin_livros'))
    return render_template("admin_form.html", livro=livro, acao="Editar")


@app.route("/admin/livros/<int:id>/vendido", methods=["POST"])
@admin_required
def admin_vendido(id):
    _check_csrf()
    livro = db.get_or_404(Livro, id)
    livro.disponivel = not livro.disponivel
    db.session.commit()
    status = "disponível" if livro.disponivel else "vendido"
    flash(f'"{livro.titulo}" marcado como {status}.', 'ok')
    return redirect(url_for('admin_livros'))


@app.route("/admin/livros/<int:id>/excluir", methods=["POST"])
@admin_required
def admin_excluir(id):
    _check_csrf()
    livro = db.get_or_404(Livro, id)
    titulo = livro.titulo
    db.session.delete(livro)
    db.session.commit()
    flash(f'"{titulo}" excluído com sucesso.', 'ok')
    return redirect(url_for('admin_livros'))


# ── Inicialização do banco ─────────────────────────────────────────────────────

with app.app_context():
    db.create_all()
    if Livro.query.count() == 0:
        for item in _SEED:
            db.session.add(Livro(**item))
        db.session.commit()


if __name__ == "__main__":
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(debug=debug)
