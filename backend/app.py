import os
import sqlite3
import io
import base64
import pyotp
import qrcode
from flask import Flask, request, jsonify, session, send_from_directory
from flask_bcrypt import Bcrypt

app = Flask(__name__)
app.secret_key = "change-this-to-a-random-secret-in-production"

bcrypt = Bcrypt(app)

FRONTEND = os.path.join(os.path.dirname(__file__), "..", "frontend")
DB_FILE = os.path.join(os.path.dirname(__file__), "users.db")


def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT UNIQUE NOT NULL,
                email         TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                totp_secret   TEXT DEFAULT NULL,
                totp_enabled  INTEGER DEFAULT 0
            )
        """)
        db.commit()


@app.route("/")
def index():
    return send_from_directory(FRONTEND, "index.html")


@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory(FRONTEND, filename)


@app.route("/register")
def register_page():
    return send_from_directory(FRONTEND, "register.html")


@app.route("/dashboard")
def dashboard_page():
    if "user_id" not in session:
        return send_from_directory(FRONTEND, "index.html")
    return send_from_directory(FRONTEND, "dashboard.html")


@app.route("/setup-2fa")
def setup_2fa_page():
    return send_from_directory(FRONTEND, "setup_2fa.html")


@app.route("/verify-2fa")
def verify_2fa_page():
    return send_from_directory(FRONTEND, "verify_2fa.html")


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json()
    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({"error": "All fields are required."}), 400
    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters."}), 400
    if "@" not in email:
        return jsonify({"error": "Invalid email address."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    pw_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    try:
        with get_db() as db:
            db.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, pw_hash)
            )
            db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username or email already exists."}), 409

    return jsonify({"message": "Account created! Please log in."}), 201


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

    if not user:
        return jsonify({"error": "Invalid username or password."}), 401

    if not bcrypt.check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid username or password."}), 401

    if user["totp_enabled"]:
        session["pending_2fa"] = user["id"]
        return jsonify({"requires_2fa": True, "redirect": "/verify-2fa"}), 200

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    return jsonify({"message": "Login successful!", "redirect": "/dashboard"}), 200


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"message": "Logged out.", "redirect": "/"}), 200


@app.route("/api/me", methods=["GET"])
def api_me():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in."}), 401

    with get_db() as db:
        user = db.execute(
            "SELECT id, username, email, totp_enabled FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

    if not user:
        return jsonify({"error": "User not found."}), 404

    return jsonify({
        "username": user["username"],
        "email": user["email"],
        "totp_enabled": bool(user["totp_enabled"]),
    }), 200


@app.route("/api/2fa/setup", methods=["GET"])
def api_2fa_setup():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in."}), 401

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()

    secret = pyotp.random_base32()
    uri = pyotp.totp.TOTP(secret).provisioning_uri(
        name=user["username"], issuer_name="SecureLogin"
    )

    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    qr_b64 = base64.b64encode(buf.read()).decode("utf-8")

    with get_db() as db:
        db.execute(
            "UPDATE users SET totp_secret = ? WHERE id = ?",
            (secret, session["user_id"])
        )
        db.commit()

    return jsonify({"qr": f"data:image/png;base64,{qr_b64}", "secret": secret}), 200


@app.route("/api/2fa/confirm", methods=["POST"])
def api_2fa_confirm():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in."}), 401

    token = request.get_json().get("token", "").strip()

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()

    if not user["totp_secret"]:
        return jsonify({"error": "No 2FA secret found. Start setup again."}), 400

    if not pyotp.TOTP(user["totp_secret"]).verify(token):
        return jsonify({"error": "Wrong code. Try again."}), 401

    with get_db() as db:
        db.execute(
            "UPDATE users SET totp_enabled = 1 WHERE id = ?",
            (session["user_id"],)
        )
        db.commit()

    return jsonify({"message": "2FA enabled successfully!"}), 200


@app.route("/api/2fa/verify", methods=["POST"])
def api_2fa_verify():
    if "pending_2fa" not in session:
        return jsonify({"error": "No login in progress."}), 401

    token = request.get_json().get("token", "").strip()

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE id = ?", (session["pending_2fa"],)
        ).fetchone()

    if not user or not user["totp_secret"]:
        return jsonify({"error": "Invalid session."}), 401

    if not pyotp.TOTP(user["totp_secret"]).verify(token):
        return jsonify({"error": "Wrong code. Try again."}), 401

    session.pop("pending_2fa")
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    return jsonify({"message": "Login successful!", "redirect": "/dashboard"}), 200


@app.route("/api/2fa/disable", methods=["POST"])
def api_2fa_disable():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in."}), 401

    with get_db() as db:
        db.execute(
            "UPDATE users SET totp_secret = NULL, totp_enabled = 0 WHERE id = ?",
            (session["user_id"],)
        )
        db.commit()

    return jsonify({"message": "2FA disabled."}), 200


if __name__ == "__main__":
    init_db()
    print("Database ready.")
    print("Running at: http://127.0.0.1:5000")
    app.run(debug=True)
