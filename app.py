"""SkillVerify v2: users prove skills with server-scored quizzes."""
import os, secrets, sqlite3, time
from functools import wraps
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from questions import QUIZZES

PASS_MARK = 4          # correct answers needed
TIME_LIMIT = 300       # seconds
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS verified(user_id INTEGER REFERENCES users(id), skill TEXT, score INTEGER,
  PRIMARY KEY(user_id, skill));
"""

def create_app(db_path="skillverify.db", secret=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secret or os.environ.get("SECRET_KEY") or secrets.token_hex(32),
                      SESSION_COOKIE_SAMESITE="Lax")

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(db_path)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close(_):
        conn = g.pop("db", None)
        if conn: conn.close()

    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA)

    def csrf_token():
        return session.setdefault("csrf", secrets.token_hex(16))
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            sent = request.form.get("csrf", "")
            if not session.get("csrf") or not secrets.compare_digest(sent, session["csrf"]):
                abort(400)

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user" not in session:
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    @app.route("/")
    def home():
        skill = request.args.get("skill", "")
        query = "SELECT u.username, v.skill, v.score FROM verified v JOIN users u ON u.id = v.user_id"
        args = ()
        if skill:
            query, args = query + " WHERE v.skill = ?", (skill,)
        rows = db().execute(query + " ORDER BY v.score DESC, u.username", args).fetchall()
        return render_template("home.html", rows=rows, quizzes=QUIZZES, skill=skill)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("username", "").strip().lower()
            password = request.form.get("password", "")
            if not (3 <= len(name) <= 20 and name.isalnum()) or len(password) < 8:
                flash("Username: 3-20 letters or digits. Password: at least 8 characters.")
            else:
                try:
                    with db():
                        cur = db().execute("INSERT INTO users(username, password) VALUES(?, ?)",
                                           (name, generate_password_hash(password)))
                    session.clear()
                    session.update(user=name, uid=cur.lastrowid)
                    return redirect(url_for("home"))
                except sqlite3.IntegrityError:
                    flash("That username is taken.")
        return render_template("auth.html", title="Register")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            row = db().execute("SELECT * FROM users WHERE username = ?",
                               (request.form.get("username", "").strip().lower(),)).fetchone()
            if row and check_password_hash(row["password"], request.form.get("password", "")):
                session.clear()
                session.update(user=row["username"], uid=row["id"])
                return redirect(url_for("home"))
            flash("Wrong username or password.")
        return render_template("auth.html", title="Login")

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        return redirect(url_for("home"))

    @app.route("/quiz/<skill>", methods=["GET", "POST"])
    @login_required
    def quiz(skill):
        if skill not in QUIZZES: abort(404)
        questions, key = QUIZZES[skill], f"start_{skill}"
        if request.method == "GET":
            session.setdefault(key, time.time())   # reloading does not reset the clock
            return render_template("quiz.html", skill=skill, questions=questions, limit=TIME_LIMIT)
        started = session.pop(key, None)
        if started is None or time.time() - started > TIME_LIMIT:
            flash("Time ran out. Start the quiz again.")
            return redirect(url_for("home"))
        score = sum(request.form.get(f"q{i}") == str(q["answer"]) for i, q in enumerate(questions))
        if score >= PASS_MARK:
            with db():
                db().execute("""INSERT INTO verified VALUES(?, ?, ?) ON CONFLICT(user_id, skill)
                                DO UPDATE SET score = MAX(score, excluded.score)""",
                             (session["uid"], skill, score))
        flash(f"{skill}: {score}/{len(questions)}. " + ("Verified!" if score >= PASS_MARK else "Not yet verified."))
        return redirect(url_for("home"))

    return app

if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
