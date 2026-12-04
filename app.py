"""Aral Tayo: a small Flask app for IT students with an SQLite database.

Run:  python app.py   then open http://127.0.0.1:5000

Python does the real work here: it stores the data, computes the dashboard
stats, the weekly calendar, the analytics, the budget totals and the sleep
calculator. The templates only display what Python hands them.
"""
import re
import secrets
import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path

from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).parent
DATA_DIR = BASE / "data"          # one database file per extra account
ACCOUNTS_DB = BASE / "accounts.db"  # emails and password hashes
FIRST_USER = ("zmacabugao_01@mtc.edu.ph", "123456")  # created on the very first run

app = Flask(__name__)


def load_secret_key():
    """A random key made once and kept in secret.key. It signs the login cookie."""
    key_file = BASE / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text().strip()


app.secret_key = load_secret_key()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=timedelta(days=30))

NAV = [
    ("dashboard", "Dashboard"),
    ("topics", "Topics"),
    ("notes", "Notes"),
    ("review", "Review"),
    ("analytics", "Analytics"),
    ("sleep", "Sleep Calculator"),
    ("budget", "Budget"),
    ("resources", "Resources"),
    ("settings", "Settings"),
]

QUOTES = [
    ("Learning never exhausts the mind.", "Leonardo da Vinci"),
    ("An investment in knowledge pays the best interest.", "Benjamin Franklin"),
    ("The beautiful thing about learning is that no one can take it away from you.", "B.B. King"),
    ("It always seems impossible until it is done.", "Nelson Mandela"),
    ("Education is the passport to the future.", "Malcolm X"),
]

# IT student resources: (category, name, description, url)
RESOURCES = [
    ("Python", "Python Docs", "Official Python documentation and tutorial, including if/else and control flow.", "https://docs.python.org/3/tutorial/"),
    ("Python", "Real Python", "Practical Python tutorials from beginner to advanced.", "https://realpython.com"),
    ("Python", "Python Tutor", "Visualize how your Python code runs, line by line.", "https://pythontutor.com"),
    ("Python", "W3Schools Python", "Short lessons with a try-it-yourself editor.", "https://www.w3schools.com/python/"),
    ("Coding practice", "freeCodeCamp", "Free interactive coding lessons and certifications.", "https://www.freecodecamp.org"),
    ("Coding practice", "HackerRank", "Practice problems in Python, SQL and more.", "https://www.hackerrank.com"),
    ("Coding practice", "LeetCode", "Algorithm and data structure practice for interviews.", "https://leetcode.com"),
    ("Coding practice", "Exercism", "Free coding exercises with mentor feedback.", "https://exercism.org"),
    ("Web development", "MDN Web Docs", "The reference for HTML, CSS and JavaScript.", "https://developer.mozilla.org"),
    ("Web development", "The Odin Project", "Free full-stack web development curriculum.", "https://www.theodinproject.com"),
    ("Web development", "CSS-Tricks", "Articles and guides on CSS and front-end work.", "https://css-tricks.com"),
    ("Networking & Security", "Cisco Networking Academy", "Free networking, cybersecurity and IT essentials courses.", "https://www.netacad.com"),
    ("Networking & Security", "Professor Messer", "Free CompTIA A+, Network+ and Security+ video training.", "https://www.professormesser.com"),
    ("Networking & Security", "TryHackMe", "Hands-on, beginner-friendly cybersecurity labs.", "https://tryhackme.com"),
    ("Databases", "SQLBolt", "Interactive SQL lessons and exercises.", "https://sqlbolt.com"),
    ("Databases", "SQLite Tutorial", "Learn SQLite, the database used in this planner.", "https://www.sqlitetutorial.net"),
    ("Developer tools", "GitHub", "Host code, track changes and collaborate with Git.", "https://github.com"),
    ("Developer tools", "Stack Overflow", "Questions and answers for programming problems.", "https://stackoverflow.com"),
    ("Developer tools", "Visual Studio Code", "Free, popular code editor.", "https://code.visualstudio.com"),
    ("Developer tools", "Git Book", "Free official book on learning Git.", "https://git-scm.com/book"),
    ("Courses", "CS50 (Harvard)", "Free introduction to computer science.", "https://cs50.harvard.edu"),
    ("Courses", "edX", "Free courses in IT and computing from top universities.", "https://www.edx.org"),
    ("Courses", "Coursera", "IT, data and cloud courses, many with financial aid.", "https://www.coursera.org"),
    ("Courses", "Khan Academy Computing", "Free lessons on programming and computer science.", "https://www.khanacademy.org/computing"),
]
CATEGORIES = ["Python", "Coding practice", "Web development", "Networking & Security", "Databases", "Developer tools", "Courses"]
CURRENCY = "₱"
PIE_COLORS = ["#2b2b2b", "#6b5f52", "#8a8a85", "#b8ab9a", "#555552", "#a3a29d", "#8a7a68", "#c9c8c2"]
EXPENSE_CATS = ["Food", "Books", "Transport", "Load & Internet", "Gadgets", "Rent", "Fun", "Other"]
INCOME_CATS = ["Allowance", "Job", "Other"]

