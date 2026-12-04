# Aral Tayo

A study planner for IT students, built with Python (Flask + SQLite), HTML and CSS. The only JavaScript is `static/timer.js`, which runs the Pomodoro timer.

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 and sign in.

**First account:** `zmacabugao_01@mtc.edu.ph` with password `123456`. Change the password in Settings after your first sign in. More people can make their own account from "Create one" on the sign-in page; each account has its own separate planner.

## Features

- Dashboard: weekly calendar with class schedule, Pomodoro timer (full-screen mode, a sound at 00:00, keeps running when you change pages, and a Pop out button that keeps it in a small window on top of other apps), day streak
- Topics, notes, flashcards in folders per subject, analytics
- Sleep calculator, budget in Philippine pesos with a pie chart, IT learning resources
- Settings: display name, theme, timer lengths, week start day, 12 or 24-hour time, change password, reset study stats

## Files

| File | What it does |
| --- | --- |
| `app.py` | Python: login, accounts, routes, SQLite databases, stats, calendar, analytics, budget, sleep calculator, settings |
| `templates/` | HTML pages (Jinja). `base.html` is the sidebar layout, `login.html` and `register.html` are the sign-in pages |
| `static/style.css` | All styling, light and dark mode |
| `static/timer.js` | The Pomodoro timer: countdown, saved state, sound, and the pop-out window |
| `requirements.txt` | Python packages to install |

Files created when you run it (keep them private, do not share them):

| File | What it holds |
| --- | --- |
| `accounts.db` | Emails and password hashes (passwords are never stored as plain text) |
| `secret.key` | Random key that signs the login cookie |
| `planner.db` | The first account's data |
| `data/user_N.db` | The data of every other account |

To back up your data, copy `planner.db` and the `data` folder.
