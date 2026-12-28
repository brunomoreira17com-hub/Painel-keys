import os
import secrets
import string
from datetime import datetime, timedelta, timezone
from functools import wraps

import psycopg
from psycopg.rows import dict_row
from flask import Flask, jsonify, request, session, redirect, url_for, render_template_string

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
)

DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]

PAGE = r"""
<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel de Keys</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0c0c12;color:#f4f4f7;font:16px Arial,sans-serif}
main{max-width:900px;margin:35px auto;padding:18px}.card{background:#171721;border:1px solid #303044;border-radius:14px;padding:20px;margin:14px 0}
h1{margin:0 0 8px;color:#b7a0ff}input,select,button{width:100%;padding:13px;margin:7px 0;border-radius:8px;border:1px solid #41415a;background:#101019;color:white}
button{background:#7655d9;border:0;font-weight:bold;cursor:pointer}button.danger{background:#9d3548}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.key{font-family:monospace;overflow-wrap:anywhere;color:#c6b7ff}
small,.muted{color:#a7a7b8}.item{border-top:1px solid #343446;padding:12px 0}
@media(max-width:600px){.grid{grid-template-columns:1fr}main{margin:10px auto}}
</style></head><body><main>
<h1>Painel de Keys</h1><p class="muted">Gerenciamento independente de chaves de acesso.</p>
{% if not logged %}
<div class="card"><h2>Entrar</h2><form method="post" action="/login">
<input type="password" name="password" placeholder="Senha administrativa" required>
<button>Entrar</button></form>{{ error }}</div>
{% else %}
<div class="card"><form method="post" action="/create">
<h2>Gerar nova key</h2><label>Validade</label>
<select name="days"><option value="1">1 dia</option><option value="7">7 dias</option><option value="30" selected>30 dias</option><option value="365">1 ano</option><option value="0">Permanente</option></select>
<button>Gerar key</button></form></div>
<div class="card"><h2>Keys cadastradas</h2>
{% for k in keys %}
<div class="item"><div class="key">{{ k["key_value"] }}</div>
<small>Status: {{ "Revogada" if k["revoked"] else ("Expirada" if k["expires_at"] and k["expires_at"] <= now else "Ativa") }}
· Criada: {{ k["created_at"].strftime("%d/%m/%Y %H:%M UTC") }}
{% if k["expires_at"] %}· Vence: {{ k["expires_at"].strftime("%d/%m/%Y %H:%M UTC") }}{% else %}· Sem vencimento{% endif %}</small>
{% if not k["revoked"] %}<form method="post" action="/revoke/{{ k['id'] }}"><button class="danger">Revogar</button></form>{% endif %}
</div>{% else %}<p class="muted">Nenhuma key criada ainda.</p>{% endfor %}
<form method="post" action="/logout"><button> Sair </button></form></div>
{% endif %}
</main></body></html>
"""

def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

def init_db():
    with db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS access_keys (
            id BIGSERIAL PRIMARY KEY,
            key_value TEXT UNIQUE NOT NULL,
            created_at TIMESTAMPTZ NOT NULL,
            expires_at TIMESTAMPTZ,
            revoked BOOLEAN NOT NULL DEFAULT FALSE
        )
        """)

def logged_in():
    return session.get("admin") is True

def make_key():
    alphabet = string.ascii_uppercase + string.digits
    return "-".join("".join(secrets.choice(alphabet) for _ in range(5)) for _ in range(4))

@app.before_request
def setup():
    init_db()

@app.get("/")
def home():
    if not logged_in():
        return render_template_string(PAGE, logged=False, error="")
    with db() as conn:
        keys = conn.execute("SELECT * FROM access_keys ORDER BY created_at DESC").fetchall()
    return render_template_string(PAGE, logged=True, keys=keys, now=datetime.now(timezone.utc))

@app.post("/login")
def login():
    if secrets.compare_digest(request.form.get("password", ""), ADMIN_PASSWORD):
        session.clear()
        session["admin"] = True
        return redirect(url_for("home"))
    return render_template_string(PAGE, logged=False, error="Senha incorreta.")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.post("/create")
def create():
    if not logged_in():
        return redirect(url_for("home"))
    try:
        days = int(request.form.get("days", "30"))
    except ValueError:
        days = 30
    if days not in (0, 1, 7, 30, 365):
        days = 30
    expires = None if days == 0 else datetime.now(timezone.utc) + timedelta(days=days)
    with db() as conn:
        for _ in range(5):
            value = make_key()
            try:
                conn.execute(
                    "INSERT INTO access_keys (key_value, created_at, expires_at) VALUES (%s,%s,%s)",
                    (value, datetime.now(timezone.utc), expires)
                )
                break
            except psycopg.errors.UniqueViolation:
                conn.rollback()
        else:
            return "Não foi possível gerar a key. Tente novamente.", 500
    return redirect(url_for("home"))

@app.post("/revoke/<int:key_id>")
def revoke(key_id):
    if not logged_in():
        return redirect(url_for("home"))
    with db() as conn:
        conn.execute("UPDATE access_keys SET revoked=TRUE WHERE id=%s", (key_id,))
    return redirect(url_for("home"))

@app.post("/api/validate")
def validate_key():
    data = request.get_json(silent=True) or {}
    value = str(data.get("key", "")).strip().upper()
    if not value or len(value) > 100:
        return jsonify(valid=False, reason="invalid")
    with db() as conn:
        row = conn.execute("SELECT revoked, expires_at FROM access_keys WHERE key_value=%s", (value,)).fetchone()
    if not row:
        return jsonify(valid=False, reason="not_found")
    if row["revoked"]:
        return jsonify(valid=False, reason="revoked")
    if row["expires_at"] and row["expires_at"] <= datetime.now(timezone.utc):
        return jsonify(valid=False, reason="expired")
    return jsonify(valid=True)

@app.get("/health")
def health():
    return jsonify(status="ok")
