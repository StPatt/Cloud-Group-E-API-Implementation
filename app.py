import base64
import os
import re
import sqlite3
from io import BytesIO

import click
import jwt

from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import datetime, timedelta, timezone
from flask import Flask, g, render_template, request
from PIL import Image, ImageDraw, ImageFont
from werkzeug.security import check_password_hash
from functools import wraps

app = Flask(__name__)
DATABASE = os.path.join(app.instance_path, "app.sqlite")


def init_db():
    """Create the tables and demo data on first run; an existing database is left untouched."""
    os.makedirs(app.instance_path, exist_ok=True)
    db = sqlite3.connect(DATABASE)
    try:
        if db.execute("SELECT 1 FROM sqlite_master").fetchone() is None:
            with (
                app.open_resource("schema.sql", "r") as schema,
                app.open_resource("seed.sql", "r") as seed,
            ):
                # one transaction, so a failing script leaves no half-built database behind
                db.executescript(
                    "BEGIN;\n" + schema.read() + "\n" + seed.read() + "\nCOMMIT;"
                )
                db.executescript("BEGIN;\n" + schema.read() + "\n" + seed.read() + "\nCOMMIT;")

        with app.open_resource("faculty_schema.sql", "r") as faculty_schema:
            db.executescript(faculty_schema.read())
    finally:
        db.close()


