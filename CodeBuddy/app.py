"""CodeBuddy 2.0 - a beginner coding-learning website built with Flask + SQLite.

Run it with:   python app.py      then open http://127.0.0.1:5000
"""
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import content
import database as dbm
from dotenv import load_dotenv

load_dotenv()

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
LEVEL_XP = 15      # XP for completing a level (once)
QUIZ_XP = 10       # XP for completing the quiz (first time only)
SPECIAL_XP = 20    # XP for each Code Lab challenge / Robot mission (once)
MIN_AGE, MAX_AGE = 5, 99
MIN_PASSWORD_LENGTH = 6

app = Flask(__name__)
app.config["DATABASE"] = os.environ.get("CODEBUDDY_DB", dbm.DEFAULT_DB)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=64 * 1024,
)


def load_secret_key():
    """Load a stable secret key from the environment."""
    from_env = os.environ.get("SECRET_KEY")
    if from_env:
        return from_env

    if app.config["DATABASE"].startswith(("postgres://", "postgresql://")):
        raise RuntimeError(
            "SECRET_KEY must be configured in the environment when using PostgreSQL."
        )

    key_path = os.path.join(
        os.path.dirname(app.config["DATABASE"]), "secret.key"
    )
    os.makedirs(os.path.dirname(key_path), exist_ok=True)

    if not os.path.exists(key_path):
        with open(key_path, "w") as key_file:
            key_file.write(secrets.token_hex(32))

    with open(key_path) as key_file:
        return key_file.read().strip()

app.secret_key = load_secret_key()
app.teardown_appcontext(dbm.close_db)
dbm.init_db(app)

# ----------------------------------------------------------------------------
# Email delivery
# ----------------------------------------------------------------------------
def send_otp_email(recipient, otp, purpose):
    """Send a one-time verification code through the Resend HTTPS API."""
    import json
    import urllib.error
    import urllib.request

    api_key = os.environ.get("RESEND_API_KEY")
    sender = os.environ.get("RESEND_FROM", "onboarding@resend.dev")

    if not api_key:
        raise RuntimeError("Resend email service is not configured.")

    descriptions = {
        "signup": "verify the parent or guardian email for CodeBuddy",
        "reset": "reset the CodeBuddy account password",
        "change_email": "verify the new parent or guardian email",
    }
    description = descriptions.get(
        purpose, "verify your CodeBuddy account"
    )

    payload = {
        "from": sender,
        "to": [recipient],
        "subject": "Your CodeBuddy verification code",
        "text": (
            f"Your CodeBuddy code is: {otp}\\n\\n"
            f"Use this code to {description}. "
            "It expires in 10 minutes. Do not share this code with anyone.\\n\\n"
            "If you did not request this, you can ignore this email."
        ),
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "CodeBuddy/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            if response.status not in (200, 201):
                raise RuntimeError("Email delivery request failed.")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Resend email error ({exc.code}): {error_body}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not connect to Resend: {exc.reason}"
        ) from exc


# ----------------------------------------------------------------------------
# Request helpers: current student, CSRF protection, templates
# ----------------------------------------------------------------------------
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def load_student_and_check_csrf():
    g.student = None
    student_id = session.get("student_id")
    if student_id is not None:
        g.student = dbm.get_student(student_id)
        if g.student is None:          # account no longer exists
            session.clear()

    if request.method == "POST":
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
            if request.path.startswith("/api/"):
                return jsonify(error="Your page expired. Please refresh and try again."), 400
            flash("Your page expired. Please try again.", "warning")
            return redirect(url_for("index"))


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@app.context_processor
def inject_globals():
    return {"student": g.get("student"), "LEVEL_COUNT": content.LEVEL_COUNT}


