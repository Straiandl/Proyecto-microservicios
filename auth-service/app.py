import os
import datetime
import jwt
from flask import Flask, request, jsonify

app = Flask(__name__)
SECRET_KEY = os.getenv("JWT_SECRET", "clave-secreta-proyecto-k8s")

# Usuarios de prueba
USERS = {
    "admin": {"password": "123", "role": "admin"},
    "invitado": {"password": "123", "role": "viewer"}
}

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "auth-service"}), 200

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = data.get("username")
    password = data.get("password")

    user = USERS.get(username)
    if not user or user["password"] != password:
        return jsonify({"error": "Credenciales inválidas"}), 401

    payload = {
        "user": username,
        "role": user["role"],
        "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")
    return jsonify({"token": token, "role": user["role"]}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)