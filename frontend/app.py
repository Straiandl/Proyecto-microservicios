import os
import socket
import requests
from flask import Flask, request, session, redirect, render_template_string

app = Flask(__name__)
app.secret_key = os.getenv("SESSION_SECRET", "frontend-session-key")

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:5001")
CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:5002")

HTML = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Panel de Microservicios K8s</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 20px; }
    .card { border: 1px solid #ddd; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
    .badge { background: #e8f0fe; color: #1967d2; padding: 4px 8px; border-radius: 4px; font-size: 0.85em; }
    .error { color: #b00020; }
    input, button { padding: 8px; margin: 4px 0; }
  </style>
</head>
<body>
  <h1>Sistema de Microservicios</h1>
  <p>Frontend servido por el pod: <span class="badge">{{ frontend_pod }}</span></p>
  {% if error %}<p class="error"><strong>{{ error }}</strong></p>{% endif %}

  {% if not token %}
  <div class="card">
    <h2>Iniciar sesión</h2>
    <p>Usuarios de prueba: <code>admin / 123</code> (puede agregar) o <code>invitado / 123</code> (solo lectura).</p>
    <form method="post" action="/login">
      <input name="username" placeholder="Usuario" required>
      <input name="password" type="password" placeholder="Contraseña" required>
      <button type="submit">Entrar</button>
    </form>
  </div>
  {% else %}
  <div class="card">
    <p>Sesión activa como <strong>{{ user }}</strong> | <a href="/logout">Cerrar sesión</a></p>
    <p>Catálogo respondido por el pod: <span class="badge">{{ catalog_pod }}</span></p>
    <ul>
      {% for item in items %}
        <li><strong>{{ item.nombre }}</strong> — {{ item.estado }}</li>
      {% endfor %}
    </ul>
  </div>
  <div class="card">
    <h3>Agregar recurso (solo rol admin)</h3>
    <form method="post" action="/add">
      <input name="nombre" placeholder="Nombre del recurso" required>
      <button type="submit">Agregar</button>
    </form>
  </div>
  {% endif %}
</body>
</html>
"""

@app.route("/health", methods=["GET"])
def health():
    return {"status": "ok", "service": "frontend"}, 200

@app.route("/", methods=["GET"])
def index():
    token = session.get("token")
    items, catalog_pod, error = [], "N/A", session.pop("error", None)

    if token:
        try:
            r = requests.get(f"{CATALOG_URL}/items", headers={"Authorization": f"Bearer {token}"}, timeout=3)
            if r.status_code == 200:
                data = r.json()
                items = data.get("items", [])
                catalog_pod = data.get("handled_by_pod", "desconocido")
            else:
                error = r.json().get("error", "Error consultando catálogo")
        except requests.RequestException:
            error = "No se pudo conectar con catalog-service"

    return render_template_string(
        HTML,
        frontend_pod=socket.gethostname(),
        token=token,
        user=session.get("user"),
        items=items,
        catalog_pod=catalog_pod,
        error=error
    )

@app.route("/login", methods=["POST"])
def login():
    try:
        r = requests.post(f"{AUTH_URL}/login", json={
            "username": request.form["username"],
            "password": request.form["password"]
        }, timeout=3)
        if r.status_code == 200:
            session["token"] = r.json()["token"]
            session["user"] = request.form["username"]
        else:
            session["error"] = "Usuario o contraseña incorrectos"
    except requests.RequestException:
        session["error"] = "No se pudo conectar con auth-service"
    return redirect("/")

@app.route("/add", methods=["POST"])
def add():
    token = session.get("token")
    if token:
        try:
            r = requests.post(
                f"{CATALOG_URL}/items",
                json={"nombre": request.form["nombre"]},
                headers={"Authorization": f"Bearer {token}"},
                timeout=3
            )
            if r.status_code != 201:
                session["error"] = r.json().get("error", "No autorizado")
        except requests.RequestException:
            session["error"] = "Error al conectar con catalog-service"
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)