# Starter flashcards: (subject, question, answer). Added once per database by init_db().
DECK = [
    ("Networking", "What does LAN stand for?", "Local Area Network: devices connected within a small area such as a room or building."),
    ("Networking", "What does WAN stand for?", "Wide Area Network: connects networks over large distances. The internet is the biggest WAN."),
    ("Networking", "What is an IP address?", "A unique number that identifies a device on a network, for example 192.168.1.10."),
    ("Networking", "What is the difference between IPv4 and IPv6?", "IPv4 uses 32-bit addresses (about 4.3 billion). IPv6 uses 128-bit addresses for far more devices."),
    ("Networking", "What does a router do?", "Forwards data between different networks and chooses the best path for packets."),
    ("Networking", "What does a switch do?", "Connects devices within one LAN and forwards frames using MAC addresses."),
    ("Networking", "What is DNS?", "Domain Name System: translates domain names such as google.com into IP addresses."),
    ("Networking", "What does DHCP do?", "Automatically assigns IP addresses and other settings to devices on a network."),
    ("Networking", "How many layers does the OSI model have?", "Seven: Physical, Data Link, Network, Transport, Session, Presentation, Application."),
    ("Networking", "TCP vs UDP?", "TCP is reliable and connection-oriented. UDP is faster but connectionless and does not guarantee delivery."),
    ("Networking", "What is the default port for HTTP and HTTPS?", "HTTP uses port 80. HTTPS uses port 443."),
    ("Networking", "What is a MAC address?", "A hardware address burned into a network card, written as six pairs of hex digits."),
    ("HTML and CSS", "What does HTML stand for?", "HyperText Markup Language: the structure of a web page."),
    ("HTML and CSS", "What does CSS stand for?", "Cascading Style Sheets: controls the look and layout of a web page."),
    ("HTML and CSS", "Which tag creates a hyperlink?", "The <a> tag with an href attribute, for example <a href=\"page.html\">."),
    ("HTML and CSS", "Which tag shows an image, and which attribute gives alternative text?", "<img src=\"...\" alt=\"...\">. The alt attribute describes the image for screen readers."),
    ("HTML and CSS", "What is the difference between <ul> and <ol>?", "<ul> is an unordered (bulleted) list. <ol> is an ordered (numbered) list."),
    ("HTML and CSS", "What is the CSS box model?", "Every element is a box made of content, padding, border and margin."),
    ("HTML and CSS", "What is the difference between a class and an id selector?", "A class (.name) can be reused on many elements. An id (#name) must be unique on a page."),
    ("HTML and CSS", "How do you make an element a flex container?", "Set display: flex on the parent element."),
    ("HTML and CSS", "What is a semantic HTML element? Give examples.", "A tag that describes its meaning, such as <header>, <nav>, <main>, <article> and <footer>."),
    ("HTML and CSS", "What does the viewport meta tag do?", "Makes the page scale properly on mobile screens: <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">."),
    ("HTML and CSS", "What is a media query?", "A CSS rule such as @media (max-width: 600px) that applies styles only on certain screen sizes."),
    ("HTML and CSS", "Which CSS property changes text color, and which changes background color?", "color for text, background-color for the background."),
    ("Database", "What is a database?", "An organized collection of data that can be stored, searched and updated easily."),
    ("Database", "What does SQL stand for?", "Structured Query Language: used to create, read, update and delete data in relational databases."),
    ("Database", "What is a primary key?", "A column (or columns) that uniquely identifies each row in a table. It cannot be NULL or duplicated."),
    ("Database", "What is a foreign key?", "A column that refers to the primary key of another table, linking the two tables."),
    ("Database", "Which SQL statement reads data from a table?", "SELECT, for example SELECT name FROM students WHERE year = 1;"),
    ("Database", "What are the four CRUD operations and their SQL commands?", "Create (INSERT), Read (SELECT), Update (UPDATE), Delete (DELETE)."),
    ("Database", "What does a JOIN do?", "Combines rows from two or more tables based on a related column."),
    ("Database", "What is normalization?", "Organizing tables to reduce duplicate data and improve consistency."),
    ("Database", "What is the difference between DELETE and DROP?", "DELETE removes rows from a table. DROP removes the whole table (or database)."),
    ("Database", "What does the WHERE clause do?", "Filters rows so only those that meet a condition are returned or changed."),
    ("Database", "What does ORDER BY do?", "Sorts results. ASC is ascending (default) and DESC is descending."),
    ("Database", "Name three aggregate functions in SQL.", "COUNT, SUM, AVG (also MIN and MAX)."),
    ("Python programming", "Which keyword checks a second condition after an if?", "elif."),
    ("Python programming", "What does == do, and how is it different from =?", "== compares two values. = assigns a value to a variable."),
    ("Python programming", "How do you print text in Python?", "print(\"Hello, world!\")"),
    ("Python programming", "How does Python mark a block of code?", "By indentation (usually 4 spaces) after a colon."),
    ("Python programming", "What is the difference between a list and a tuple?", "A list is mutable (can change): [1, 2]. A tuple is immutable: (1, 2)."),
    ("Python programming", "How do you get user input in Python?", "input(\"Prompt: \"). It always returns a string."),
    ("Python programming", "Write a for loop that prints 0 to 4.", "for i in range(5):\n    print(i)"),
    ("Python programming", "What is the difference between a for loop and a while loop?", "for repeats over a sequence or a set number of times. while repeats as long as a condition is True."),
    ("Python programming", "How do you define a function?", "def name(parameters):\n    return value"),
    ("Python programming", "What is a dictionary?", "A collection of key-value pairs: {\"name\": \"Ana\", \"age\": 19}."),
    ("Python programming", "Which logical operators does Python use?", "and, or, not."),
    ("Python programming", "How do you convert the string \"5\" to an integer?", "int(\"5\")."),
    ("Python programming", "What does len() return?", "The number of items in a sequence, or characters in a string."),
    ("Python programming", "What is the output of 7 // 2 and 7 % 2?", "3 and 1. // is floor division and % is the remainder."),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS topics (id INTEGER PRIMARY KEY, title TEXT NOT NULL, subject TEXT, due TEXT, hours REAL, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT);
CREATE TABLE IF NOT EXISTS cards (id INTEGER PRIMARY KEY, question TEXT NOT NULL, answer TEXT NOT NULL, level INTEGER DEFAULT 0, seen TEXT DEFAULT '', folder_id INTEGER);
CREATE TABLE IF NOT EXISTS folders (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS schedule (id INTEGER PRIMARY KEY, day INTEGER NOT NULL, subject TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, room TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY, kind TEXT, category TEXT, description TEXT, amount REAL, day TEXT);
CREATE TABLE IF NOT EXISTS study_log (day TEXT PRIMARY KEY, seconds INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


# ---------------------------------------------------------------- accounts
def accounts_conn():
    conn = sqlite3.connect(ACCOUNTS_DB)
    conn.row_factory = sqlite3.Row
    return conn


def db_path(db_file):
    """The first account keeps the original planner.db; every other account gets data/user_<id>.db."""
    return BASE / db_file if db_file == "planner.db" else DATA_DIR / db_file


def init_accounts():
    DATA_DIR.mkdir(exist_ok=True)
    conn = accounts_conn()
    conn.execute("CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, "
                 "name TEXT NOT NULL, pw_hash TEXT NOT NULL, db_file TEXT NOT NULL)")
    if not conn.execute("SELECT 1 FROM accounts").fetchone():
        email, password = FIRST_USER
        conn.execute("INSERT INTO accounts(email, name, pw_hash, db_file) VALUES(?,?,?,?)",
                     (email, email.split("@")[0], generate_password_hash(password), "planner.db"))
    conn.commit()
    rows = conn.execute("SELECT * FROM accounts").fetchall()
    conn.close()
    for r in rows:
        init_db(db_path(r["db_file"]), sample=(r["db_file"] == "planner.db"))


PUBLIC_PAGES = {"login", "register", "static"}


def record_login_day():
    """Day streak: +1 for each day in a row the user is signed in to Aral Tayo.
    Missing even one whole day breaks it, and the next visit starts a new streak at 1."""
    db = get_db()
    today = today_local()
    row = db.execute("SELECT value FROM settings WHERE key='last_login_day'").fetchone()
    last = row["value"] if row else ""
    if last == today.isoformat():
        return
    streak = int(get_setting("streak", 0)) if last == (today - timedelta(days=1)).isoformat() else 0
    set_setting("streak", streak + 1)
    set_setting("last_login_day", today.isoformat())
    db.commit()


@app.before_request
def require_login():
    g.user = None
    uid = session.get("uid")
    if uid:
        conn = accounts_conn()
        g.user = conn.execute("SELECT * FROM accounts WHERE id=?", (uid,)).fetchone()
        conn.close()
        if g.user is None:
            session.clear()
    if g.user is not None and request.endpoint != "static":
        record_login_day()
    if g.user is None and request.endpoint not in PUBLIC_PAGES:
        target = request.full_path.rstrip("?") if request.method == "GET" else ""
        return redirect(url_for("login", next=target) if target and target != "/" else url_for("login"))


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(db_path(g.user["db_file"]))
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def get_setting(key, default=None):
    row = get_db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    get_db().execute("INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)", (key, str(value)))


# Preferences the Settings page changes (stored per account)
DEFAULT_PREFS = {"theme": "auto", "focus": "25", "short": "5", "long": "15", "week_start": "sun", "time_format": "12"}


def pref(key):
    return get_setting(key, DEFAULT_PREFS[key])


def pref_int(key):
    try:
        return int(pref(key))
    except ValueError:
        return int(DEFAULT_PREFS[key])


def init_db(path, sample=False):
    """Create tables for one account. Example data is added only for the first account, once."""
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    seeded = conn.execute("SELECT value FROM settings WHERE key='seeded'").fetchone()
    if not seeded:
        if sample:
            today = date.today()
            iso = lambda n: (today + timedelta(days=n)).isoformat()
            conn.executemany(
                "INSERT INTO topics(title, subject, due, hours, done) VALUES(?,?,?,?,?)",
                [
                    ("Create Python if else statements", "IPT 102", iso(1), 2, 0),
                    ("Practice Python loops (for and while)", "IPT 102", iso(2), 2, 0),
                    ("Review HTML and CSS basics", "IPT 101", iso(-1), 1.5, 1),
                    ("Prepare slides for networking report", "Networking", iso(4), 2, 0),
                ],
            )
            conn.execute("INSERT INTO notes(title, body) VALUES(?,?)",
                         ("IPT 102: if else syntax",
                          "if condition:\n    do something\nelif other_condition:\n    do something else\nelse:\n    default action\n\nRemember the colon and the indentation."))
            conn.executemany("INSERT INTO budget(kind, category, description, amount, day) VALUES(?,?,?,?,?)", [
                ("in", "Allowance", "Monthly allowance", 5000, iso(0)),
                ("out", "Food", "Canteen meals", 850, iso(0)),
                ("out", "Load & Internet", "Mobile data load", 299, iso(0)),
                ("out", "Transport", "Jeepney fare", 250, iso(0)),
            ])
            minutes = [95, 40, 120, 0, 75, 60]
            for i, m in enumerate(minutes):
                conn.execute("INSERT INTO study_log(day, seconds) VALUES(?,?)", (iso(-(6 - i)), m * 60))
            conn.executemany("INSERT INTO settings(key, value) VALUES(?,?)", [
                ("sessions", "14"), ("seeded", "1"),
            ])
        else:
            conn.execute("INSERT INTO settings(key, value) VALUES('seeded', '1')")
    # Flashcard folders (one per subject). Upgrades databases from earlier versions.
    if "folder_id" not in [r[1] for r in conn.execute("PRAGMA table_info(cards)")]:
        conn.execute("ALTER TABLE cards ADD COLUMN folder_id INTEGER")

    def folder_id(name):
        conn.execute("INSERT OR IGNORE INTO folders(name) VALUES(?)", (name,))
        return conn.execute("SELECT id FROM folders WHERE name=?", (name,)).fetchone()[0]

    if not conn.execute("SELECT 1 FROM settings WHERE key='deck_v3'").fetchone():
        conn.execute("DELETE FROM cards WHERE question IN (?,?,?,?,?,?)",
                     ("What is a MOOC?", "How long is one sleep cycle?", "What does the Pomodoro method use?",
                      "What keyword checks a second condition in Python?", "What does == do in Python?", "What does IP stand for?"))
        if not conn.execute("SELECT 1 FROM settings WHERE key='deck_v2'").fetchone():
            for sub, q, a in DECK:
                conn.execute("INSERT INTO cards(question, answer, folder_id) VALUES(?,?,?)", (q, a, folder_id(sub)))
        # cards from the previous version used a "[Subject] question" prefix: move them into folders
        for cid, q in conn.execute("SELECT id, question FROM cards WHERE folder_id IS NULL").fetchall():
            m = re.match(r"\[([^\]]+)\]\s*(.*)", q, re.S)
            conn.execute("UPDATE cards SET question=?, folder_id=? WHERE id=?",
                         (m.group(2) if m else q, folder_id(m.group(1) if m else "General"), cid))
        for sub in ("Networking", "HTML and CSS", "Database", "Python programming"):
            folder_id(sub)
        conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('deck_v3', '1')")
        conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('deck_v2', '1')")
    if not conn.execute("SELECT 1 FROM settings WHERE key='schedule_v1'").fetchone():
        if sample and not conn.execute("SELECT 1 FROM schedule").fetchone():
            conn.executemany("INSERT INTO schedule(day, subject, start, end, room) VALUES(?,?,?,?,?)", [
                (0, "IPT 102", "09:00", "10:30", ""), (2, "IPT 102", "09:00", "10:30", ""),
                (1, "Networking", "13:00", "14:30", ""), (3, "Database", "10:00", "11:30", ""),
                (4, "HTML and CSS", "14:00", "16:00", ""),
            ])
        conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('schedule_v1', '1')")
    conn.execute("DROP TABLE IF EXISTS blocked")  # the distraction shield was removed
    conn.commit()
    conn.close()


@app.template_filter("money")
def money(value):
    return f"{CURRENCY}{value:,.2f}"


@app.context_processor
def inject_globals():
    user = g.get("user")
    return {"NAV": NAV, "currency": CURRENCY, "user": user, "theme": pref("theme") if user else "auto"}


def today_local():
    """Today's date from this computer's clock (the app runs on your own computer)."""
    return date.today()


def render(page, **ctx):
    return render_template(f"{page}.html", active=page, **ctx)


# ---------------------------------------------------------------- dashboard
def total_seconds():
    return get_db().execute("SELECT COALESCE(SUM(seconds), 0) FROM study_log").fetchone()[0]


DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def fmt_clock(hhmm):
    """'14:30' -> '2:30 PM'"""
    try:
        h, m = (int(x) for x in hhmm.split(":")[:2])
    except ValueError:
        return hhmm
    if pref("time_format") == "24":
        return f"{h:02d}:{m:02d}"
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def seconds_until_midnight():
    now = datetime.now()
    return int((datetime.combine(now.date() + timedelta(days=1), time(0, 0, 3)) - now).total_seconds())


def week_calendar():
    today = today_local()
    back = today.weekday() if pref("week_start") == "mon" else (today.weekday() + 1) % 7
    sunday = today - timedelta(days=back)  # first day shown (Sunday or Monday, see Settings)
    db = get_db()
    days = []
    for i in range(7):
        d = sunday + timedelta(days=i)
        topics = db.execute("SELECT title, done FROM topics WHERE due=?", (d.isoformat(),)).fetchall()
        classes = [{"id": r["id"], "subject": r["subject"], "room": r["room"],
                    "time": f"{fmt_clock(r['start'])} - {fmt_clock(r['end'])}"}
                   for r in db.execute("SELECT * FROM schedule WHERE day=? ORDER BY start, id", (d.weekday(),))]
        days.append({"iso": d.isoformat(), "name": d.strftime("%a"), "num": d.day, "today": d == today,
                     "topics": topics, "classes": classes})
    return days


@app.get("/")
def dashboard():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
    done = db.execute("SELECT COUNT(*) FROM topics WHERE done=1").fetchone()[0]
    return render(
        "dashboard",
        title="Dashboard",
        total=total,
        done=done,
        hours=total_seconds() / 3600,
        rate=round(done / total * 100) if total else 0,
        streak=int(get_setting("streak", 0)),
        quote=QUOTES[today_local().day % len(QUOTES)],
        week=week_calendar(),
        day_names=DAY_NAMES,
        known_subjects=[r[0] for r in db.execute("SELECT DISTINCT subject FROM schedule ORDER BY subject")],
        focus_min=pref_int("focus"), short_min=pref_int("short"), long_min=pref_int("long"),
        refresh_seconds=seconds_until_midnight(),
    )


@app.post("/study/log")
def study_log():
    """The 'Log session' button appears when the focus timer reaches 00:00."""
    today = today_local().isoformat()
    db = get_db()
    db.execute("INSERT INTO study_log(day, seconds) VALUES(?, ?) "
               "ON CONFLICT(day) DO UPDATE SET seconds = seconds + excluded.seconds", (today, pref_int("focus") * 60))
    set_setting("sessions", int(get_setting("sessions", 0)) + 1)
    db.commit()
    flash("Focus session logged")
    return redirect(url_for("dashboard"))


@app.post("/theme")
def theme_toggle():
    """Header button: cycle Auto -> Dark -> Light (saved in this account's settings)."""
    set_setting("theme", {"auto": "dark", "dark": "light", "light": "auto"}.get(pref("theme"), "auto"))
    get_db().commit()
    return redirect(safe_next(request.form.get("next")))


# ---------------------------------------------------------------- login, accounts, settings
def safe_next(target):
    """Only allow redirects to a path on this site."""
    if target and target.startswith("/") and not target.startswith(("//", "/\\")):
        return target
    return url_for("dashboard")


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))
    error, email = "", ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        conn = accounts_conn()
        row = conn.execute("SELECT * FROM accounts WHERE email=?", (email,)).fetchone()
        conn.close()
        if row and check_password_hash(row["pw_hash"], request.form.get("password", "")):
            session.clear()
            session["uid"] = row["id"]
            session.permanent = bool(request.form.get("remember"))
            return redirect(safe_next(request.form.get("next")))
        error = "Wrong email or password."
    return render_template("login.html", title="Sign in", error=error, email=email,
                           next=request.values.get("next", ""))


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("dashboard"))
    error, name, email = "", "", ""
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:40]
        email = request.form.get("email", "").strip().lower()
        password, confirm = request.form.get("password", ""), request.form.get("confirm", "")
        conn = accounts_conn()
        if not EMAIL_RE.match(email):
            error = "Enter a valid email address."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif password != confirm:
            error = "The two passwords do not match."
        elif conn.execute("SELECT 1 FROM accounts WHERE email=?", (email,)).fetchone():
            error = "That email already has an account."
        if not error:
            cur = conn.execute("INSERT INTO accounts(email, name, pw_hash, db_file) VALUES(?,?,?,?)",
                               (email, name or email.split("@")[0], generate_password_hash(password), "pending"))
            uid = cur.lastrowid
            conn.execute("UPDATE accounts SET db_file=? WHERE id=?", (f"user_{uid}.db", uid))
            conn.commit()
            conn.close()
            init_db(db_path(f"user_{uid}.db"), sample=False)
            session.clear()
            session["uid"] = uid
            return redirect(url_for("dashboard"))
        conn.close()
    return render_template("register.html", title="Create account", error=error, name=name, email=email)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


