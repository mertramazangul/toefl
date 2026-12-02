import hmac
import json
import os
import random
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import (Flask, abort, g, jsonify, redirect, render_template, request,
                   send_from_directory, session, url_for)

BASE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("TOEFL_DATA", BASE / "data"))
DB_PATH = DATA_DIR / "toefl.sqlite3"
UPLOADS = DATA_DIR / "uploads"
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
_key_file = DATA_DIR / "secret.key"
if not _key_file.exists():
    _key_file.write_text(secrets.token_hex(32))
app.secret_key = _key_file.read_text().strip()
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=60)

PASSWORD = os.environ.get("TOEFL_PASSWORD", "")
USERNAME = os.environ.get("TOEFL_USER", "admin")

SKILLS = {
    "reading": {"title": "Reading", "desc": "Practice reading tasks", "tasks": [
        ("fill_blanks", "Fill the blanks"), ("daily_life", "Read in Daily Life"), ("passage", "Read the Passage")]},
    "listening": {"title": "Listening", "desc": "Practice listening tasks", "tasks": [
        ("choose_response", "Choose a Response"), ("conversation", "Conversation"),
        ("announcement", "Announcement"), ("academic_talk", "Academic Talk")]},
    "writing": {"title": "Writing", "desc": "Practice writing tasks", "tasks": [
        ("build_sentence", "Build a Sentence"), ("email", "Email Writing"), ("discussion", "Academic Discussion")]},
    "speaking": {"title": "Speaking", "desc": "Practice speaking tasks", "tasks": [
        ("listen_repeat", "Listen and Repeat"), ("interview", "Speaking Interview")]},
}
TASK_NAMES = {k: n for s in SKILLS.values() for k, n in s["tasks"]}
TASK_SKILL = {k: sk for sk, s in SKILLS.items() for k, _ in s["tasks"]}
MCQ_TASKS = {"daily_life", "passage", "choose_response", "conversation", "announcement", "academic_talk"}
SUBJECTIVE = {"email", "discussion", "interview"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions(
  id INTEGER PRIMARY KEY, skill TEXT NOT NULL, task TEXT NOT NULL, content TEXT NOT NULL,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS attempts(
  id INTEGER PRIMARY KEY, question_id INTEGER NOT NULL, score REAL, max_score REAL,
  answer TEXT, seconds INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS vocab(
  id INTEGER PRIMARY KEY, set_no INTEGER NOT NULL, word TEXT NOT NULL UNIQUE, meaning TEXT, example TEXT);
CREATE TABLE IF NOT EXISTS vocab_progress(
  word_id INTEGER PRIMARY KEY, known INTEGER NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    if con.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0:
        from seed_data import QUESTIONS
        for q in QUESTIONS:
            con.execute("INSERT INTO questions(skill,task,content) VALUES(?,?,?)",
                        (q["skill"], q["task"], json.dumps(q["content"], ensure_ascii=False)))
    if con.execute("SELECT COUNT(*) FROM vocab").fetchone()[0] == 0:
        from seed_data import VOCAB
        for i, (w, m, e) in enumerate(VOCAB):
            con.execute("INSERT INTO vocab(set_no,word,meaning,example) VALUES(?,?,?,?)", (i // 10 + 1, w, m, e))
    con.commit()
    con.close()


init_db()


# ------------------------------------------------------------------ auth
@app.before_request
def gate():
    if not PASSWORD or request.endpoint in ("login", "static", "health"):
        return
    if not session.get("ok"):
        if request.path.startswith("/api/"):
            return jsonify(error="auth"), 401
        return redirect(url_for("login", next=request.path))


@app.route("/health")
def health():
    return "ok"


@app.route("/login", methods=["GET", "POST"])
def login():
    err = None
    if request.method == "POST":
        if (hmac.compare_digest(request.form.get("username", "").strip().lower().encode(), USERNAME.lower().encode())
                & hmac.compare_digest(request.form.get("password", "").encode(), PASSWORD.encode())):
            session.permanent = True
            session["ok"] = True
            nxt = request.args.get("next", "/")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else "/")
        err = "Kullanıcı adı veya şifre hatalı"
    return render_template("login.html", error=err)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# --------------------------------------------------------------- helpers
def task_order(task):
    return list(TASK_NAMES).index(task) if task in TASK_NAMES else 99


def skill_questions(skill):
    rows = db().execute("SELECT id, task FROM questions WHERE skill=?", (skill,)).fetchall()
    return sorted(rows, key=lambda r: (task_order(r["task"]), r["id"]))


def best_map():
    rows = db().execute("""SELECT question_id, MAX(CASE WHEN max_score>0 THEN score*1.0/max_score END) AS best,
                           COUNT(*) AS n FROM attempts GROUP BY question_id""").fetchall()
    return {r["question_id"]: (r["best"], r["n"]) for r in rows}


def streak_info():
    days = {r[0] for r in db().execute("SELECT DISTINCT date(created_at,'localtime') FROM attempts")}
    streak, d = 0, date.today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    while d.isoformat() in days:
        streak += 1
        d -= timedelta(days=1)
    today = db().execute("SELECT COUNT(*) FROM attempts WHERE date(created_at,'localtime')=date('now','localtime')").fetchone()[0]
    return streak, today, len(days)


def parse_blanks(text):
    segs, blanks, pos = [], [], 0
    for m in re.finditer(r"\{\{(\w+)\|(\w+)\}\}", text):
        if m.start() > pos:
            segs.append({"t": text[pos:m.start()]})
        segs.append({"b": {"prefix": m.group(1), "len": len(m.group(2))}})
        blanks.append((m.group(1), m.group(2)))
        pos = m.end()
    if pos < len(text):
        segs.append({"t": text[pos:]})
    return segs, blanks


def public_content(task, c):
    c = json.loads(json.dumps(c))
    if task == "fill_blanks":
        c["segments"], _ = parse_blanks(c.pop("text"))
    elif task in MCQ_TASKS:
        for q in c["questions"]:
            q.pop("answer", None)
            q.pop("explain", None)
    elif task == "build_sentence":
        for it in c["items"]:
            words = it.pop("sentence").split()
            random.shuffle(words)
            it["words"] = words
    elif task in ("email", "discussion"):
        c.pop("model", None)
    return c


def norm_words(s):
    return re.findall(r"[a-z0-9']+", s.lower())


def score_answer(task, c, ans):
    """-> (score, max, details)"""
    if task == "fill_blanks":
        _, blanks = parse_blanks(c["text"])
        ans = list(ans or []) + [""] * len(blanks)
        det, sc = [], 0
        for (pre, rest), a in zip(blanks, ans):
            ok = str(a).strip().lower() == rest.lower()
            det.append({"word": pre + rest, "given": pre + str(a).strip(), "ok": ok})
            sc += ok
        return sc, len(blanks), det
    if task in MCQ_TASKS:
        ans = (ans or []) + [None] * len(c["questions"])
        det, sc = [], 0
        for q, a in zip(c["questions"], ans):
            ok = a == q["answer"]
            sc += ok
            det.append({"ok": ok, "given": a, "correct": q["answer"], "explain": q.get("explain", "")})
        return sc, len(c["questions"]), det
    if task == "build_sentence":
        ans = (ans or []) + [[]] * len(c["items"])
        det, sc = [], 0
        for it, a in zip(c["items"], ans):
            ok = " ".join(a) == it["sentence"]
            sc += ok
            det.append({"ok": ok, "correct": it["sentence"], "given": " ".join(a)})
        return sc, len(c["items"]), det
    if task == "listen_repeat":
        tr = ans or []
        det, sc, have = [], 0.0, False
        for i, target in enumerate(c["sentences"]):
            t = (tr[i] if i < len(tr) else "") or ""
            if t.strip():
                have = True
            tw, gw = norm_words(target), norm_words(t)
            pool, hit = list(gw), 0
            for w in tw:
                if w in pool:
                    pool.remove(w)
                    hit += 1
            r = hit / len(tw) if tw else 0
            sc += r
            det.append({"target": target, "heard": t, "ratio": round(r, 2)})
        return (round(sc, 2) if have else None), len(c["sentences"]), det
    return None, None, {"model": c.get("model", "")}


def next_question(qid, skill):
    ids = [r["id"] for r in skill_questions(skill)]
    i = ids.index(qid)
    return ids[i + 1] if i + 1 < len(ids) else None


# ---------------------------------------------------------------- pages
@app.route("/")
def index():
    return redirect(url_for("home"))


@app.route("/home")
def home():
    bm = best_map()
    cards = []
    for key, s in SKILLS.items():
        qs = skill_questions(key)
        done = sum(1 for q in qs if q["id"] in bm)
        cards.append({"key": key, **s, "done": done, "total": len(qs), "pct": round(100 * done / len(qs)) if qs else 0})
    streak, today, days = streak_info()
    v = db().execute("SELECT COUNT(*) t, COALESCE(SUM(known),0) k FROM vocab LEFT JOIN vocab_progress ON word_id=id").fetchone()
    return render_template("home.html", cards=cards, streak=streak, today=today, days=days, vocab=v, page="home")


@app.route("/<skill>")
def skill_page(skill):
    if skill not in SKILLS:
        abort(404)
    s = SKILLS[skill]
    bm = best_map()
    qs = [{"id": q["id"], "n": i + 1, "task": q["task"], "best": bm.get(q["id"], (None, 0))[0],
           "done": q["id"] in bm} for i, q in enumerate(skill_questions(skill))]
    return render_template("skill.html", skill=skill, s=s, qs=qs, done=sum(q["done"] for q in qs), page=skill)


@app.route("/q/<int:qid>")
def player(qid):
    row = db().execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
    if not row:
        abort(404)
    c = json.loads(row["content"])
    skill = row["skill"]
    ids = [r["id"] for r in skill_questions(skill)]
    mock = request.args.get("mock") == "1"
    payload = {"id": qid, "skill": skill, "task": row["task"], "taskName": TASK_NAMES.get(row["task"], row["task"]),
               "content": public_content(row["task"], c), "mock": mock, "n": ids.index(qid) + 1, "total": len(ids),
               "next": (url_for("mock_next") if mock else
                        (url_for("player", qid=next_question(qid, skill)) if next_question(qid, skill) else None)),
               "back": url_for("mock_page") if mock else url_for("skill_page", skill=skill)}
    return render_template("player.html", q=payload, skill=skill, page=skill)


# ------------------------------------------------------------------ API
@app.post("/api/attempt")
def api_attempt():
    d = request.get_json(force=True)
    row = db().execute("SELECT * FROM questions WHERE id=?", (d.get("question_id"),)).fetchone()
    if not row:
        return jsonify(error="not found"), 404
    c = json.loads(row["content"])
    sc, mx, det = score_answer(row["task"], c, d.get("answer"))
    cur = db().execute("INSERT INTO attempts(question_id,score,max_score,answer,seconds) VALUES(?,?,?,?,?)",
                       (row["id"], sc, mx, json.dumps(d.get("answer"), ensure_ascii=False), int(d.get("seconds") or 0)))
    db().commit()
    aid = cur.lastrowid
    if d.get("mock") and session.get("mock"):
        m = session["mock"]
        m["attempts"].append(aid)
        session["mock"] = m
    return jsonify(attempt_id=aid, score=sc, max=mx, details=det)


@app.post("/api/attempt/<int:aid>/rating")
def api_rating(aid):
    r = max(0, min(5, int(request.get_json(force=True).get("rating", 0))))
    db().execute("UPDATE attempts SET score=?, max_score=5 WHERE id=?", (r, aid))
    db().commit()
    return jsonify(ok=True)


@app.post("/api/upload")
def api_upload():
    aid = int(request.form["attempt_id"])
    idx = int(request.form.get("index", 0))
    f = request.files["audio"]
    ext = ".mp4" if "mp4" in (f.mimetype or "") else ".webm"
    f.save(UPLOADS / f"{aid}_{idx}{ext}")
    return jsonify(ok=True)


@app.route("/uploads/<name>")
def uploads(name):
    return send_from_directory(UPLOADS, name)


@app.post("/api/vocab/<int:wid>")
def api_vocab(wid):
    known = 1 if request.get_json(force=True).get("known") else 0
    db().execute("""INSERT INTO vocab_progress(word_id,known) VALUES(?,?)
                    ON CONFLICT(word_id) DO UPDATE SET known=excluded.known, updated_at=CURRENT_TIMESTAMP""", (wid, known))
    db().commit()
    return jsonify(ok=True)


# ----------------------------------------------------------- vocabulary
@app.route("/vocabulary")
def vocab_page():
    rows = db().execute("""SELECT set_no, MIN(word) a, MAX(word) b, COUNT(*) n, COALESCE(SUM(known),0) k
                           FROM vocab LEFT JOIN vocab_progress ON word_id=id GROUP BY set_no ORDER BY set_no""").fetchall()
    return render_template("vocab.html", sets=rows, page="vocab")


@app.route("/vocabulary/<int:n>")
def vocab_set(n):
    rows = db().execute("""SELECT id, word, meaning, example, COALESCE(known,0) known FROM vocab
                           LEFT JOIN vocab_progress ON word_id=id WHERE set_no=? ORDER BY id""", (n,)).fetchall()
    if not rows:
        abort(404)
    allm = [r["meaning"] for r in db().execute("SELECT meaning FROM vocab")]
    return render_template("vocab_set.html", n=n, words=[dict(r) for r in rows], all_meanings=allm, page="vocab")


# --------------------------------------------------------- stats / log
@app.route("/stats")
def stats():
    out = {}
    for key in SKILLS:
        rows = db().execute("""SELECT a.created_at, a.score, a.max_score FROM attempts a JOIN questions q ON q.id=a.question_id
                               WHERE q.skill=? AND a.max_score>0 AND a.score IS NOT NULL ORDER BY a.id""", (key,)).fetchall()
        out[key] = [{"t": r["created_at"], "p": round(100 * r["score"] / r["max_score"])} for r in rows]
    daily = db().execute("""SELECT date(created_at,'localtime') d, COUNT(*) n, COALESCE(SUM(seconds),0) s FROM attempts
                            GROUP BY d ORDER BY d DESC LIMIT 14""").fetchall()
    return render_template("stats.html", data=out, daily=[dict(r) for r in daily], skills=SKILLS, page="stats")


@app.route("/activity")
def activity():
    rows = db().execute("""SELECT a.*, q.skill, q.task FROM attempts a JOIN questions q ON q.id=a.question_id
                           ORDER BY a.id DESC LIMIT 100""").fetchall()
    items = []
    for r in rows:
        files = sorted(p.name for p in UPLOADS.glob(f"{r['id']}_*"))
        ans = None
        if r["task"] in ("email", "discussion"):
            try:
                ans = json.loads(r["answer"]).get("text")
            except Exception:
                ans = None
        items.append({**dict(r), "task_name": TASK_NAMES.get(r["task"], r["task"]), "files": files, "text": ans})
    return render_template("activity.html", items=items, page="activity")


# ---------------------------------------------------------------- mock
@app.route("/mock")
def mock_page():
    return render_template("mock.html", page="mock", tasks=[(sk, t) for sk, s in SKILLS.items() for t, _ in s["tasks"]],
                           last=session.get("mock_result"))


@app.post("/mock/start")
def mock_start():
    ids = []
    for sk, s in SKILLS.items():
        for task, _ in s["tasks"]:
            r = db().execute("SELECT id FROM questions WHERE task=?", (task,)).fetchall()
            if r:
                ids.append(random.choice(r)["id"])
    session["mock"] = {"ids": ids, "i": 0, "attempts": []}
    return redirect(url_for("player", qid=ids[0], mock=1))


@app.route("/mock/next")
def mock_next():
    m = session.get("mock")
    if not m:
        return redirect(url_for("mock_page"))
    m["i"] += 1
    if m["i"] >= len(m["ids"]):
        return redirect(url_for("mock_result"))
    session["mock"] = m
    return redirect(url_for("player", qid=m["ids"][m["i"]], mock=1))


@app.route("/mock/result")
def mock_result():
    m = session.get("mock")
    if not m:
        return redirect(url_for("mock_page"))
    ph = ",".join("?" * len(m["attempts"])) or "NULL"
    rows = db().execute(f"""SELECT a.*, q.skill, q.task FROM attempts a JOIN questions q ON q.id=a.question_id
                            WHERE a.id IN ({ph}) ORDER BY a.id""", m["attempts"]).fetchall()
    per = {}
    for r in rows:
        if r["max_score"]:
            p = per.setdefault(r["skill"], [0, 0])
            p[0] += r["score"] or 0
            p[1] += r["max_score"]
    res = [{"skill": SKILLS[k]["title"], "pct": round(100 * a / b)} for k, (a, b) in per.items()]
    return render_template("mock_result.html", res=res, rows=[{**dict(r), "task_name": TASK_NAMES[r["task"]]} for r in rows], page="mock")


# --------------------------------------------------------------- admin
@app.route("/admin", methods=["GET", "POST"])
def admin():
    msg = None
    if request.method == "POST":
        try:
            items = json.loads(request.form["payload"])
            if isinstance(items, dict):
                items = [items]
            n = 0
            for it in items:
                if it["task"] not in TASK_SKILL or not isinstance(it["content"], dict):
                    raise ValueError(f"geçersiz görev türü: {it.get('task')}")
                db().execute("INSERT INTO questions(skill,task,content) VALUES(?,?,?)",
                             (TASK_SKILL[it["task"]], it["task"], json.dumps(it["content"], ensure_ascii=False)))
                n += 1
            db().commit()
            msg = f"{n} soru eklendi."
        except Exception as e:  # noqa
            msg = f"Hata: {e}"
    counts = db().execute("SELECT task, COUNT(*) n FROM questions GROUP BY task").fetchall()
    return render_template("admin.html", msg=msg, counts={r["task"]: r["n"] for r in counts}, names=TASK_NAMES, page="admin")


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5055)))
