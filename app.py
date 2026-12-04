import os
import sqlite3

from flask import Flask, g, render_template, request
from werkzeug.security import check_password_hash

app = Flask(__name__)
DATABASE = os.path.join(app.instance_path, "app.sqlite")


def init_db():
    """Create the tables and demo data on first run; an existing database is left untouched."""
    os.makedirs(app.instance_path, exist_ok=True)
    db = sqlite3.connect(DATABASE)
    try:
        if db.execute("SELECT 1 FROM sqlite_master").fetchone() is None:
            with app.open_resource("schema.sql", "r") as schema, app.open_resource("seed.sql", "r") as seed:
                # one transaction, so a failing script leaves no half-built database behind
                db.executescript("BEGIN;\n" + schema.read() + "\n" + seed.read() + "\nCOMMIT;")
    finally:
        db.close()


def get_db():
    """One connection per request, closed by close_db."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")  # SQLite turns this off for every new connection
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


init_db()


@app.route("/")
def index():
    """Bare-bones page for sending requests to the API by hand."""
    return render_template("index.html")


@app.post("/v1/login/")
def login():
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    username, password = body.get("username"), body.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return {"status": 400, "error_message": "username and password are required", "student_id": None}, 400

    row = get_db().execute(
        "SELECT id, password_hash FROM students WHERE username = ?", (username,)
    ).fetchone()
    if row is None or not check_password_hash(row["password_hash"], password):
        return {"status": 401, "error_message": "invalid username or password", "student_id": None}, 401

    return {"status": 200, "error_message": "", "student_id": row["id"]}


if __name__ == "__main__":
    app.run(debug=True)