def clamp_minutes(raw, fallback):
    try:
        return min(max(int(raw), 1), 180)
    except (TypeError, ValueError):
        return fallback


@app.get("/settings")
def settings():
    return render("settings", title="Settings", prefs={k: pref(k) for k in DEFAULT_PREFS})


@app.post("/settings/profile")
def settings_profile():
    name = request.form.get("name", "").strip()[:40]
    if name:
        conn = accounts_conn()
        conn.execute("UPDATE accounts SET name=? WHERE id=?", (name, g.user["id"]))
        conn.commit()
        conn.close()
        flash("Name updated")
    return redirect(url_for("settings"))


@app.post("/settings/preferences")
def settings_preferences():
    f = request.form
    if f.get("theme") in ("auto", "light", "dark"):
        set_setting("theme", f["theme"])
    for key in ("focus", "short", "long"):
        set_setting(key, clamp_minutes(f.get(key), int(DEFAULT_PREFS[key])))
    if f.get("week_start") in ("sun", "mon"):
        set_setting("week_start", f["week_start"])
    if f.get("time_format") in ("12", "24"):
        set_setting("time_format", f["time_format"])
    get_db().commit()
    flash("Settings saved")
    return redirect(url_for("settings"))


@app.post("/settings/password")
def settings_password():
    current, new, confirm = (request.form.get(k, "") for k in ("current", "new", "confirm"))
    if not check_password_hash(g.user["pw_hash"], current):
        flash("Current password is wrong")
    elif len(new) < 6:
        flash("New password must be at least 6 characters")
    elif new != confirm:
        flash("The new passwords do not match")
    else:
        conn = accounts_conn()
        conn.execute("UPDATE accounts SET pw_hash=? WHERE id=?", (generate_password_hash(new), g.user["id"]))
        conn.commit()
        conn.close()
        flash("Password changed")
    return redirect(url_for("settings"))


