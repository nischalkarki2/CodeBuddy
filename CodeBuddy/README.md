# CodeBuddy 2.0

A beginner coding-learning website for children. Purple gaming theme, eight levels, quiz, robot game,
Code Lab, XP, badges, student accounts and a printable Coding Champion certificate.

Built with **Flask + Jinja2 + SQLite**, plus plain HTML, CSS and JavaScript.

## Run it (VS Code or any terminal)

1. Install Python 3.9 or newer from https://www.python.org
2. Open the `CodeBuddy` folder in VS Code (File > Open Folder) and open the terminal (Terminal > New Terminal).
3. Create a virtual environment and install Flask:

   Windows (PowerShell)
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
   macOS / Linux
   ```
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
   (If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process Bypass` first.)
4. Start the website:
   ```
   python app.py
   ```
5. Open http://127.0.0.1:5000 in your browser, sign up and start the adventure.

The SQLite database (`instance/codebuddy.db`) and a session key (`instance/secret.key`) are created
automatically the first time you run the app. Delete `instance/codebuddy.db` to start from scratch.

## Run the tests

```
python test_codebuddy.py
```
The tests use a temporary database, so they never touch your real data.

## Folder structure

```
CodeBuddy/
├── app.py               Flask routes, login, XP, badges, progression rules, robot checking
├── database.py          SQLite schema and parameterized queries
├── content.py           All levels, quiz, Code Lab challenges, robot missions, badges (answers stay on the server)
├── test_codebuddy.py    Automated tests
├── requirements.txt
├── templates/           base, index, signup, login, level, coding (Code Lab), quiz, robot,
│                        rewards, profile, certificate, error
├── static/              style.css (shared design), script.js, images/mascot.svg
└── instance/            codebuddy.db and secret.key are created here
```

## How it works

| Feature | Rule |
|---|---|
| Levels | Level 1 starts open. Finishing every challenge in a level unlocks the next. Finished levels stay open for revision. Locked levels show a friendly message. |
| Level 6 | Also needs the robot mission to be solved. The server replays the robot's moves to verify them. |
| XP | Level complete 15 XP, first quiz finish 10 XP, each new Code Lab challenge or robot mission 20 XP. Repeating anything never pays twice. |
| Badges | First Steps (Level 1), Quiz Explorer (finish quiz), Logic Master (Level 5), Robot Expert (all 3 missions), Code Master (Level 7), Coding Champion (all 8 levels). |
| Certificate | Locked until all eight levels are complete. Uses the logged-in student's name. Print > Save as PDF (landscape is preset). |
| Code Lab | Safe, ready-made challenges. No code is ever executed with `eval` or `exec`. |

All answers are checked by Flask, never by the browser, and are not sent to the page.

## Safety and privacy

Signup only collects name, username, age and a password (hashed with Werkzeug). Forms and API calls are
CSRF-protected, all SQL is parameterized, and each student can only see their own data.

**This is a prototype.** Before real children use it, it needs parental consent, privacy protections and a
security review. Run it with `debug=False` (change the last line of `app.py`) and set a `SECRET_KEY`
environment variable if you ever host it publicly.
The certificate is a CodeBuddy project certificate, not an officially accredited qualification.

## Notes

- Fonts load from Google Fonts. Without internet the site falls back to system fonts.
- Age limits (5 to 99) and the password length are constants at the top of `app.py`.
