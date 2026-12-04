-- SQLite schema for the API in ClientAPI.md.
-- Every connection must run: PRAGMA foreign_keys = ON;  (SQLite ignores foreign keys otherwise)
-- Dates are ISO-8601 text: 'YYYY-MM-DDTHH:MM:SSZ'.
-- progress and max_grade are derived from attempts, not stored.

CREATE TABLE students (
    id INTEGER PRIMARY KEY,
    fname TEXT NOT NULL,
    lname TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    username TEXT UNIQUE,
    password_hash TEXT, -- werkzeug.security hash
    CHECK (
        (username IS NULL) = (password_hash IS NULL)
    ) -- both set or neither
) STRICT;

CREATE TABLE scenarios (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
) STRICT;

CREATE TABLE questions (
    id INTEGER PRIMARY KEY,
    scenario_id INTEGER NOT NULL REFERENCES scenarios (id),
    text TEXT NOT NULL,
    is_start INTEGER NOT NULL DEFAULT 0 CHECK (is_start IN (0, 1)),
    UNIQUE (scenario_id, id) -- target for "same scenario" foreign keys
) STRICT;

CREATE UNIQUE INDEX one_start_per_scenario ON questions (scenario_id)
WHERE
    is_start = 1;

CREATE TABLE answers (
    id INTEGER PRIMARY KEY,
    scenario_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    next_question_id INTEGER, -- NULL => scenario finished
    points REAL NOT NULL DEFAULT 0,
    UNIQUE (question_id, id),
    FOREIGN KEY (scenario_id, question_id) REFERENCES questions (scenario_id, id),
    FOREIGN KEY (scenario_id, next_question_id) REFERENCES questions (scenario_id, id)
) STRICT;

CREATE TABLE assignments (
    student_id INTEGER NOT NULL REFERENCES students (id),
    scenario_id INTEGER NOT NULL REFERENCES scenarios (id),
    start_date TEXT,
    due_date TEXT,
    PRIMARY KEY (student_id, scenario_id),
    CHECK (due_date >= start_date)
) STRICT;

CREATE TABLE attempts (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL,
    scenario_id INTEGER NOT NULL,
    started_at TEXT NOT NULL DEFAULT (
        strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
    ),
    finished_at TEXT,
    UNIQUE (scenario_id, id),
    FOREIGN KEY (student_id, scenario_id) REFERENCES assignments (student_id, scenario_id)
) STRICT;

CREATE INDEX attempts_by_assignment ON attempts (student_id, scenario_id);

CREATE UNIQUE INDEX one_open_attempt ON attempts (student_id, scenario_id)
WHERE
    finished_at IS NULL;

CREATE TABLE responses (
    attempt_id INTEGER NOT NULL,
    scenario_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    answer_id INTEGER NOT NULL,
    PRIMARY KEY (attempt_id, question_id),
    FOREIGN KEY (scenario_id, attempt_id) REFERENCES attempts (scenario_id, id),
    FOREIGN KEY (scenario_id, question_id) REFERENCES questions (scenario_id, id),
    FOREIGN KEY (question_id, answer_id) REFERENCES answers (question_id, id)
) STRICT;

CREATE TRIGGER open_first_attempt AFTER INSERT ON assignments BEGIN
  INSERT INTO attempts (student_id, scenario_id) VALUES (NEW.student_id, NEW.scenario_id);
END;

CREATE TRIGGER open_next_attempt AFTER UPDATE OF finished_at ON attempts
WHEN OLD.finished_at IS NULL AND NEW.finished_at IS NOT NULL BEGIN
  INSERT INTO attempts (student_id, scenario_id) VALUES (NEW.student_id, NEW.scenario_id);
END;