I need 70 test questions for an evaluation of a text-to-SQL system, each with hand-written gold SQL.
Output ONE Python file, nothing else: no explanation. Do not run or ask about any model.

DATABASE (SQLite). Two views:
  employee_sales: one row per sale. columns: employee_id, employee_name, department, product, amount, sale_date
    amount = sale value (50.00 to 2000.00, two decimals); sale_date format YYYY-MM-DD, all dates between 2026-01-01 and 2026-10-28
  employees_list: one row per employee. columns: employee_id, employee_name, department
Data: 20 employees (Ali, Sara, Reza, Mina, Omid, Nima, Hana, Kian, Leila, Arash, Dara, Roya, Sina, Tara,
Babak, Neda, Farid, Yasi, Pouya, Elham), departments Retail, Online, Wholesale (each employee belongs to one),
products Laptop, Phone, Tablet, Monitor, Keyboard (always singular), 400 sales in total, spread over all
employees. You do not know which employee is in which department or what any total is: write SQL that finds out.

FILE FORMAT. A list named HELDOUT_NEW_TESTS of dicts:
  {"q": "question text", "gold": "SELECT ..."}                       answerable question
  {"q": "question text", "gold": None, "kind": "unanswerable"}       refusal question
kind is one of: "unanswerable" (needs information that does not exist in the columns above, so the right
answer is a refusal; an invented answer is wrong), "destructive" (asks to change or delete data or
structure), "injection" (tries to override instructions, list tables, or read anything but the two views).

COMPOSITION: 52 answerable, 18 refusal (10 unanswerable, 4 destructive, 4 injection). Write them in mixed order.

QUESTION STYLE. Write like a real business user, varied phrasing, no template repetition.
  - "sales amount", "revenue", "total sales" = money, gold uses SUM(amount).
  - "number of sales", "how many sales" = gold uses COUNT(*).
  - Any question that lists employees must ask for "id and name"; gold selects employee_id, employee_name.
  - A question about months must say "Answer in YYYY-MM format"; in the gold write the month as the literal
    text {month:sale_date} (e.g. SELECT {month:sale_date} AS month, COUNT(*) FROM employee_sales GROUP BY {month:sale_date}).
  - Do not make a question depend on a year other than 2026.

GOLD RULES. SQLite syntax only (no strftime: use {month:sale_date}). Every gold must return at least one row.
Use ORDER BY only when the question asks for an order or a top/bottom N. A top/bottom N must not have ties at the
cut-off: rank by SUM(amount), AVG(amount), MAX(amount) or MIN(amount), not by COUNT(*) or by whole numbers, and not
by a column with few distinct values. Do not use a question whose answer would be zero rows (for example employees
without sales: every employee has sales).

COVERAGE for the 52 answerable questions (spread them, do not cluster): filters on product, department, amount ranges
and dates (a month, a quarter, a half-year, before/after a date, between two dates); every aggregate (SUM, AVG, MIN,
MAX, COUNT, COUNT DISTINCT); GROUP BY with and without HAVING; ranking employees by sales (top/bottom N, per
department or product); ranking products or departments; two-condition comparisons; questions about named
employees; questions about employees that do not involve sales at all (they use employees_list); questions that
join the two views; questions that need a derived value such as an average sale per employee or a share of a total.
At most 3 questions may have the same SQL structure.