@app.post("/settings/reset-stats")
def settings_reset_stats():
    db = get_db()
    db.execute("DELETE FROM study_log")
    set_setting("sessions", 0)
    db.commit()
    flash("Study hours and sessions were reset")
    return redirect(url_for("settings"))


@app.post("/schedule")
def schedule_add():
    subject = request.form.get("subject", "").strip()
    start, end = request.form.get("start", ""), request.form.get("end", "")
    days = sorted({int(d) for d in request.form.getlist("days") if d.isdigit() and 0 <= int(d) <= 6})
    if not (subject and start and end and days):
        flash("Enter a subject, at least one day, and start and end times")
    elif end <= start:
        flash("End time must be after the start time")
    else:
        for d in days:
            get_db().execute("INSERT INTO schedule(day, subject, start, end, room) VALUES(?,?,?,?,?)",
                             (d, subject, start, end, request.form.get("room", "").strip()))
        get_db().commit()
        flash("Class added")
    return redirect(url_for("dashboard") + "#schedule")


@app.post("/schedule/<int:class_id>/delete")
def schedule_delete(class_id):
    get_db().execute("DELETE FROM schedule WHERE id=?", (class_id,))
    get_db().commit()
    return redirect(url_for("dashboard") + "#schedule")


# ---------------------------------------------------------------- topics
@app.get("/topics")
def topics():
    rows = get_db().execute("SELECT * FROM topics ORDER BY done, due").fetchall()
    return render("topics", title="Topics", topics=rows, today=today_local().isoformat())


