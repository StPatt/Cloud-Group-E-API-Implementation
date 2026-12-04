-- Demo data, loaded by app.py right after schema.sql when the database is first created.
-- Not for production.
--
-- Demo logins (POST /v1/login/), both with password: demo123
--   jdoe    -> student 1, Jane Doe
--   jsmith  -> student 2, John Smith

INSERT INTO students (id, fname, lname, email, username, password_hash) VALUES
  (1, 'Jane', 'Doe',   'jane.doe@example.com',   'jdoe',
   'scrypt:32768:8:1$aIezuFutVz6zLyk8$1464779aaeefa8a8dcd16f198f2fe47980e93ec4f34fefc9d77d5898ebf8e1558aa961a9bba4d84b78512a172d152ff3a66f160b70fc2409d8b19206b5a6e5fc'),
  (2, 'John', 'Smith', 'john.smith@example.com', 'jsmith',
   'scrypt:32768:8:1$aIezuFutVz6zLyk8$1464779aaeefa8a8dcd16f198f2fe47980e93ec4f34fefc9d77d5898ebf8e1558aa961a9bba4d84b78512a172d152ff3a66f160b70fc2409d8b19206b5a6e5fc');

INSERT INTO scenarios (id, name) VALUES
  (1, 'Declining Quarterly Sales'),
  (2, 'Marketing Budget Overrun');

-- Scenario 1 branches: the first answer decides which question comes next.
INSERT INTO questions (id, scenario_id, text, is_start) VALUES
  (101, 1, 'Your store''s quarterly sales dropped 15%. What do you do first?', 1),
  (102, 1, 'The data shows the drop is in one product line, right after a competitor launched a cheaper alternative. What next?', 0),
  (103, 1, 'The price cut raised sales slightly, but profit margins fell sharply. What now?', 0),
  (104, 1, 'You have a plan to respond. How do you present it to management?', 0),
  (201, 2, 'Halfway through the quarter, your marketing campaign is 20% over budget. What do you do?', 1),
  (202, 2, 'Your manager asks for a revised plan for the rest of the quarter. What do you propose?', 0);

INSERT INTO answers (id, scenario_id, question_id, text, next_question_id, points) VALUES
  (1001, 1, 101, 'Break down the sales data by product line and region', 102, 2),
  (1002, 1, 101, 'Cut prices across the board right away', 103, 0),
  (1011, 1, 102, 'Survey customers to learn why they switched', 104, 2),
  (1012, 1, 102, 'Discontinue the product line immediately', 104, 0),
  (1021, 1, 103, 'Pause and break down the sales data by product line', 102, 1),
  (1022, 1, 103, 'Cut prices further to win back volume', NULL, 0),
  (1031, 1, 104, 'Present the data, the options you considered, and the expected cost and return', NULL, 1),
  (1032, 1, 104, 'Send a short email saying it is handled', NULL, 0),
  (2001, 2, 201, 'Review spending by channel and tell your manager early', 202, 2),
  (2002, 2, 201, 'Keep spending and hope the results justify it', 202, 0),
  (2011, 2, 202, 'Move budget to the channels with the best return and cut the rest', NULL, 2),
  (2012, 2, 202, 'Ask for more budget without changing the plan', NULL, 0);

-- Each insert also opens an attempt (trigger open_first_attempt),
-- so on a fresh database these become attempts 1, 2 and 3, in this order.
INSERT INTO assignments (student_id, scenario_id, start_date, due_date) VALUES
  (1, 1, '2026-12-01T00:00:00Z', '2027-05-31T23:59:59Z'),
  (1, 2, '2026-12-01T00:00:00Z', '2027-05-31T23:59:59Z'),
  (2, 1, '2026-12-01T00:00:00Z', '2027-05-31T23:59:59Z');

-- Jane finished Declining Quarterly Sales with full marks (5 points).
-- Finishing it opens attempt 4 (trigger open_next_attempt).
INSERT INTO responses (attempt_id, scenario_id, question_id, answer_id) VALUES
  (1, 1, 101, 1001),
  (1, 1, 102, 1011),
  (1, 1, 104, 1031);
UPDATE attempts SET started_at = '2026-12-02T15:00:00Z', finished_at = '2026-12-02T15:20:00Z'
WHERE id = 1;

-- Jane is partway through Marketing Budget Overrun. John has not started Declining Quarterly Sales.
INSERT INTO responses (attempt_id, scenario_id, question_id, answer_id) VALUES
  (2, 2, 201, 2001);