def get_db():
    """One connection per request, closed by close_db."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute(
            "PRAGMA foreign_keys = ON"
        )  # SQLite turns this off for every new connection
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
        return {
            "status": 400,
            "error_message": "username and password are required",
            "student_id": None,
        }, 400

    row = (
        get_db()
        .execute(
            "SELECT id, password_hash FROM students WHERE username = ?", (username,)
        )
        .fetchone()
    )
    if row is None or not check_password_hash(row["password_hash"], password):
        return {
            "status": 401,
            "error_message": "invalid username or password",
            "student_id": None,
        }, 401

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
@app.post("/v1/students/")
def create_student():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    fname = body.get("fname")
    lname = body.get("lname")
    email = body.get("email")

    fields = (fname, lname, email)
    if any(not isinstance(value, str) or not value.strip() for value in fields):
        return {
            "status": 400,
            "error_message": "fname, lname, and email are required",
            "student_id": None,
        }, 400
    email = email.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return {
            "status": 400,
            "error_message": "email must be a valid email address",
            "student_id": None,
        }, 400

    with get_db() as db:
        result = db.execute(
            """
            INSERT INTO students (fname, lname, email)
            VALUES (?,?,?)
            ON CONFLICT(email) DO NOTHING
            """,
            (fname.strip(), lname.strip(), email),
        )
    if result.rowcount == 0:
        return {
            "status": 409,
            "error_message": "a student with that email already exist",
            "student_id": None,
        }, 409

    return {
        "status": 201,
        "error_message": "",
        "student_id": result.lastrowid,
    }, 201


@app.get("/v1/students/<int:student_id>/scenarios/")
def list_student_scenarios(student_id):
    db = get_db()
    student = db.execute(
        "SELECT id FROM students WHERE id = ?",
        (student_id,),
    ).fetchone()

    if student is None:
        return {
            "status": 404,
            "error_message": "student not found",
            "array": [],
        }, 404

    assignments = db.execute(
        """
        SELECT scenario_id
        FROM assignments
        WHERE student_id = ?
        ORDER BY scenario_id
        """,
        (student_id,),
    ).fetchall()

    return {
        "status": 200,
        "error_message": "",
        "array": [{"scenario_id": row["scenario_id"]} for row in assignments],
    }, 200


@app.get(
    "/v1/students/<int:student_id>/scenarios/<int:scenario_id>", strict_slashes=False
)
def get_student_scenario(student_id, scenario_id):
    db = get_db()
    assignment = db.execute(
        """
        SELECT scenarios.name, assignments.start_date, assignments.due_date
        FROM assignments
        JOIN scenarios ON scenarios.id= assignments.scenario_id
        WHERE assignments.student_id=? AND assignments.scenario_id=?
        """,
        (student_id, scenario_id),
    ).fetchone()

    if assignment is None:
        return {
            "status": 404,
            "error_message": "scenario assignment not found",
        }, 404

    attempts = db.execute(
        """
        SELECT attempts.id, attempts.finished_at,
            COUNT(responses.answer_id) AS answer_count,
            COALESCE(SUM(answers.points), 0.0) AS grade
        FROM attempts
        LEFT JOIN responses ON responses.attempt_id= attempts.id
        LEFT JOIN answers ON answers.id= responses.answer_id
        WHERE attempts.student_id = ? and attempts.scenario_id = ?
        GROUP BY attempts.id, attempts.finished_at
        ORDER BY attempts.id
        """,
        (student_id, scenario_id),
    ).fetchall()

    finished_grades = [
        float(attempt["grade"])
        for attempt in attempts
        if attempt["finished_at"] is not None
    ]

    if finished_grades:
        progress = "completed"
    elif any(attempt["answer_count"] > 0 for attempt in attempts):
        progress = "in_progress"
    else:
        progress = "not_started"
    return {
        "status": 200,
        "error_message": "",
        "name": assignment["name"],
        "progress": progress,
        "max_grade": max(finished_grades, default=0.0),
        "duedate": assignment["due_date"],
        "startdata": assignment["start_date"],
        "array": [{"attempt_id": attempt["id"]} for attempt in attempts],
    }, 200


@app.get("/v1/scenarios/")
def list_scenarios():
    scenarios = (
        get_db()
        .execute(
            """
        SELECT id AS scenario_id, name AS scenario_name
        FROM scenarios
        ORDER BY id
        """
        )
        .fetchall()
    )

    return {
        "status": 200,
        "error_message": "",
        "array": [dict(scenario) for scenario in scenarios],
    }, 200


@app.post("/v1/questions/next/")
def next_question():
    body = request.get_json(silent=True)
    fields = (
        "scenario_id",
        "current_question_id",
        "answer_id",
        "student_id",
        "attempt_id",
    )
    if not isinstance(body, dict) or any(
        type(body.get(field)) is not int or not 0 <= body[field] <= 2**63 - 1
        for field in fields
    ):
        return {
            "status": 400,
            "error_message": "five nonnegative integer IDs are required",
        }, 400

    scenario_id = body["scenario_id"]
    student_id = body["student_id"]
    attempt_id = body["attempt_id"]
    current_question_id = body["current_question_id"]
    answer_id = body["answer_id"]

    if (current_question_id == 0) != (answer_id == 0):
        return {
            "status": 400,
            "error_message": "use 0 for both question and answer IDs to open an attempt",
        }, 400

    opening = current_question_id == 0
    db = get_db()

    with db:
        db.execute("BEGIN" if opening else "BEGIN IMMEDIATE")
        attempt = db.execute(
            """
            SELECT finished_at FROM attempts
            WHERE id = ? AND student_id = ? AND scenario_id = ?
            """,
            (attempt_id, student_id, scenario_id),
        ).fetchone()
        if attempt is None:
            return {"status": 404, "error_message": "attempt not found"}, 404

        saved_answer = (
            db.execute(
                """
            SELECT responses.answer_id, answers.next_question_id
            FROM responses
            JOIN answers ON answers.id= responses.answer_id
            WHERE responses.attempt_id = ? AND responses.question_id = ?
            """,
                (attempt_id, current_question_id),
            ).fetchone()
            if not opening
            else None
        )

        if saved_answer is not None:
            if saved_answer["answer_id"] != answer_id:
                return {
                    "status": 409,
                    "error_message": "this question already has a saved answer",
                }, 409
            next_id = saved_answer["next_question_id"]
        else:
            if attempt["finished_at"] is not None:
                return {
                    "status": 409,
                    "error_message": "attempt is already finished",
                }, 409
            latest = db.execute(
                """
                SELECT answers.next_question_id
                FROM responses
                JOIN answers ON answers.id= responses.answer_id
                WHERE responses.attempt_id = ?
                ORDER BY responses.rowid DESC
                LIMIT 1
                """,
                (attempt_id,),
            ).fetchone()

            if latest is None:
                start = db.execute(
                    "SELECT id FROM questions WHERE scenario_id = ? AND is_start = 1",
                    (scenario_id,),
                ).fetchone()
                if start is None:
                    return {
                        "status": 404,
                        "error_message": "starting question not found",
                    }, 404
                next_id = start["id"]
            else:
                next_id = latest["next_question_id"]

            if not opening:
                if current_question_id != next_id:
                    return {
                        "status": 409,
                        "error_message": "this is not the current question",
                    }, 409
                answer = db.execute(
                    """
                    SELECT next_question_id FROM answers
                    WHERE id = ? AND question_id = ? AND scenario_id = ?
                    """,
                    (answer_id, current_question_id, scenario_id),
                ).fetchone()
                if answer is None:
                    return {
                        "status": 400,
                        "error_message": "answer does not belong to this question",
                    }, 400

                db.execute(
                    """
                    INSERT INTO responses (attempt_id, scenario_id, question_id, answer_id)
                    VALUES (?,?,?,?)
                    """,
                    (attempt_id, scenario_id, current_question_id, answer_id),
                )
                next_id = answer["next_question_id"]

            if next_id is None:
                db.execute(
                    """
                    UPDATE attempts SET finished_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                    WHERE id = ?
                    """,
                    (attempt_id,),
                )
        if next_id is None:
            return {
                "status": 200,
                "error_message": "",
                "finished": True,
                "question_id": None,
                "question_text": "",
                "array": [],
            }, 200

        question = db.execute(
            "SELECT text FROM questions WHERE scenario_id = ? AND id = ?",
            (scenario_id, next_id),
        ).fetchone()
        answers = db.execute(
            """
            SELECT id AS answer_id, text AS answer_text
            FROM answers
            WHERE scenario_id = ? AND question_id = ?
            ORDER BY id
            """,
            (scenario_id, next_id),
        ).fetchall()

        return {
            "status": 200,
            "error_message": "",
            "finished": False,
            "question_id": next_id,
            "question_text": question["text"],
            "array": [dict(answer) for answer in answers],
        }, 200


@app.post("/v1/results/<int:scenario_id>", strict_slashes=False)
def get_results(scenario_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}

    student_id = body.get("student_id")
    attempt_id = body.get("attempt_id")
    if any(
        type(value) is not int or not 1 <= value <= 2**63 - 1
        for value in (scenario_id, student_id, attempt_id)
    ):
        return {
            "status": 400,
            "error_message": "scenario_id, student_id, and attempt_id must be positive integer IDs",
        }, 400
    result = (
        get_db()
        .execute(
        """
        SELECT attempts.finished_at, COALESCE(SUM(answers.points), 0.0) AS score
        FROM attempts
        LEFT JOIN responses ON responses.attempt_id= attempts.id
        LEFT JOIN answers ON answers.id= responses.answer_id
        WHERE attempts.id = ? AND attempts.student_id = ?
            AND attempts.scenario_id = ?
        GROUP BY attempts.id, attempts.finished_at
        """,
            (attempt_id, student_id, scenario_id),
        )
        .fetchone()
    )

    if result is None:
        return {"status": 404, "error_message": "attempt not found"}, 404
    if result["finished_at"] is None:
        return {"status": 409, "error_message": "attempt is not finished"}, 409

    image = Image.new("RGB", (480, 200), "#f1f5f9")
    draw = ImageDraw.Draw(image)
    draw.text(
        (24, 20),
        "Scenario results",
        fill="#0f172a",
        font=ImageFont.load_default(size=26),
    )
    draw.text(
        (24, 140),
        f"Scenario {scenario_id} | Attempt {attempt_id}",
        fill="#334155",
        font=ImageFont.load_default(size=18),
    )

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    graphic = base64.b64encode(buffer.getvalue()).decode("ascii")

    return {"status": 200, "error_message": "", "graphic": graphic}, 200


#Faculty

@app.cli.command("create-faculty")
@click.argument("email")
def create_faculty(email):
    email= email.strip()
    password= click.prompt("Password", hide_input=True, confirmation_prompt=True)
    if not password.strip():
        raise click.ClickException("Password cannot be blank.")

    with get_db() as db:
        result= db.execute(
            """
            INSERT INTO faculty_accounts (email, password_hash, role)
            VALUES (?, ?, 'instructor')
            ON CONFLICT(email) DO NOTHING
            """,
            (email, generate_password_hash(password)),
        )

    if result.rowcount==0:
        raise click.ClickException("A faculty account with that email already exists.")
    click.echo(f"Instructor account created for {email}.")

@app.post("/api/v1/auth/login")
def faculty_login():
    body= request.get_json(silent=True)
    if not isinstance(body, dict):
        body={}

    email= body.get("email")
    password= body.get("password")
    if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
        return {"error": "Email and password are required."}, 400

    secret= os.environ.get("FACULTY_JWT_SECRET")
    if not secret:
        return {"error": "Faculty sign-in is unavailable."}, 503
    account= get_db().execute(
        "SELECT id, password_hash, role FROM faculty_accounts WHERE email = ?",
        (email.strip(),),
    ).fetchone()

    if account is None or not check_password_hash(account["password_hash"], password):
        return {"error": "Invalid email or password"}, 401
    now= datetime.now(timezone.utc)
    token= jwt.encode(
        {
            "sub": str(account["id"]),
            "role": account["role"],
            "iss": "faculty-cms",
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        secret,
        algorithm="HS256",
    )
    return {"success": True, "accessToken": token}, 200

def faculty_required(view):
    @wraps(view)
    def protected_view(*args, **kwargs):
        scheme, _, token= request.headers.get("Authorization","").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return {"error": "A bearer token is required."}, 401

        secret= os.environ.get("FACULTY_JWT_SECRET")
        if not secret:
            return {"error": "Faculty authentication is unavailable."}, 503
        try:
            claims= jwt.decode(
                token.strip(),
                secret,
                algorithms=["HS256"],
                issuer="faculty-cms",
                options={"require": ["exp", "iss", "sub", "role"]},
            )
        except jwt.InvalidTokenError:
            return {"error": "Invalid or expired token."}, 401

        if claims["role"] not in ("instructor", "admin"):
            return {"error": "Faculty access is required. "}, 403
        return view(*args, **kwargs)
    return protected_view

@app.get("/api/v1/scenarios")
@faculty_required
def list_faculty_scenarios():
    scenarios= get_db().execute(
        """
        SELECT scenarios.id, scenarios.name,
            (
                SELECT MIN(questions.id)
                FROM questions
                WHERE questions.scenario_id= scenarios.id
                    AND questions.is_start=1
            ) AS first_prompt_id
        FROM scenarios
        ORDER BY scenarios.id
        """
    ).fetchall()

    return [dict(scenario) for scenario in scenarios], 200


## .\.venv\Scripts\python.exe -m flask --app app run --port 5001


if __name__ == "__main__":
    app.run(debug=True)
