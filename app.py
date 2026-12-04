import os
import sqlite3

from flask import Flask, g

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


# Basic route
@app.route("/")
def index():
    return "Hello, Flask!"


if __name__ == "__main__":
    app.run(debug=True)