@app.post("/topics")
def topics_add():
    title = request.form.get("title", "").strip()
    if title:
        get_db().execute("INSERT INTO topics(title, subject, due) VALUES(?,?,?)",
                         (title, request.form.get("subject", "").strip(),
                          request.form.get("due") or today_local().isoformat()))
        get_db().commit()
        flash("Topic added")
    return redirect(url_for("topics"))


@app.post("/topics/<int:topic_id>/toggle")
def topics_toggle(topic_id):
    get_db().execute("UPDATE topics SET done = 1 - done WHERE id=?", (topic_id,))
    get_db().commit()
    return redirect(request.referrer or url_for("topics"))


@app.post("/topics/<int:topic_id>/delete")
def topics_delete(topic_id):
    get_db().execute("DELETE FROM topics WHERE id=?", (topic_id,))
    get_db().commit()
    return redirect(url_for("topics"))


# ---------------------------------------------------------------- notes
@app.get("/notes")
def notes():
    return render("notes", title="Notes", notes=get_db().execute("SELECT * FROM notes ORDER BY id DESC").fetchall())


@app.post("/notes")
def notes_add():
    title = request.form.get("title", "").strip()
    if title:
        get_db().execute("INSERT INTO notes(title, body) VALUES(?,?)", (title, request.form.get("body", "")))
        get_db().commit()
        flash("Note saved")
    return redirect(url_for("notes"))


