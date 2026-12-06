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


@app.get("/v1/students/<int:student_id>")
def get_student(student_id):
    db = get_db()

    row = db.execute(
        "SELECT fname, lname, email FROM students WHERE id = ?",
        (student_id,)
    ).fetchone()

    if row is None:
        return {
            "status": 404,
            "error_message": "Student not found",
            "fname": None,
            "lname": None,
            "email": None
        }, 404

    return {
        "status": 200,
        "error_message": "",
        "fname": row["fname"],
        "lname": row["lname"],
        "email": row["email"]
    }, 200


@app.patch("/v1/students/<int:student_id>")
def update_student(student_id):
    body = request.get_json(silent=True)

    if not isinstance(body, dict) or not body:
        return {
            "status": 400,
            "error_message": "Invalid or empty JSON request"
        }, 400

    allowed_fields = ("fname", "lname", "email")

    for field, value in body.items():
        if field not in allowed_fields:
            return {
                "status": 400,
                "error_message": f"Invalid field: {field}"
            }, 400

        if not isinstance(value, str) or not value.strip():
            return {
                "status": 400,
                "error_message": f"Invalid value for {field}"
            }, 400

    db = get_db()

    # Build the update using only the supplied fields
    updates = ", ".join(f"{field} = ?" for field in body)
    values = [value.strip() for value in body.values()]
    values.append(student_id)

    try:
        cursor = db.execute(
            f"UPDATE students SET {updates} WHERE id = ?",
            values
        )

        if cursor.rowcount == 0:
            db.rollback()

            return {
                "status": 404,
                "error_message": "Student not found"
            }, 404

        db.commit()

        return {
            "status": 200,
            "error_message": ""
        }, 200

    except sqlite3.IntegrityError:
        db.rollback()

        return {
            "status": 409,
            "error_message": "A student with this email already exists"
        }, 409


if __name__ == "__main__":
    app.run(debug=True)