@app.template_filter("pretty_date")
def pretty_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%d %B %Y").lstrip("0")
    except (TypeError, ValueError):
        return ""


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.student is None:
            if request.path.startswith("/api/"):
                return jsonify(error="Please log in first."), 401
            flash("Please log in to open that page.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def lookup(table, key):
    """dict.get that ignores bad keys sent by a browser (lists, objects...)."""
    return table.get(key) if isinstance(key, (str, int)) and not isinstance(key, bool) else None


def safe_next(target):
    """Only allow redirects to pages inside this website."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


# ----------------------------------------------------------------------------
# Learning-progress logic
# ----------------------------------------------------------------------------
def level_task_ids(level):
    return [q["id"] for q in level["questions"]]


def level_overview(student_id):
    """Status and task counts for every level of one student."""
    progress = dbm.get_progress(student_id)
    answered = dbm.get_answered_ids(student_id)
    robots_done = dbm.get_done_challenges(student_id, "robot")
    overview = {}
    for level in content.LEVELS:
        lid = level["id"]
        mission = level.get("robot_mission")
        tasks_total = len(level["questions"]) + (1 if mission else 0)
        tasks_done = sum(1 for qid in level_task_ids(level) if qid in answered)
        if mission and str(mission) in robots_done:
            tasks_done += 1
        completed = lid in progress and progress[lid]["status"] == "completed"
        unlocked = lid == 1 or (lid - 1) in overview and overview[lid - 1]["status"] == "completed"
        if completed:
            status = "completed"
        elif not unlocked:
            status = "locked"
        elif tasks_done > 0:
            status = "in_progress"
        else:
            status = "available"
        overview[lid] = {"status": status, "tasks_done": tasks_done, "tasks_total": tasks_total,
                         "completed_at": progress[lid]["completed_at"] if completed else None}
    return overview


def guest_overview():
    return {level["id"]: {"status": "available" if level["id"] == 1 else "locked",
                          "tasks_done": 0,
                          "tasks_total": len(level["questions"]) + (1 if level.get("robot_mission") else 0),
                          "completed_at": None}
            for level in content.LEVELS}


def try_complete_level(student_id, level_id):
    """Complete the level if every task is done. Pays XP only the first time."""
    info = level_overview(student_id)[level_id]
    if info["status"] in ("locked", "completed"):
        return False
    if info["tasks_done"] < info["tasks_total"]:
        return False
    if dbm.mark_level_completed(student_id, level_id):
        dbm.add_xp(student_id, LEVEL_XP)
        return True
    return False


def evaluate_badges(student_id):
    """Grant every badge the student has earned. Returns the NEW badge names."""
    overview = level_overview(student_id)
    done = lambda lid: overview[lid]["status"] == "completed"
    robots_done = dbm.get_done_challenges(student_id, "robot")
    earned = {
        "First Steps": done(1),
        "Quiz Explorer": dbm.count_quiz_results(student_id) > 0,
        "Logic Master": done(5),
        "Robot Expert": all(str(mid) in robots_done for mid in content.ROBOT_MISSIONS),
        "Code Master": done(7),
        "Coding Champion": all(done(lid) for lid in overview),
    }
    return [name for name, ok in earned.items() if ok and dbm.grant_badge(student_id, name)]


def activities_completed(student_id, overview):
    levels = sum(1 for info in overview.values() if info["status"] == "completed")
    quiz = 1 if dbm.count_quiz_results(student_id) > 0 else 0
    return levels + quiz + dbm.count_done_challenges(student_id)


def next_level_id(overview):
    """The first level the student can work on, or None when everything is done."""
    for lid, info in overview.items():
        if info["status"] in ("available", "in_progress"):
            return lid
    return None


def award_summary(student_id, **extra):
    """Common part of every JSON answer: new badges and the up-to-date XP."""
    new_badges = evaluate_badges(student_id)
    summary = {"new_badges": new_badges, "total_xp": dbm.get_student(student_id)["xp"]}
    summary.update(extra)
    return summary


# ----------------------------------------------------------------------------
# Robot simulation (the server re-plays the moves to be sure they are valid)
# ----------------------------------------------------------------------------
DIRECTIONS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
DIRECTION_ORDER = ["N", "E", "S", "W"]


def simulate_robot(mission, commands):
    x, y = mission["start"]
    facing = mission["facing"]
    rocks = {tuple(rock) for rock in mission["rocks"]}
    for step, command in enumerate(commands, start=1):
        if command in ("left", "right"):
            turn = 1 if command == "right" else -1
            facing = DIRECTION_ORDER[(DIRECTION_ORDER.index(facing) + turn) % 4]
            continue
        dx, dy = DIRECTIONS[facing]
        if command == "backward":
            dx, dy = -dx, -dy
        nx, ny = x + dx, y + dy
        outside = not (0 <= nx < mission["width"] and 0 <= ny < mission["height"])
        if outside or (nx, ny) in rocks:
            return False, f"Move {step} was blocked, so this route does not work."
        x, y = nx, ny
    if [x, y] == mission["target"]:
        return True, "The robot reached the star!"
    return False, "The robot did not finish on the star."


# ----------------------------------------------------------------------------
# Validation helpers for signup and profile
# ----------------------------------------------------------------------------
def validate_name(name):
    if not 2 <= len(name) <= 40:
        return "Please type a name that is 2 to 40 letters long."
    if not re.fullmatch(r"[^\W\d_]+(?:[ '.\-][^\W\d_]+)*\.?", name):
        return "Names can only use letters, spaces, apostrophes, dots and hyphens."
    return None


def validate_age(raw_age):
    try:
        age = int(raw_age)
    except (TypeError, ValueError):
        return None, "Please type your age as a number."
    if not MIN_AGE <= age <= MAX_AGE:
        return None, f"Age must be between {MIN_AGE} and {MAX_AGE}."
    return age, None


# ----------------------------------------------------------------------------
# Pages: home
# ----------------------------------------------------------------------------
@app.route("/")
def index():
    if g.student:
        student_id = g.student["id"]
        overview = level_overview(student_id)
        stats = {"xp": g.student["xp"],
                 "activities": activities_completed(student_id, overview),
                 "badges": len(dbm.get_rewards(student_id))}
        upcoming = next_level_id(overview)
        start_url = url_for("level_page", level_id=upcoming) if upcoming else url_for("certificate")
    else:
        overview = guest_overview()
        stats = {"xp": 0, "activities": 0, "badges": 0}
        start_url = url_for("signup")
    completed = sum(1 for info in overview.values() if info["status"] == "completed")
    return render_template("index.html", levels=content.LEVELS, overview=overview, stats=stats,
                           completed=completed, percent=round(100 * completed / content.LEVEL_COUNT),
                           start_url=start_url)


# ----------------------------------------------------------------------------
# Pages: signup, login, logout
# ----------------------------------------------------------------------------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if g.student:
        return redirect(url_for("index"))

    form = {"name": "", "username": "", "age": "", "guardian_email": ""}

    if request.method == "POST":
        form = {
            "name": request.form.get("name", "").strip(),
            "username": request.form.get("username", "").strip(),
            "age": request.form.get("age", "").strip(),
            "guardian_email": request.form.get("guardian_email", "").strip().lower(),
        }
        password = request.form.get("password", "")
        errors = []

        name_error = validate_name(form["name"])
        if name_error:
            errors.append(name_error)

        if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", form["username"]):
            errors.append("Username must be 3 to 20 letters, numbers or underscores.")

        age, age_error = validate_age(form["age"])
        if age_error:
            errors.append(age_error)

        if len(password) < MIN_PASSWORD_LENGTH or len(password) > 100:
            errors.append(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", form["guardian_email"]):
            errors.append("Please enter a valid parent or guardian email address.")

        if not request.form.get("consent"):
            errors.append("Please tick the box to say a parent, guardian or teacher knows you are signing up.")

        if not errors:
            otp = str(secrets.randbelow(900000) + 100000)
            expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")

            try:
                new_id = dbm.create_student(
                    form["name"], form["username"], age,
                    generate_password_hash(password), form["guardian_email"]
                )
                dbm.create_email_otp(
                    new_id, "signup", generate_password_hash(otp), expires_at
                )
                session["pending_verification_id"] = new_id
                send_otp_email(form["guardian_email"], otp, "signup")
            except Exception as exc:
                if dbm.is_integrity_error(exc):
                    dbm.get_db().rollback()
                    errors.append("That username or guardian email is already registered.")
                else:
                    app.logger.exception("Signup email delivery failed.")
                    flash("Your account was created but email delivery failed. Please contact the site administrator.", "error")
                    return redirect(url_for("signup"))

            if not errors:
                flash("A verification code has been sent to the parent or guardian email.", "success")
                return redirect(url_for("verify_email"))

        for error in errors:
            flash(error, "error")

    return render_template(
        "signup.html", form=form, min_age=MIN_AGE,
        max_age=MAX_AGE, min_password=MIN_PASSWORD_LENGTH
    )


@app.route("/verify-email", methods=["GET", "POST"])
def verify_email():
    student_id = session.get("pending_verification_id")
    if not student_id:
        flash("Please create an account first.", "info")
        return redirect(url_for("signup"))

    student = dbm.get_student(student_id)
    if student is None:
        session.pop("pending_verification_id", None)
        return redirect(url_for("signup"))

    if student["email_verified"]:
        session.pop("pending_verification_id", None)
        return redirect(url_for("login"))

    if request.method == "POST":
        otp = request.form.get("otp", "").strip()
        record = dbm.get_email_otp(student_id, "signup")

        if not record:
            flash("No active verification code was found. Please contact the site administrator.", "error")
        elif record["attempts"] >= 5:
            dbm.delete_email_otp(student_id, "signup")
            flash("Too many incorrect attempts. Please request a new code.", "error")
        else:
            dbm.increment_email_otp_attempts(record["id"])
            expiry = datetime.strptime(
                record["expires_at"], "%Y-%m-%d %H:%M:%S"
            ).replace(tzinfo=timezone.utc)

            if datetime.now(timezone.utc) > expiry:
                dbm.delete_email_otp(student_id, "signup")
                flash("Your code has expired. Please request a new one.", "error")
            elif check_password_hash(record["otp_hash"], otp):
                dbm.verify_guardian_email(student_id)
                dbm.delete_email_otp(student_id, "signup")
                session.clear()
                session["student_id"] = student_id
                flash("Parent/guardian email verified. Welcome to CodeBuddy!", "success")
                return redirect(url_for("index"))
            else:
                flash("Incorrect verification code. Please try again.", "error")

    return render_template("verify_email.html", email=student["guardian_email"])


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.student:
        return redirect(url_for("index"))
    username = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        found = dbm.get_student_by_username(username) if username else None
        if found and check_password_hash(found["password_hash"], password):
            if found["guardian_email"] and not found["email_verified"]:
                session["pending_verification_id"] = found["id"]
                flash("Please verify the parent/guardian email before logging in.", "warning")
                return redirect(url_for("verify_email"))

            target = safe_next(request.args.get("next"))
            session.clear()
            session["student_id"] = found["id"]
            flash(f"Welcome back, {found['name']}! 🎮", "success")
            return redirect(target or url_for("index"))
        flash("Wrong username or password. Please try again.", "error")
    return render_template("login.html", username=username)


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        found = dbm.get_student_by_username(username) if username else None

        if found and found["guardian_email"] and found["email_verified"]:
            otp = f"{secrets.randbelow(1000000):06d}"
            expires_at = (
                datetime.now(timezone.utc) + timedelta(minutes=10)
            ).strftime("%Y-%m-%d %H:%M:%S")

            try:
                dbm.create_email_otp(
                    found["id"], "reset", generate_password_hash(otp), expires_at
                )
                send_otp_email(found["guardian_email"], otp, "reset")
                session["pending_reset_student_id"] = found["id"]
            except Exception:
                app.logger.exception("Password reset email delivery failed.")
                dbm.delete_email_otp(found["id"], "reset")

        flash(
            "If the account has a verified guardian email, a reset code has been sent.",
            "info",
        )
        if session.get("pending_reset_student_id"):
            return redirect(url_for("reset_password"))

    return render_template("forgot_password.html")


@app.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    student_id = session.get("pending_reset_student_id")
    if not student_id:
        flash("Please request a password reset first.", "info")
        return redirect(url_for("forgot_password"))

    student = dbm.get_student(student_id)
    if student is None:
        session.pop("pending_reset_student_id", None)
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        otp = request.form.get("otp", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        record = dbm.get_email_otp(student_id, "reset")

        if not record:
            flash("No active reset code was found. Please request another code.", "error")
        elif record["attempts"] >= 5:
            dbm.delete_email_otp(student_id, "reset")
            session.pop("pending_reset_student_id", None)
            flash("Too many incorrect attempts. Please request another code.", "error")
            return redirect(url_for("forgot_password"))
        else:
            dbm.increment_email_otp_attempts(record["id"])
            expiry = datetime.strptime(
                record["expires_at"], "%Y-%m-%d %H:%M:%S"
            ).replace(tzinfo=timezone.utc)

            if datetime.now(timezone.utc) > expiry:
                dbm.delete_email_otp(student_id, "reset")
                flash("Your code has expired. Please request another one.", "error")
            elif not re.fullmatch(r"[0-9]{6}", otp) or not check_password_hash(record["otp_hash"], otp):
                flash("Incorrect verification code. Please try again.", "error")
            elif len(password) < MIN_PASSWORD_LENGTH or len(password) > 100:
                flash(f"Password must be between {MIN_PASSWORD_LENGTH} and 100 characters.", "error")
            elif password != confirm_password:
                flash("The passwords do not match.", "error")
            else:
                dbm.update_student_password(
                    student_id, generate_password_hash(password)
                )
                dbm.delete_email_otp(student_id, "reset")
                session.pop("pending_reset_student_id", None)
                flash("Your password has been reset. Please log in.", "success")
                return redirect(url_for("login"))

    return render_template("reset_password.html", min_password=MIN_PASSWORD_LENGTH)


@app.post("/logout")
def logout():
    session.clear()
    flash("You have logged out. See you soon! 👋", "info")
    return redirect(url_for("index"))


# ----------------------------------------------------------------------------
# Pages and API: levels
# ----------------------------------------------------------------------------
@app.route("/level/<int:level_id>")
@login_required
def level_page(level_id):
    level = content.LEVEL_BY_ID.get(level_id)
    if level is None:
        abort(404)
    student_id = g.student["id"]
    overview = level_overview(student_id)
    info = overview[level_id]
    if info["status"] == "locked":
        flash(f"Level {level_id} is locked 🔒. Finish Level {level_id - 1} first to unlock it!", "warning")
        return redirect(url_for("index"))

    answered = dbm.get_answered_ids(student_id)
    mission_id = level.get("robot_mission")
    robot_done = bool(mission_id) and str(mission_id) in dbm.get_done_challenges(student_id, "robot")
    next_unlocked = level_id < content.LEVEL_COUNT and overview[level_id + 1]["status"] != "locked"
    if level_id == content.LEVEL_COUNT:
        next_url = url_for("certificate") if info["status"] == "completed" else None
    else:
        next_url = url_for("level_page", level_id=level_id + 1) if next_unlocked else None

    payload = {
        "id": level_id,
        "questions": [content.public_question(q) for q in level["questions"]],
        "solved": [qid for qid in level_task_ids(level) if qid in answered],
        "robot": {"mission": content.ROBOT_MISSIONS[mission_id], "solved": robot_done} if mission_id else None,
        "tasksDone": info["tasks_done"], "tasksTotal": info["tasks_total"],
        "completed": info["status"] == "completed", "nextUrl": next_url,
        "xp": LEVEL_XP,
    }
    return render_template("level.html", level=level, info=info, payload=payload, next_url=next_url,
                           prev_url=url_for("level_page", level_id=level_id - 1) if level_id > 1 else None)


@app.post("/api/level/<int:level_id>/check")
@login_required
def api_level_check(level_id):
    level = content.LEVEL_BY_ID.get(level_id)
    if level is None:
        return jsonify(error="That level does not exist."), 404
    student_id = g.student["id"]
    if level_overview(student_id)[level_id]["status"] == "locked":
        return jsonify(error="This level is still locked."), 403
    data = request.get_json(silent=True) or {}
    question = next((q for q in level["questions"] if q["id"] == data.get("question_id")), None)
    if question is None:
        return jsonify(error="Unknown question."), 400
    if not content.answer_matches(question, data.get("answer")):
        return jsonify(correct=False, message="Not quite yet. Try again, or tap the hint! 💡")

    dbm.ensure_progress(student_id, level_id)
    dbm.record_answer(student_id, level_id, question["id"])
    completed_now = try_complete_level(student_id, level_id)
    info = level_overview(student_id)[level_id]
    return jsonify(correct=True, message=question["explanation"],
                   **award_summary(student_id, xp_gained=LEVEL_XP if completed_now else 0,
                                   level_completed=completed_now, tasks_done=info["tasks_done"],
                                   tasks_total=info["tasks_total"]))


# ----------------------------------------------------------------------------
# Pages and API: Code Lab
# ----------------------------------------------------------------------------
@app.route("/codelab")
@login_required
def codelab():
    done = dbm.get_done_challenges(g.student["id"], "lab")
    challenges = [{"id": c["id"], "title": c["title"], "code": c["code"], "lines": c["lines"],
                   "question": content.public_question(c["question"])} for c in content.LAB_CHALLENGES]
    return render_template("coding.html", challenges=challenges, solved=sorted(done), xp=SPECIAL_XP)


@app.post("/api/lab/check")
@login_required
def api_lab_check():
    data = request.get_json(silent=True) or {}
    challenge = lookup(content.LAB_BY_ID, data.get("question_id"))
    if challenge is None:
        return jsonify(error="Unknown challenge."), 400
    question = challenge["question"]
    if not content.answer_matches(question, data.get("answer")):
        return jsonify(correct=False, message="Not quite yet. Try again, or tap the hint! 💡")
    student_id = g.student["id"]
    first_time = dbm.record_challenge(student_id, "lab", challenge["id"])
    if first_time:
        dbm.add_xp(student_id, SPECIAL_XP)
        dbm.add_pet_energy(student_id, 5)
    pet_energy = dbm.get_pet_state(student_id)["energy"]
    return jsonify(correct=True, message=question["explanation"],
                   **award_summary(student_id, xp_gained=SPECIAL_XP if first_time else 0,
                                   pet_energy=pet_energy))


# ----------------------------------------------------------------------------
# Pages and API: Quiz
# ----------------------------------------------------------------------------
@app.route("/quiz")
@login_required
def quiz():
    best, total = dbm.best_quiz_score(g.student["id"])
    return render_template("quiz.html",
                           questions=[content.public_question(q) for q in content.QUIZ_QUESTIONS],
                           best=best, total=total, xp=QUIZ_XP,
                           already_rewarded=dbm.count_quiz_results(g.student["id"]) > 0)


@app.post("/api/quiz/check")
@login_required
def api_quiz_check():
    data = request.get_json(silent=True) or {}
    question = lookup(content.QUIZ_BY_ID, data.get("question_id"))
    if question is None:
        return jsonify(error="Unknown question."), 400
    correct = content.answer_matches(question, data.get("answer"))
    return jsonify(correct=correct,
                   message=question["explanation"] if correct else "Not quite. " + question["explanation"])


@app.post("/api/quiz/submit")
@login_required
def api_quiz_submit():
    data = request.get_json(silent=True) or {}
    answers = data.get("answers")
    if not isinstance(answers, dict):
        return jsonify(error="No answers were sent."), 400
    score = sum(1 for q in content.QUIZ_QUESTIONS if content.answer_matches(q, answers.get(q["id"])))
    total = len(content.QUIZ_QUESTIONS)
    student_id = g.student["id"]
    first_time = dbm.count_quiz_results(student_id) == 0
    dbm.save_quiz_result(student_id, score, total)
    if first_time:
        dbm.add_xp(student_id, QUIZ_XP)
        dbm.add_pet_energy(student_id, 5)
    best, _ = dbm.best_quiz_score(student_id)
    pet_energy = dbm.get_pet_state(student_id)["energy"]
    return jsonify(score=score, total=total, best=best,
                   **award_summary(student_id, xp_gained=QUIZ_XP if first_time else 0,
                                   pet_energy=pet_energy))


# ----------------------------------------------------------------------------
# Pages and API: Robot Navigator
# ----------------------------------------------------------------------------
@app.route("/robot")
@login_required
def robot():
    done = dbm.get_done_challenges(g.student["id"], "robot")
    return render_template("robot.html", missions=list(content.ROBOT_MISSIONS.values()),
                           solved=sorted(done), xp=SPECIAL_XP)


@app.post("/api/robot/check")
@login_required
def api_robot_check():
    data = request.get_json(silent=True) or {}
    mission = lookup(content.ROBOT_MISSIONS, data.get("mission_id"))
    commands = data.get("commands")
    if (mission is None or not isinstance(commands, list) or len(commands) > 300
            or not all(c in content.ROBOT_COMMANDS for c in commands)):
        return jsonify(error="Those robot commands are not valid."), 400
    reached, message = simulate_robot(mission, commands)
    if not reached:
        return jsonify(correct=False, message=message)

    student_id = g.student["id"]
    first_time = dbm.record_challenge(student_id, "robot", str(mission["id"]))
    xp_gained = 0
    if first_time:
        dbm.add_xp(student_id, SPECIAL_XP)
        dbm.add_pet_energy(student_id, 5)
        xp_gained = SPECIAL_XP
    level_completed = False
    xp_level = 0
    if mission["id"] == content.LEVEL_ROBOT_MISSION:
        level_completed = try_complete_level(student_id, 6)
        xp_level = LEVEL_XP if level_completed else 0
    pet_energy = dbm.get_pet_state(student_id)["energy"]
    return jsonify(correct=True, message=message,
                   **award_summary(student_id, xp_gained=xp_gained + xp_level,
                                   level_completed=level_completed,
                                   pet_energy=pet_energy))


# ----------------------------------------------------------------------------
# Pages: rewards, profile, certificate
# ----------------------------------------------------------------------------
@app.route("/rewards")
@login_required
def rewards():
    earned = dbm.get_rewards(g.student["id"])
    return render_template("rewards.html", badges=content.BADGES, earned=earned,
                           level_xp=LEVEL_XP, quiz_xp=QUIZ_XP, special_xp=SPECIAL_XP)


@app.route("/pet", methods=["GET", "POST"])
@login_required
def pet():
    student_id = g.student["id"]

    if request.method == "POST":
        pet_name = request.form.get("pet_name", "").strip()

        if not 2 <= len(pet_name) <= 20:
            flash("Pet name must be between 2 and 20 characters.", "error")
        elif not re.fullmatch(r"[A-Za-z0-9 ]+", pet_name):
            flash("Use only letters and numbers for the pet name.", "error")
        else:
            dbm.update_pet_name(student_id, pet_name)
            flash("Your pet's name has been updated!", "success")
            return redirect(url_for("pet"))

    pet_state = dbm.get_pet_state(student_id)
    return render_template("pet.html", pet=pet_state)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    student_id = g.student["id"]
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        age, age_error = validate_age(request.form.get("age", "").strip())
        name_error = validate_name(name)
        if name_error or age_error:
            flash(name_error or age_error, "error")
        else:
            dbm.update_student_profile(student_id, name, age)
            flash("Your profile was updated. ✅", "success")
            return redirect(url_for("profile"))
    overview = level_overview(student_id)
    completed = sum(1 for info in overview.values() if info["status"] == "completed")
    return render_template("profile.html", overview=overview, levels=content.LEVELS,
                           completed=completed, percent=round(100 * completed / content.LEVEL_COUNT),
                           earned=dbm.get_rewards(student_id), badges=content.BADGES,
                           min_age=MIN_AGE, max_age=MAX_AGE,
                           form_name=request.form.get("name", g.student["name"]),
                           form_age=request.form.get("age", g.student["age"]))


@app.route("/certificate")
@login_required
def certificate():
    overview = level_overview(g.student["id"])
    completed = sum(1 for info in overview.values() if info["status"] == "completed")
    unlocked = completed == content.LEVEL_COUNT
    return render_template("certificate.html", unlocked=unlocked, completed=completed,
                           completed_at=overview[content.LEVEL_COUNT]["completed_at"])


# ----------------------------------------------------------------------------
# Friendly error pages
# ----------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify(error="Not found."), 404
    return render_template("error.html", code=404, message="We could not find that page."), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return render_template("error.html", code=405, message="That page cannot be opened this way."), 405


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", code=500, message="Something went wrong on our side."), 500


if __name__ == "__main__":
    app.run(debug=True)