@app.post("/notes/<int:note_id>/delete")
def notes_delete(note_id):
    get_db().execute("DELETE FROM notes WHERE id=?", (note_id,))
    get_db().commit()
    return redirect(url_for("notes"))


# ---------------------------------------------------------------- review (flashcards)
def back_url(default):
    """Where to return after a card action: only paths inside /review are accepted."""
    nxt = request.form.get("next", "")
    return nxt if nxt.startswith("/review") else default


@app.get("/review")
def review():
    """Folder view: one folder per subject."""
    rows = get_db().execute(
        "SELECT f.id, f.name, COUNT(c.id) AS total, COALESCE(SUM(c.level >= 1), 0) AS known "
        "FROM folders f LEFT JOIN cards c ON c.folder_id = f.id GROUP BY f.id ORDER BY f.name").fetchall()
    folders = [dict(r, pct=round(r["known"] / r["total"] * 100) if r["total"] else 0) for r in rows]
    return render("review", title="Review", folders=folders, folder=None,
                  all_total=sum(f["total"] for f in folders), all_known=sum(f["known"] for f in folders))


@app.get("/review/folder/<int:folder_id>")
def review_folder(folder_id):
    """Study one folder. folder_id 0 studies every card."""
    db = get_db()
    if folder_id == 0:
        folder, where, args = {"id": 0, "name": "All subjects"}, "", ()
    else:
        row = db.execute("SELECT * FROM folders WHERE id=?", (folder_id,)).fetchone()
        if not row:
            return redirect(url_for("review"))
        folder, where, args = dict(row), "WHERE c.folder_id=?", (folder_id,)
    card = db.execute(
        "SELECT c.*, COALESCE(f.name, 'General') AS subject FROM cards c LEFT JOIN folders f ON f.id=c.folder_id "
        f"{where} ORDER BY c.level, c.seen, c.id LIMIT 1", args).fetchone()
    stats = db.execute(f"SELECT COUNT(*), COALESCE(SUM(level >= 1), 0) FROM cards c {where}", args).fetchone()
    total, known = stats[0], stats[1]
    cards = db.execute(
        "SELECT c.id, c.question, c.level, COALESCE(f.name, 'General') AS subject FROM cards c "
        f"LEFT JOIN folders f ON f.id=c.folder_id {where} ORDER BY c.id", args).fetchall()
    return render("review", title="Review", folder=folder, card=card, show=request.args.get("show") == "1",
                  total=total, known=known, pct=round(known / total * 100) if total else 0, cards=cards,
                  folders=db.execute("SELECT * FROM folders ORDER BY name").fetchall())


