from flask import Flask, request, jsonify, render_template_string, redirect, url_for, session
from markupsafe import escape
import sqlite3
import subprocess
import os
import re

app = Flask(__name__)

# ✅ CORRECTION #1 : Utilisation des variables d'environnement
app.secret_key    = os.environ.get('SECRET_KEY', 'default_fallback_key')
SECRET_JWT        = os.environ.get('SECRET_JWT')
AWS_ACCESS_KEY    = os.environ.get('AWS_ACCESS_KEY')
AWS_SECRET        = os.environ.get('AWS_SECRET')
DB_PASSWORD       = os.environ.get('DB_PASSWORD')
SMTP_PASSWORD     = os.environ.get('SMTP_PASSWORD')
STRIPE_API_KEY    = os.environ.get('STRIPE_API_KEY')

def init_db():
    conn = sqlite3.connect('bank.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE, password TEXT NOT NULL, role TEXT DEFAULT 'user', balance REAL DEFAULT 0.0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS comments (id INTEGER PRIMARY KEY AUTOINCREMENT, author TEXT NOT NULL, content TEXT NOT NULL, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    c.execute("INSERT OR IGNORE INTO users (username, password, role, balance) VALUES (?, ?, ?, ?)", ("alice", "password123", "user", 5000.00))
    c.execute("INSERT OR IGNORE INTO users (username, password, role, balance) VALUES (?, ?, ?, ?)", ("admin", "Admin@2026!", "admin", 99999.00))
    c.execute("INSERT OR IGNORE INTO users (username, password, role, balance) VALUES (?, ?, ?, ?)", ("bob", "bob123", "user", 1500.00))
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect('bank.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    user = session.get('user', None)
    html = '''
    <!DOCTYPE html>
    <html>
    <head><title>YnovBank - Accueil</title><style>body { font-family: Arial, sans-serif; background: #0f1117; color: #e8e8f0; margin: 0; padding: 20px; } .header { background: linear-gradient(135deg, #1a0533, #0d1b2a); padding: 20px; border-radius: 8px; margin-bottom: 20px; } .header h1 { color: #4ade80; margin: 0; } .card { background: #1e1e2e; border: 1px solid #2d2d44; border-radius: 8px; padding: 20px; margin: 10px 0; } .nav { background: #1e1e2e; padding: 10px 20px; border-radius: 8px; margin-bottom: 20px; } .nav a { color: #a78bfa; text-decoration: none; margin-right: 20px; }</style></head>
    <body>
        <div class="header"><h1>🛡️ YnovBank - Version Sécurisée</h1></div>
        <div class="nav">
            <a href="/">🏠 Accueil</a>
            <a href="/login">🔐 Connexion</a>
            <a href="/search">🔍 Recherche</a>
            <a href="/comments">💬 Commentaires</a>
            <a href="/ping">📡 Ping</a>
            {% if user %}<a href="/profile">👤 Profil ({{ user }})</a> <a href="/logout">🚪 Déconnexion</a>{% endif %}
        </div>
        <div class="card"><p>✅ FÉLICITATIONS ! L'application est maintenant sécurisée.</p></div>
    </body>
    </html>
    '''
    return render_template_string(html, user=user)

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        email    = request.form.get('email', '')
        password = request.form.get('password', '')
        conn = get_db()
        c    = conn.cursor()
        
        # ✅ CORRECTION #2 : Requête paramétrée (Protection SQLi)
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (email, password))
        user = c.fetchone()
        conn.close()

        if user:
            session['user']    = user['username']
            session['role']    = user['role']
            session['balance'] = user['balance']
            return redirect(url_for('profile'))
        else:
            error = "Identifiants incorrects."

    html = '''
    <!DOCTYPE html><html><head><title>Connexion</title><style>body { font-family: Arial, sans-serif; background: #0f1117; color: #e8e8f0; display: flex; justify-content: center; align-items: center; min-height: 100vh; margin:0; } .login-box { background: #1e1e2e; padding: 40px; width: 400px; border-radius: 12px; } input { width: 100%; padding: 10px; margin-bottom: 15px; } button { width: 100%; padding: 12px; background: #6c3fc5; color: white; border: none; } .error { color: #ef4444; margin-bottom: 15px; }</style></head><body>
    <div class="login-box"><h2>Connexion</h2>
    {% if error %}<div class="error">{{ error }}</div>{% endif %}
    <form method="POST"><input type="text" name="email" placeholder="Nom d'utilisateur"><input type="password" name="password" placeholder="Mot de passe"><button type="submit">Se connecter</button></form>
    <p style="text-align:center; margin-top:15px;"><a href="/" style="color:#a78bfa;">← Retour</a></p>
    </div></body></html>
    '''
    return render_template_string(html, error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/profile')
def profile():
    user = session.get('user')
    if not user: return redirect(url_for('login'))
    html = '<!DOCTYPE html><html><head><title>Profil</title><style>body { background:#0f1117; color:#e8e8f0; font-family:Arial; padding:20px; } .card { background:#1e1e2e; padding:20px; border-radius:8px; }</style></head><body><a href="/" style="color:#a78bfa;">← Retour</a><div class="card"><h2>Profil de {{ user }}</h2><p>Solde: {{ "%.2f"|format(balance) }} €</p></div></body></html>'
    return render_template_string(html, user=session.get('user'), balance=session.get('balance', 0))

@app.route('/search')
def search():
    name    = request.args.get('name', '')
    results = []
    error   = None
    if name:
        conn = get_db()
        c    = conn.cursor()
        try:
            # ✅ CORRECTION #3 : Requête paramétrée (Protection SQLi)
            c.execute("SELECT username, role, balance FROM users WHERE username=?", (name,))
            results = c.fetchall()
        except Exception:
            # ✅ CORRECTION BONUS : Message d'erreur générique (Protection Info Disclosure)
            error = "Une erreur est survenue lors de la recherche."
        conn.close()

    html = '''
    <!DOCTYPE html><html><head><title>Recherche</title><style>body { background:#0f1117; color:#e8e8f0; font-family:Arial; padding:20px; } .card { background:#1e1e2e; padding:20px; border-radius:8px; } input, button { padding:10px; } td, th { padding:8px; text-align:left; }</style></head><body>
    <a href="/" style="color:#a78bfa;">← Retour</a><div class="card"><h2>Recherche</h2><form><input type="text" name="name" value="{{ name }}"><button type="submit">Chercher</button></form>
    {% if error %}<p style="color:red;">{{ error }}</p>{% endif %}
    {% if results %}<table><tr><th>Utilisateur</th><th>Solde</th></tr>{% for r in results %}<tr><td>{{ r[0] }}</td><td>{{ r[2] }} €</td></tr>{% endfor %}</table>{% endif %}
    </div></body></html>
    '''
    return render_template_string(html, name=escape(name), results=results, error=error)

@app.route('/comment', methods=['POST'])
def add_comment():
    data    = request.get_json() or {}
    author  = data.get('author', 'Anonyme')
    content = data.get('content', '')
    if not content: return jsonify({"status": "error"}), 400
    conn = get_db()
    c    = conn.cursor()
    # ✅ CORRECTION #4a : Requête paramétrée pour l'insertion
    c.execute("INSERT INTO comments (author, content) VALUES (?, ?)", (author, content))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route('/comments')
def get_comments():
    conn = get_db()
    c    = conn.cursor()
    c.execute("SELECT author, content, timestamp FROM comments ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    comments_html = ""
    for row in rows:
        # ✅ CORRECTION #4b : Échappement HTML explicite (Protection XSS)
        safe_author  = escape(row[0])
        safe_content = escape(row[1])
        safe_time    = escape(row[2])
        comments_html += f'<div style="background:#1e1e2e; padding:15px; margin:10px 0;"><strong>👤 {safe_author}</strong> <span style="font-size:12px;">{safe_time}</span><p>{safe_content}</p></div>'

    html = f'<!DOCTYPE html><html><head><title>Commentaires</title><style>body {{ background:#0f1117; color:#e8e8f0; font-family:Arial; padding:20px; }} .card {{ background:#1e1e2e; padding:20px; border-radius:8px; }} input, textarea, button {{ width:100%; padding:10px; margin-bottom:10px; }}</style></head><body><a href="/" style="color:#a78bfa;">← Retour</a><div class="card"><h2>Commentaires</h2><form onsubmit="postComment(event)"><input type="text" id="author" placeholder="Nom"><textarea id="content" placeholder="Message"></textarea><button type="submit">Publier</button></form><hr>{comments_html}</div><script>async function postComment(e) {{ e.preventDefault(); const author = document.getElementById("author").value || "Anonyme"; const content = document.getElementById("content").value; if (!content) return; await fetch("/comment", {{ method: "POST", headers: {{"Content-Type": "application/json"}}, body: JSON.stringify({{ author, content }}) }}); window.location.reload(); }}</script></body></html>'
    return html

@app.route('/ping')
def ping():
    host   = request.args.get('host', '')
    output = None
    if host:
        # ✅ CORRECTION #5 : Validation de l'entrée (Regex) et shell=False
        if re.match(r"^[a-zA-Z0-9.\-]+$", host):
            try:
                result = subprocess.run(["ping", "-c", "2", host], capture_output=True, text=True, timeout=10)
                output = result.stdout + result.stderr
            except Exception as e:
                output = "Erreur d'exécution du ping."
        else:
            output = "Format d'hôte invalide. Caractères autorisés : a-z, A-Z, 0-9, ., -"

    html = '''
    <!DOCTYPE html><html><head><title>Ping</title><style>body { background:#0f1117; color:#e8e8f0; font-family:Arial; padding:20px; } .card { background:#1e1e2e; padding:20px; border-radius:8px; } input, button { padding:10px; } pre { background:#000; padding:15px; color:#4ade80; }</style></head><body>
    <a href="/" style="color:#a78bfa;">← Retour</a><div class="card"><h2>Ping</h2><form><input type="text" name="host" value="{{ host }}"><button type="submit">Ping</button></form>
    {% if output %}<pre>{{ output }}</pre>{% endif %}
    </div></body></html>
    '''
    return render_template_string(html, host=escape(host), output=output)

if __name__ == '__main__':
    init_db()
    # ✅ CORRECTION #6 : Désactivation du mode Debug en production
    app.run(debug=False, host='0.0.0.0', port=5000)
