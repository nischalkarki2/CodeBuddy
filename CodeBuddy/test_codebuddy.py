"""Automated tests for CodeBuddy. Run with:  python test_codebuddy.py"""
import importlib
import os
import re
import sqlite3
import tempfile
import unittest
from collections import deque
from html.parser import HTMLParser

TEMP_DIR = tempfile.mkdtemp()
os.environ["CODEBUDDY_DB"] = os.path.join(TEMP_DIR, "instance", "test.db")

import app as app_module  # noqa: E402  (must come after the env var above)
import content  # noqa: E402

DB_PATH = os.environ["CODEBUDDY_DB"]


class PageParser(HTMLParser):
    """Collects ids, links and static files used by a page."""
    def __init__(self):
        super().__init__()
        self.ids, self.links, self.assets = [], [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        if tag in ("link", "script", "img") and (attrs.get("href") or attrs.get("src")):
            self.assets.append(attrs.get("href") or attrs.get("src"))


def new_client():
    return app_module.app.test_client()


def token_for(client):
    client.get("/login")
    with client.session_transaction() as sess:
        return sess["csrf"]


def signup(client, username="sam", name="Sam Taylor", age="9", password="secret1", consent=True):
    data = {"csrf_token": token_for(client), "name": name, "username": username, "age": age, "password": password}
    if consent:
        data["consent"] = "yes"
    return client.post("/signup", data=data, follow_redirects=True)


def api(client, url, payload):
    with client.session_transaction() as sess:
        token = sess.get("csrf", "")
    return client.post(url, json=payload, headers={"X-CSRF-Token": token})


def solve_level(client, level_id):
    """Answer every question of a level correctly. Returns the last JSON answer."""
    last = None
    for q in content.LEVEL_BY_ID[level_id]["questions"]:
        last = api(client, f"/api/level/{level_id}/check", {"question_id": q["id"], "answer": q["answer"]}).get_json()
    return last


def robot_solution(mission):
    """Breadth-first search for a command list that reaches the star."""
    start = (mission["start"][0], mission["start"][1], mission["facing"])
    rocks = {tuple(r) for r in mission["rocks"]}
    order = app_module.DIRECTION_ORDER
    queue, seen = deque([(start, [])]), {start}
    while queue:
        (x, y, face), path = queue.popleft()
        if [x, y] == mission["target"]:
            return path
        options = [("left", (x, y, order[(order.index(face) - 1) % 4])),
                   ("right", (x, y, order[(order.index(face) + 1) % 4]))]
        dx, dy = app_module.DIRECTIONS[face]
        for name, sign in (("forward", 1), ("backward", -1)):
            nx, ny = x + sign * dx, y + sign * dy
            if 0 <= nx < mission["width"] and 0 <= ny < mission["height"] and (nx, ny) not in rocks:
                options.append((name, (nx, ny, face)))
        for name, state in options:
            if state not in seen:
                seen.add(state)
                queue.append((state, path + [name]))
    return None


def finish_everything(client):
    """Complete all eight levels (including the Level 6 robot mission)."""
    for number in range(1, 9):
        solve_level(client, number)
        if number == 6:
            path = robot_solution(content.ROBOT_MISSIONS[1])
            api(client, "/api/robot/check", {"mission_id": 1, "commands": path})
            solve_level(client, 6)


def db_query(sql, params=()):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


class CodeBuddyTests(unittest.TestCase):
    def setUp(self):
        conn = sqlite3.connect(DB_PATH)
        for table in ("quiz_results", "rewards", "special_challenges", "level_answers", "progress", "students"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
        conn.close()
        self.client = new_client()

    def xp(self, username="sam"):
        return db_query("SELECT xp FROM students WHERE username = ?", (username,))[0]["xp"]

    # ---- pages, navigation, assets ----
    def test_home_loads_for_guest(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        text = page.get_data(as_text=True)
        self.assertIn("Hey, Young Coder!", text)
        for number in range(1, 9):
            self.assertIn(f"Level {number:02d}", text)

    def test_protected_pages_need_login(self):
        for url in ("/level/1", "/codelab", "/quiz", "/robot", "/rewards", "/profile", "/certificate"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/login", response.headers["Location"])
        self.assertEqual(api(self.client, "/api/level/1/check", {}).status_code, 400)  # no CSRF token yet
        token_for(self.client)
        self.assertEqual(api(self.client, "/api/quiz/check", {}).status_code, 401)

    def test_static_files_exist_and_no_broken_links_or_duplicate_ids(self):
        signup(self.client)
        finish_everything(self.client)          # every level and the certificate are now open
        pages = ["/", "/signup", "/login", "/codelab", "/quiz", "/robot", "/rewards", "/profile", "/certificate"] + \
                [f"/level/{n}" for n in range(1, 9)]
        checked = set()
        for url in pages:
            response = self.client.get(url, follow_redirects=True)
            self.assertEqual(response.status_code, 200, url)
            parser = PageParser()
            parser.feed(response.get_data(as_text=True))
            self.assertEqual(len(parser.ids), len(set(parser.ids)), f"duplicate ids on {url}")
            for target in parser.links + parser.assets:
                if target.startswith("#") or target.startswith("http") or target in checked:
                    continue
                checked.add(target)
                result = self.client.get(target.split("#")[0], follow_redirects=True)
                self.assertLess(result.status_code, 400, f"{target} linked from {url}")
                result.close()
        self.assertIn("/static/style.css", checked)
        self.assertIn("/static/script.js", checked)
        self.assertEqual(self.client.get("/nope").status_code, 404)
        self.assertEqual(self.client.get("/level/99").status_code, 404)

    # ---- signup / login ----
    def test_signup_login_logout_and_hashing(self):
        response = signup(self.client)
        self.assertIn("Welcome to CodeBuddy, Sam Taylor", response.get_data(as_text=True))
        row = db_query("SELECT password_hash FROM students WHERE username = 'sam'")[0]
        self.assertNotIn("secret1", row["password_hash"])
        self.assertTrue(row["password_hash"].startswith(("scrypt:", "pbkdf2:")))
        token = token_for(self.client)
        self.client.post("/logout", data={"csrf_token": token})
        self.assertEqual(self.client.get("/profile").status_code, 302)
        bad = self.client.post("/login", data={"csrf_token": token_for(self.client), "username": "sam", "password": "wrong"})
        self.assertIn("Wrong username or password", bad.get_data(as_text=True))
        good = self.client.post("/login", data={"csrf_token": token_for(self.client), "username": "SAM", "password": "secret1"},
                                follow_redirects=True)
        self.assertIn("Welcome back, Sam Taylor", good.get_data(as_text=True))

    def test_duplicate_and_invalid_signups_are_rejected(self):
        signup(self.client)
        other = new_client()
        self.assertIn("already taken", signup(other, username="SAM").get_data(as_text=True))
        for kwargs, expected in [({"username": "a b"}, "Username must be"), ({"age": "2"}, "Age must be"),
                                 ({"age": "abc"}, "age as a number"), ({"password": "123"}, "Password must be"),
                                 ({"name": "<b>x</b>"}, "Names can only"), ({"consent": False}, "parent, guardian")]:
            text = signup(new_client(), **{"username": "other", **kwargs}).get_data(as_text=True)
            self.assertIn(expected, text)
        self.assertEqual(len(db_query("SELECT id FROM students")), 1)

    def test_csrf_blocks_forms_without_token(self):
        self.client.get("/signup")
        response = self.client.post("/signup", data={"name": "Sam", "username": "sam", "age": "9", "password": "secret1"},
                                    follow_redirects=True)
        self.assertIn("page expired", response.get_data(as_text=True))
        self.assertEqual(len(db_query("SELECT id FROM students")), 0)

    # ---- levels, locking, XP ----
    def test_locked_levels_and_wrong_answers(self):
        signup(self.client)
        locked = self.client.get("/level/2", follow_redirects=True)
        self.assertIn("Level 2 is locked", locked.get_data(as_text=True))
        self.assertEqual(api(self.client, "/api/level/2/check", {"question_id": "L2Q1", "answer": "x"}).status_code, 403)
        question = content.LEVEL_BY_ID[1]["questions"][0]
        wrong = api(self.client, "/api/level/1/check", {"question_id": question["id"], "answer": "nonsense"}).get_json()
        self.assertFalse(wrong["correct"])
        self.assertEqual(self.xp(), 0)
        self.assertEqual(db_query("SELECT * FROM level_answers"), [])
        self.assertEqual(api(self.client, "/api/level/1/check", {"question_id": "L1Q3", "answer": ["a"]}).get_json()["correct"], False)

    def test_completing_levels_unlocks_next_and_pays_xp_once(self):
        signup(self.client)
        result = solve_level(self.client, 1)
        self.assertTrue(result["level_completed"])
        self.assertEqual(self.xp(), 15)
        self.assertIn("First Steps", result["new_badges"])
        again = solve_level(self.client, 1)          # repeat the same level
        self.assertFalse(again["level_completed"])
        self.assertEqual(self.xp(), 15)
        self.assertEqual(len(db_query("SELECT * FROM rewards")), 1)
        self.assertEqual(self.client.get("/level/2").status_code, 200)   # unlocked
        self.assertEqual(self.client.get("/level/1").status_code, 200)   # revision allowed
        self.assertEqual(self.client.get("/level/3", follow_redirects=True).status_code, 200)
        self.assertIn("Level 3 is locked", self.client.get("/level/3", follow_redirects=True).get_data(as_text=True))

    def test_progress_survives_restart_and_new_login(self):
        signup(self.client)
        solve_level(self.client, 1)
        q = content.LEVEL_BY_ID[2]["questions"][0]
        api(self.client, "/api/level/2/check", {"question_id": q["id"], "answer": q["answer"]})
        importlib.reload(app_module)                  # simulates restarting Flask
        fresh = app_module.app.test_client()
        login = fresh.post("/login", data={"csrf_token": token_for(fresh), "username": "sam", "password": "secret1"})
        self.assertEqual(login.status_code, 302)
        page = fresh.get("/").get_data(as_text=True)
        self.assertIn("COMPLETED", page)
        self.assertIn("IN PROGRESS", page)
        self.assertIn("1 of 3 challenges done", page)

    def test_level_six_needs_robot_and_full_journey_gives_certificate(self):
        signup(self.client)
        locked = self.client.get("/certificate").get_data(as_text=True)
        self.assertIn("Certificate locked", locked)
        for number in range(1, 6):
            self.assertTrue(solve_level(self.client, number)["level_completed"], number)
        questions_only = solve_level(self.client, 6)
        self.assertFalse(questions_only["level_completed"])          # robot task still missing
        self.assertEqual(questions_only["tasks_done"], 2)
        self.assertEqual(self.client.get("/level/7", follow_redirects=False).status_code, 302)
        mission = content.ROBOT_MISSIONS[1]
        done = api(self.client, "/api/robot/check", {"mission_id": 1, "commands": robot_solution(mission)}).get_json()
        self.assertTrue(done["level_completed"])
        self.assertEqual(done["xp_gained"], 20 + 15)
        self.assertTrue(solve_level(self.client, 7)["level_completed"])
        self.assertIn("Certificate locked", self.client.get("/certificate").get_data(as_text=True))
        final = solve_level(self.client, 8)
        self.assertTrue(final["level_completed"])
        self.assertIn("Coding Champion", final["new_badges"])
        certificate = self.client.get("/certificate").get_data(as_text=True)
        self.assertIn("Sam Taylor", certificate)
        self.assertIn("Print Certificate", certificate)
        self.assertIn("not an officially accredited qualification", certificate)
        self.assertEqual(self.xp(), 15 * 8 + 20)
        names = {r["badge_name"] for r in db_query("SELECT badge_name FROM rewards")}
        self.assertEqual(names, {"First Steps", "Logic Master", "Code Master", "Coding Champion"})

    # ---- students cannot see each other ----
    def test_students_are_isolated(self):
        signup(self.client)
        solve_level(self.client, 1)
        other = new_client()
        signup(other, username="alex", name="Alex Lee")
        self.assertIn("Level 2 is locked", other.get("/level/2", follow_redirects=True).get_data(as_text=True))
        profile = other.get("/profile").get_data(as_text=True)
        self.assertIn("Alex Lee", profile)
        self.assertNotIn("Sam Taylor", profile)
        self.assertEqual(self.xp("alex"), 0)
        self.assertIn("Certificate locked", other.get("/certificate").get_data(as_text=True))

    # ---- quiz ----
    def test_quiz_scoring_and_xp_once(self):
        signup(self.client)
        q = content.QUIZ_QUESTIONS[0]
        self.assertTrue(api(self.client, "/api/quiz/check", {"question_id": q["id"], "answer": q["answer"]}).get_json()["correct"])
        self.assertFalse(api(self.client, "/api/quiz/check", {"question_id": q["id"], "answer": "nope"}).get_json()["correct"])
        answers = {item["id"]: item["answer"] for item in content.QUIZ_QUESTIONS}
        answers["QZ1"] = "wrong"
        first = api(self.client, "/api/quiz/submit", {"answers": answers}).get_json()
        self.assertEqual((first["score"], first["total"]), (7, 8))
        self.assertEqual(first["xp_gained"], 10)
        self.assertIn("Quiz Explorer", first["new_badges"])
        second = api(self.client, "/api/quiz/submit", {"answers": {k: v for k, v in answers.items()}}).get_json()
        self.assertEqual(second["xp_gained"], 0)
        self.assertEqual(self.xp(), 10)
        self.assertEqual(len(db_query("SELECT * FROM quiz_results")), 2)
        self.assertEqual(api(self.client, "/api/quiz/submit", {"answers": "bad"}).status_code, 400)

    # ---- robot ----
    def test_robot_missions_are_solvable_and_validated(self):
        signup(self.client)
        for mission_id, mission in content.ROBOT_MISSIONS.items():
            path = robot_solution(mission)
            self.assertIsNotNone(path, f"mission {mission_id} cannot be solved")
            ok = api(self.client, "/api/robot/check", {"mission_id": mission_id, "commands": path}).get_json()
            self.assertTrue(ok["correct"])
            repeat = api(self.client, "/api/robot/check", {"mission_id": mission_id, "commands": path}).get_json()
            self.assertEqual(repeat["xp_gained"], 0)
        self.assertEqual(self.xp(), 60)
        self.assertEqual({r["badge_name"] for r in db_query("SELECT badge_name FROM rewards")}, {"Robot Expert"})

    def test_robot_cannot_leave_grid_or_cheat(self):
        signup(self.client)
        # Mission 1 starts at (0,0) facing East; turning left faces North, so forward leaves the grid.
        out = api(self.client, "/api/robot/check", {"mission_id": 1, "commands": ["left", "forward"]}).get_json()
        self.assertFalse(out["correct"])
        short = api(self.client, "/api/robot/check", {"mission_id": 1, "commands": ["forward"]}).get_json()
        self.assertFalse(short["correct"])
        rock = api(self.client, "/api/robot/check", {"mission_id": 2, "commands": ["forward", "forward", "right", "forward"]}).get_json()
        self.assertFalse(rock["correct"])
        for bad in ({"mission_id": 1, "commands": ["fly"]}, {"mission_id": 9, "commands": []},
                    {"mission_id": [1], "commands": []}, {"mission_id": 1, "commands": "x"}):
            self.assertEqual(api(self.client, "/api/robot/check", bad).status_code, 400)
        self.assertEqual(self.xp(), 0)

    # ---- code lab ----
    def test_code_lab_xp_once(self):
        signup(self.client)
        challenge = content.LAB_CHALLENGES[0]["question"]
        wrong = api(self.client, "/api/lab/check", {"question_id": challenge["id"], "answer": "x"}).get_json()
        self.assertFalse(wrong["correct"])
        right = api(self.client, "/api/lab/check", {"question_id": challenge["id"], "answer": challenge["answer"]}).get_json()
        self.assertEqual(right["xp_gained"], 20)
        again = api(self.client, "/api/lab/check", {"question_id": challenge["id"], "answer": challenge["answer"]}).get_json()
        self.assertEqual(again["xp_gained"], 0)
        self.assertEqual(self.xp(), 20)
        arrange = content.LAB_CHALLENGES[1]["question"]
        self.assertTrue(api(self.client, "/api/lab/check", {"question_id": arrange["id"], "answer": arrange["answer"]}).get_json()["correct"])
        self.assertFalse(api(self.client, "/api/lab/check", {"question_id": arrange["id"], "answer": list(reversed(arrange["answer"]))}).get_json()["correct"])

    def test_answers_are_not_sent_to_the_browser(self):
        signup(self.client)
        for url in ("/level/1", "/quiz", "/codelab"):
            html = self.client.get(url).get_data(as_text=True)
            self.assertNotIn('"answer"', html, url)
            self.assertNotIn("Great algorithm", html, url)

    # ---- home stats + profile ----
    def test_home_stats_and_profile_update(self):
        signup(self.client)
        solve_level(self.client, 1)
        home = self.client.get("/").get_data(as_text=True)
        self.assertRegex(home, r'<strong id="stat-xp">15</strong>')
        self.assertRegex(re.sub(r"\s+", " ", home), r"<strong>1</strong><span>Activities completed</span>")
        self.assertRegex(re.sub(r"\s+", " ", home), r"<strong>1</strong><span>Badges unlocked</span>")
        token = token_for(self.client)
        bad = self.client.post("/profile", data={"csrf_token": token, "name": "Sam", "age": "200"})
        self.assertIn("Age must be", bad.get_data(as_text=True))
        good = self.client.post("/profile", data={"csrf_token": token, "name": "Samuel Taylor", "age": "10"}, follow_redirects=True)
        self.assertIn("Samuel Taylor", good.get_data(as_text=True))
        self.assertNotIn("password_hash", good.get_data(as_text=True))

    def test_open_redirect_is_blocked(self):
        signup(self.client)
        self.client.post("/logout", data={"csrf_token": token_for(self.client)})
        response = self.client.post("/login?next=//evil.example", data={"csrf_token": token_for(self.client),
                                    "username": "sam", "password": "secret1"})
        self.assertEqual(response.headers["Location"], "/")


if __name__ == "__main__":
    unittest.main(verbosity=2)