@app.post("/review/folders")
def folder_add():
    name = request.form.get("name", "").strip()[:40]
    if name:
        get_db().execute("INSERT OR IGNORE INTO folders(name) VALUES(?)", (name,))
        get_db().commit()
        flash("Folder created")
    return redirect(url_for("review"))


@app.post("/review/folders/<int:folder_id>/delete")
def folder_delete(folder_id):
    get_db().execute("DELETE FROM cards WHERE folder_id=?", (folder_id,))
    get_db().execute("DELETE FROM folders WHERE id=?", (folder_id,))
    get_db().commit()
    flash("Folder deleted")
    return redirect(url_for("review"))


@app.post("/review/add")
def review_add():
    q, a = request.form.get("question", "").strip(), request.form.get("answer", "").strip()
    db = get_db()
    try:
        fid = int(request.form.get("folder_id", ""))
    except ValueError:
        fid = None
    new_folder = request.form.get("new_folder", "").strip()[:40]
    if new_folder:
        db.execute("INSERT OR IGNORE INTO folders(name) VALUES(?)", (new_folder,))
        fid = db.execute("SELECT id FROM folders WHERE name=?", (new_folder,)).fetchone()[0]
    if q and a and fid:
        db.execute("INSERT INTO cards(question, answer, folder_id) VALUES(?,?,?)", (q, a, fid))
        db.commit()
        flash("Card added")
    return redirect(back_url(url_for("review")))


@app.post("/review/<int:card_id>/<action>")
def review_action(card_id, action):
    """'got' raises the card's level, 'again' resets it, so missed cards come back first."""
    db = get_db()
    if action == "got":
        db.execute("UPDATE cards SET level = level + 1, seen=? WHERE id=?", (datetime.now().isoformat(), card_id))
    elif action == "again":
        db.execute("UPDATE cards SET level = 0, seen=? WHERE id=?", (datetime.now().isoformat(), card_id))
    elif action == "delete":
        db.execute("DELETE FROM cards WHERE id=?", (card_id,))
    db.commit()
    return redirect(back_url(url_for("review")))


