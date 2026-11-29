import os
import socket
import jwt
from flask import Flask, request, jsonify

app = Flask(__name__)
SECRET_KEY = os.getenv("JWT_SECRET", "clave-secreta-proyecto-k8s")

ITEMS = [
    {"id": 1, "nombre": "Firewall Perimetral", "estado": "Activo"},
    {"id": 2, "nombre": "Sensor IDS/IPS", "estado": "Activo"},
    {"id": 3, "nombre": "Gateway API", "estado": "Monitoreando"}
]

REQUEST_COUNT = 0
AUTH_ERRORS = 0

def verify_token():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.split(" ")[1]
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "catalog-service"}), 200

@app.route("/metrics", methods=["GET"])
def metrics():
    body = (
        "# HELP catalog_requests_total Total de peticiones recibidas en catalog-service\n"
        "# TYPE catalog_requests_total counter\n"
        f"catalog_requests_total {REQUEST_COUNT}\n"
        "# HELP catalog_auth_errors_total Intentos rechazados por JWT invalido o falta de permisos\n"
        "# TYPE catalog_auth_errors_total counter\n"
        f"catalog_auth_errors_total {AUTH_ERRORS}\n"
    )
    return body, 200, {"Content-Type": "text/plain; version=0.0.4; charset=utf-8"}

@app.route("/items", methods=["GET"])
def get_items():
    global REQUEST_COUNT, AUTH_ERRORS
    REQUEST_COUNT += 1
    user_data = verify_token()
    if not user_data:
        AUTH_ERRORS += 1
        return jsonify({"error": "Token inválido o faltante"}), 401

    return jsonify({
        "handled_by_pod": socket.gethostname(),
        "user": user_data["user"],
        "items": ITEMS
    }), 200

@app.route("/items", methods=["POST"])
def add_item():
    global REQUEST_COUNT, AUTH_ERRORS
    REQUEST_COUNT += 1
    user_data = verify_token()
    if not user_data or user_data.get("role") != "admin":
        AUTH_ERRORS += 1
        return jsonify({"error": "Acceso denegado: se requiere rol admin"}), 403

    data = request.get_json() or {}
    nuevo = {
        "id": len(ITEMS) + 1,
        "nombre": data.get("nombre", "Recurso sin nombre"),
        "estado": data.get("estado", "Activo")
    }
    ITEMS.append(nuevo)
    return jsonify({"mensaje": "Elemento agregado", "item": nuevo}), 201

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)