# ---------------------------------------------------------------- analytics
@app.get("/analytics")
def analytics():
    db = get_db()
    today = today_local()
    logs = {r["day"]: r["seconds"] for r in db.execute("SELECT * FROM study_log")}
    days = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        days.append({"label": d.strftime("%a"), "minutes": round(logs.get(d.isoformat(), 0) / 60), "today": i == 0})
    peak = max([d["minutes"] for d in days] + [1])
    for d in days:
        d["height"] = max(4, round(d["minutes"] / peak * 140))
    week_minutes = sum(d["minutes"] for d in days)
    subjects = db.execute(
        "SELECT COALESCE(NULLIF(subject, ''), 'General') AS subject, COUNT(*) AS total, SUM(done) AS done "
        "FROM topics GROUP BY 1 ORDER BY 1").fetchall()
    return render(
        "analytics",
        title="Analytics",
        days=days,
        week_hours=week_minutes / 60,
        avg_minutes=round(week_minutes / 7),
        sessions=int(get_setting("sessions", 0)),
        streak=int(get_setting("streak", 0)),
        subjects=subjects,
    )


# ---------------------------------------------------------------- sleep calculator
def fmt_time(dt):
    return dt.strftime("%I:%M %p").lstrip("0")


@app.get("/sleep")
def sleep():
    """A sleep cycle is about 90 minutes and most people need ~15 minutes to fall asleep."""
    wake_text = request.args.get("wake", "07:00")
    try:
        hh, mm = (int(x) for x in wake_text.split(":")[:2])
        wake = datetime.combine(today_local(), time(hh, mm))
    except ValueError:
        wake_text, wake = "07:00", datetime.combine(today_local(), time(7, 0))
    bedtimes = [{"cycles": c, "hours": c * 1.5, "time": fmt_time(wake - timedelta(minutes=c * 90 + 15)), "good": c >= 5}
                for c in (6, 5, 4, 3)]
    now = datetime.now()
    wake_ups = [{"cycles": c, "hours": c * 1.5, "time": fmt_time(now + timedelta(minutes=c * 90 + 15)), "good": c >= 5}
                for c in (3, 4, 5, 6)]
    return render("sleep", title="Sleep Calculator", wake=wake_text, bedtimes=bedtimes, wake_ups=wake_ups)


# ---------------------------------------------------------------- budget
@app.get("/budget")
def budget():
    db = get_db()
    rows = db.execute("SELECT * FROM budget ORDER BY id DESC").fetchall()
    income = sum(r["amount"] for r in rows if r["kind"] == "in")
    spent = sum(r["amount"] for r in rows if r["kind"] == "out")
    cats = {}
    for r in rows:
        if r["kind"] == "out":
            cats[r["category"]] = cats.get(r["category"], 0) + r["amount"]
    cat_rows, start = [], 0.0
    for i, (k, v) in enumerate(sorted(cats.items(), key=lambda kv: -kv[1])):
        share = v / spent * 100 if spent else 0
        cat_rows.append({"name": k, "amount": v, "pct": round(share), "color": PIE_COLORS[i % len(PIE_COLORS)],
                         "start": round(start, 2), "end": round(start + share, 2)})
        start += share
    pie = ", ".join(f"{c['color']} {c['start']}% {c['end']}%" for c in cat_rows)
    return render("budget", title="Budget", rows=rows, income=income, spent=spent, balance=income - spent,
                  cats=cat_rows, pie=pie, expense_cats=EXPENSE_CATS, income_cats=INCOME_CATS)


@app.post("/budget")
def budget_add():
    try:
        amount = float(request.form.get("amount", ""))
    except ValueError:
        flash("Enter a valid amount")
        return redirect(url_for("budget"))
    kind = "in" if request.form.get("kind") == "in" else "out"
    get_db().execute("INSERT INTO budget(kind, category, description, amount, day) VALUES(?,?,?,?,?)",
                     (kind, request.form.get("category", "Other"), request.form.get("description", "").strip(),
                      abs(amount), today_local().isoformat()))
    get_db().commit()
    return redirect(url_for("budget"))


@app.post("/budget/<int:entry_id>/delete")
def budget_delete(entry_id):
    get_db().execute("DELETE FROM budget WHERE id=?", (entry_id,))
    get_db().commit()
    return redirect(url_for("budget"))


# ---------------------------------------------------------------- resources
@app.get("/resources")
def resources():
    q = request.args.get("q", "").strip().lower()
    cat = request.args.get("cat", "All")
    found = [r for r in RESOURCES
             if (cat == "All" or r[0] == cat) and (not q or q in (r[1] + " " + r[2]).lower())]
    return render("resources", title="Resources", items=found, q=q, cat=cat, categories=["All"] + CATEGORIES)


init_accounts()

if __name__ == "__main__":
    app.run(debug=True)
