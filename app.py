import hashlib
import hmac
import json
import os
import random
import re
import secrets
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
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
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS ai_cache(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS my_words(
  id INTEGER PRIMARY KEY, word TEXT NOT NULL UNIQUE COLLATE NOCASE, pos TEXT, meaning TEXT, context TEXT,
  question_id INTEGER, known INTEGER NOT NULL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS saved_sentences(
  id INTEGER PRIMARY KEY, question_id INTEGER, sentence TEXT NOT NULL, analysis TEXT, note TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP);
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
    # Eski örnek akademik metinler 4 soruluydu; yeni kurala (5 soru) göre güncelle
    from seed_data import QUESTIONS as _SEED
    seed_pass = {q["content"]["title"]: q["content"] for q in _SEED if q["task"] == "passage"}
    for rid, raw in con.execute("SELECT id, content FROM questions WHERE task='passage'").fetchall():
        c = json.loads(raw)
        s = seed_pass.get(c.get("title"))
        if s and c.get("text") == s["text"] and len(c.get("questions", [])) == 4:
            con.execute("UPDATE questions SET content=? WHERE id=?", (json.dumps(s, ensure_ascii=False), rid))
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
            q.pop("my_answer", None)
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
            det.append({"ok": ok, "given": a, "correct": q["answer"], "explain": q.get("explain", ""), "first": q.get("my_answer")})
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


# Her görev türünün kendi ekleme paneli ve kart düzeni
TASK_UI = {
    "fill_blanks": {"icon": "✏️", "add": "Yeni paragraf", "hint": "Paragraf yaz, kelimeleri seçip eksik harfli boşluğa çevir."},
    "daily_life": {"icon": "📰", "add": "Yeni metin", "paste": True, "hint": "Günlük hayattan kısa metin (duyuru, e-posta...) ve 2–3 soru."},
    "passage": {"icon": "📖", "add": "Yeni akademik metin", "paste": True, "hint": "Tam 5 soru, her soru 4 şıklı."},
    "choose_response": {"icon": "💬", "add": "Yeni cümle", "hint": "Tek cümle dinletilir, en uygun cevap seçilir."},
    "conversation": {"icon": "🗣️", "add": "Yeni konuşma", "hint": "Her satıra 'Konuşmacı: cümle' yaz, sonra sorular."},
    "announcement": {"icon": "📢", "add": "Yeni duyuru", "hint": "Kampüs duyurusu metni ve soruları."},
    "academic_talk": {"icon": "🎓", "add": "Yeni ders", "hint": "Kısa akademik ders metni ve soruları."},
    "build_sentence": {"icon": "🧩", "add": "Yeni set", "hint": "Her cümle için bağlam ve doğru cümle; kelimeler karışık gösterilir."},
    "email": {"icon": "✉️", "add": "Yeni e-posta görevi", "hint": "Durum, yönerge, kontrol listesi ve örnek cevap."},
    "discussion": {"icon": "👥", "add": "Yeni tartışma", "hint": "Profesör sorusu, öğrenci yanıtları ve örnek cevap."},
    "listen_repeat": {"icon": "🔁", "add": "Yeni set", "hint": "Her satır bir cümle; dinle, kaydet, tekrar et."},
    "interview": {"icon": "🎤", "add": "Yeni görüşme", "hint": "Her satır bir soru; her soruya süreli cevap."},
}


def _snip(t, n=80):
    t = " ".join(str(t).split())
    return t if len(t) <= n else t[:n].rstrip() + "…"


def _mins(c):
    return f"{round(c['time'] / 60)} dk" if c.get("time") else None


def question_meta(task, c):
    """Soru kartı için başlık + küçük etiketler (her görev türü kendi bilgisini gösterir)."""
    try:
        if task == "fill_blanks":
            _, bl = parse_blanks(c.get("text", ""))
            plain = re.sub(r"\{\{(\w+)\|(\w+)\}\}", lambda m: m.group(1) + m.group(2), c.get("text", ""))
            chips = [f"{len(bl)} boşluk", _mins(c)]
            return {"title": _snip(plain), "chips": [x for x in chips if x]}
        if task in ("daily_life", "passage"):
            chips = [f"{len(c.get('questions', []))} soru", f"{len(str(c.get('text', '')).split())} kelime", _mins(c)]
            return {"title": _snip(c.get("title") or c.get("text", "")), "chips": [x for x in chips if x]}
        if task in LISTENING_TASKS:
            a = c.get("audio")
            lines = a if isinstance(a, list) else None
            text = a if isinstance(a, str) else " ".join(x["t"] for x in (a or []))
            chips = []
            if lines:
                chips.append(f"{len(lines)} satır")
            chips += [f"{len(c.get('questions', []))} soru", f"{len(text.split())} kelime"]
            return {"title": _snip(text), "chips": chips}
        if task == "build_sentence":
            its = c.get("items", [])
            return {"title": _snip(its[0].get("sentence", "")) if its else "", "chips": [f"{len(its)} cümle", _mins(c)] if _mins(c) else [f"{len(its)} cümle"]}
        if task == "email":
            return {"title": _snip(c.get("scenario", "")), "chips": [x for x in [f"min {c.get('min_words', 0)} kelime", _mins(c)] if x]}
        if task == "discussion":
            return {"title": _snip(c.get("professor", "")), "chips": [x for x in [f"{len(c.get('students', []))} öğrenci yanıtı", f"min {c.get('min_words', 0)} kelime", _mins(c)] if x]}
        if task == "listen_repeat":
            ss = c.get("sentences", [])
            return {"title": _snip(ss[0]) if ss else "", "chips": [f"{len(ss)} cümle"]}
        if task == "interview":
            qs = c.get("questions", [])
            return {"title": _snip(qs[0]) if qs else "", "chips": [f"{len(qs)} soru", f"{c.get('time', 45)} sn/cevap"]}
    except Exception:
        pass
    return {"title": "(boş)", "chips": []}


@app.route("/<skill>")
def skill_page(skill):
    if skill not in SKILLS:
        abort(404)
    s = SKILLS[skill]
    bm = best_map()
    contents = {r["id"]: json.loads(r["content"]) for r in db().execute("SELECT id, content FROM questions WHERE skill=?", (skill,))}
    qs = []
    for i, q in enumerate(skill_questions(skill)):
        m = question_meta(q["task"], contents.get(q["id"], {}))
        qs.append({"id": q["id"], "n": i + 1, "task": q["task"], "best": bm.get(q["id"], (None, 0))[0],
                   "done": q["id"] in bm, "tries": bm.get(q["id"], (None, 0))[1], **m})
    tabs = [{"key": k, "name": n, "count": sum(1 for q in qs if q["task"] == k), **TASK_UI.get(k, {})} for k, n in s["tasks"]]
    return render_template("skill.html", skill=skill, s=s, qs=qs, tabs=tabs, done=sum(q["done"] for q in qs), page=skill)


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
    if request.args.get("review") == "1" and row["task"] in MCQ_TASKS:
        payload["review"] = [{"ok": None, "given": None, "correct": q["answer"], "explain": q.get("explain", ""),
                              "first": q.get("my_answer")} for q in c["questions"]]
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
    my = db().execute("SELECT COUNT(*) n, COALESCE(SUM(known),0) k FROM my_words").fetchone()
    return render_template("vocab.html", sets=rows, my=my, page="vocab")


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


# ------------------------------------------------------------ AI (Gemini)
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
BAD_MODEL = ("lite", "image", "tts", "live", "audio", "embedding", "robotics", "computer", "vision", "exp", "thinking", "learnlm")


class AIError(Exception):
    pass


def get_setting(k, default=None):
    r = db().execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
    return r["v"] if r else default


def set_setting(k, v):
    if not v:
        db().execute("DELETE FROM settings WHERE k=?", (k,))
    else:
        db().execute("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))
    db().commit()


def gemini_key():
    return os.environ.get("GEMINI_API_KEY") or get_setting("gemini_key")


def _http(url, key=None, body=None, timeout=30):
    headers = {"Content-Type": "application/json", "User-Agent": "toefl-prep"}
    if key:
        headers["x-goog-api-key"] = key
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers=headers, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        if e.code in (401, 403) or (e.code == 400 and "API key" in msg):
            raise AIError("Gemini API anahtarı geçersiz ya da yetkisiz. Ayarlar'dan kontrol et.")
        if e.code == 429:
            raise AIError("Gemini kotası doldu (çok sık istek). Biraz bekleyip tekrar dene.")
        if e.code == 404:
            raise AIError("not_found")
        raise AIError(f"Gemini hatası ({e.code}): {msg[:160]}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise AIError("Gemini'ye ulaşılamadı: " + str(getattr(e, "reason", e)))


def list_models(key):
    data = _http(GEMINI_BASE + "/models?pageSize=200", key)
    return [m["name"].split("/", 1)[-1] for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])]


def pick_model(models):
    cands = [m for m in models if "flash" in m and not any(b in m for b in BAD_MODEL)]
    if not cands:
        cands = [m for m in models if m.startswith("gemini")]
    if not cands:
        raise AIError("Anahtarınla kullanılabilir bir Gemini modeli bulunamadı.")
    cands.sort(reverse=True)                      # yeni sürüm adı önce
    cands.sort(key=lambda m: "preview" in m)      # kararlı modeller önce
    return cands[0]


def gemini_json(system, prompt):
    key = gemini_key()
    if not key:
        raise AIError("NO_KEY")
    model = get_setting("gemini_model")
    if not model:
        model = pick_model(list_models(key))
        set_setting("gemini_model", model)
    ck = hashlib.sha256(f"{model}|{system}|{prompt}".encode()).hexdigest()
    hit = db().execute("SELECT v FROM ai_cache WHERE k=?", (ck,)).fetchone()
    if hit:
        return json.loads(hit["v"])
    body = {"system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}
    try:
        data = _http(f"{GEMINI_BASE}/models/{model}:generateContent", key, body, timeout=45)
    except AIError as e:
        if str(e) == "not_found":
            raise AIError(f"'{model}' modeli bulunamadı. Ayarlar'dan başka bir model seç.")
        raise
    try:
        parts = data["candidates"][0]["content"]["parts"]
        txt = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    except (KeyError, IndexError, TypeError):
        raise AIError("Gemini boş yanıt döndürdü (içerik filtresine takılmış olabilir).")
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt)
    try:
        obj = json.loads(txt)
    except ValueError:
        raise AIError("Yanıt okunamadı, tekrar dene.")
    if not isinstance(obj, dict):
        raise AIError("Yanıt biçimi beklenmedik, tekrar dene.")
    db().execute("INSERT OR REPLACE INTO ai_cache(k,v) VALUES(?,?)", (ck, json.dumps(obj, ensure_ascii=False)))
    db().commit()
    return obj


WORD_SYS = ("You are an English tutor helping a Turkish student prepare for the TOEFL iBT. "
            "Reply ONLY with one JSON object, no extra text. Keep every field short.")
WORD_PROMPT = """Sentence: "{sentence}"
Target word: "{word}"
Explain the target word AS USED IN THIS SENTENCE. Return JSON with exactly these keys:
"lemma" (base form), "pos" (short part of speech, e.g. "verb"), "meaning_tr" (short Turkish meaning for this context),
"meaning_en" (simple English definition, B1 level), "note" (one short Turkish sentence of usage or TOEFL tip, or ""),
"synonyms" (array of up to 3 simple English synonyms)."""

SENT_SYS = ("You are an English tutor helping a Turkish student prepare for the TOEFL iBT. "
            "Reply ONLY with one JSON object, no extra text. Write explanations in Turkish, keep them concise.")
SENT_PROMPT = """Sentence from a TOEFL text: "{sentence}"
{context}Return JSON with exactly these keys:
"translation_tr" (natural Turkish translation), "simple_en" (the same meaning in simpler English),
"structure" (array of 2-4 short Turkish bullet points explaining the grammar: subject/verb, clauses, connectors, what refers to what),
"hard_words" (array of up to 5 objects {{"word": ..., "meaning_tr": ...}} for the difficult words),
"tip" (one short Turkish tip on how this kind of sentence is tested)."""


def dict_lookup(word):
    """Anahtarsız yedek: ücretsiz sözlük API'si (yalnızca İngilizce tanım)."""
    try:
        data = _http("https://api.dictionaryapi.dev/api/v2/entries/en/" + urllib.parse.quote(word.lower()), timeout=10)
        m = data[0]["meanings"][0]
        return {"lemma": word, "pos": m.get("partOfSpeech", ""), "meaning_tr": "",
                "meaning_en": m["definitions"][0]["definition"], "note": "", "synonyms": (m.get("synonyms") or [])[:3],
                "source": "dictionary"}
    except Exception:
        raise AIError("Bu kelime için sözlükte sonuç bulunamadı. Daha iyi sonuç için Ayarlar'dan Gemini anahtarı ekle.")


def clean_word(w):
    return re.sub(r"^['’-]+|['’-]+$", "", re.sub(r"[^A-Za-z'’-]", "", str(w)))[:40]


@app.post("/api/ai/word")
def api_ai_word():
    d = request.get_json(force=True)
    word, sent = clean_word(d.get("word", "")), " ".join(str(d.get("sentence", "")).split())[:600]
    if not word:
        return jsonify(error="Kelime okunamadı"), 400
    warn = None
    try:
        obj = gemini_json(WORD_SYS, WORD_PROMPT.format(sentence=sent or word, word=word))
        obj["source"] = "gemini"
    except AIError as e:
        warn = None if str(e) == "NO_KEY" else str(e)
        try:
            obj = dict_lookup(word)
        except AIError as e2:
            return jsonify(error=warn or str(e2), no_key=(str(e) == "NO_KEY")), 502
    obj["word"] = word
    if warn:
        obj["warning"] = warn
    return jsonify(obj)


@app.post("/api/ai/sentence")
def api_ai_sentence():
    d = request.get_json(force=True)
    sent = " ".join(str(d.get("sentence", "")).split())[:600]
    ctx = " ".join(str(d.get("context", "")).split())[:300]
    if len(sent.split()) < 3:
        return jsonify(error="Analiz için en az 3 kelimelik bir cümle seç."), 400
    try:
        obj = gemini_json(SENT_SYS, SENT_PROMPT.format(sentence=sent, context=(f'Topic/title: "{ctx}"\n' if ctx else "")))
    except AIError as e:
        if str(e) == "NO_KEY":
            return jsonify(error="Cümle analizi için Gemini API anahtarı gerekir.", no_key=True), 400
        return jsonify(error=str(e)), 502
    return jsonify(obj)


@app.post("/api/ai/test")
def api_ai_test():
    key = gemini_key()
    if not key:
        return jsonify(error="Henüz anahtar kaydedilmemiş."), 400
    try:
        models = list_models(key)
        cur = get_setting("gemini_model")
        if not cur or cur not in models:
            cur = pick_model(models)
            set_setting("gemini_model", cur)
        return jsonify(ok=True, model=cur, models=sorted(models))
    except AIError as e:
        return jsonify(error=str(e)), 502


@app.route("/settings", methods=["GET", "POST"])
def settings():
    msg = None
    if request.method == "POST":
        act = request.form.get("action")
        if act == "save_key":
            k = request.form.get("key", "").strip()
            if len(k) < 20 or " " in k:
                msg = "Anahtar geçersiz görünüyor."
            else:
                set_setting("gemini_key", k)
                set_setting("gemini_model", "")  # yeni anahtarla modeli yeniden seç
                msg = "Anahtar kaydedildi. Aşağıdan bağlantıyı test et."
        elif act == "delete_key":
            set_setting("gemini_key", "")
            set_setting("gemini_model", "")
            msg = "Anahtar silindi."
        elif act == "save_model":
            set_setting("gemini_model", request.form.get("model", "").strip())
            msg = "Model kaydedildi."
    k = gemini_key()
    return render_template("settings.html", msg=msg, has_key=bool(k), from_env=bool(os.environ.get("GEMINI_API_KEY")),
                           tail=(k[-4:] if k else ""), model=get_setting("gemini_model") or "", page="settings")


# ------------------------------------------------------ my words / notebook
@app.get("/api/words")
def api_words():
    return jsonify([dict(r) for r in db().execute("SELECT * FROM my_words ORDER BY id DESC")])


@app.post("/api/words")
def api_words_add():
    d = request.get_json(force=True)
    w = clean_word(d.get("word", ""))
    if not w:
        return jsonify(error="Kelime boş"), 400
    meaning = " — ".join(x for x in [str(d.get("meaning_tr", "")).strip(), str(d.get("meaning_en", "")).strip()] if x)
    db().execute("""INSERT INTO my_words(word,pos,meaning,context,question_id) VALUES(?,?,?,?,?)
                    ON CONFLICT(word) DO UPDATE SET meaning=excluded.meaning, context=excluded.context,
                    question_id=excluded.question_id""",
                 (w.lower(), str(d.get("pos", ""))[:30], meaning[:400] or "(anlam eklenmedi)",
                  " ".join(str(d.get("context", "")).split())[:500], d.get("question_id")))
    db().commit()
    return jsonify(ok=True)


@app.delete("/api/words/<int:wid>")
def api_words_del(wid):
    db().execute("DELETE FROM my_words WHERE id=?", (wid,))
    db().commit()
    return jsonify(ok=True)


@app.post("/api/myvocab/<int:wid>")
def api_myvocab(wid):
    db().execute("UPDATE my_words SET known=? WHERE id=?", (1 if request.get_json(force=True).get("known") else 0, wid))
    db().commit()
    return jsonify(ok=True)


@app.post("/api/sentences")
def api_sentences_add():
    d = request.get_json(force=True)
    s = " ".join(str(d.get("sentence", "")).split())[:600]
    if not s:
        return jsonify(error="Cümle boş"), 400
    db().execute("INSERT INTO saved_sentences(question_id,sentence,analysis,note) VALUES(?,?,?,?)",
                 (d.get("question_id"), s, json.dumps(d.get("analysis") or {}, ensure_ascii=False), str(d.get("note", ""))[:500]))
    db().commit()
    return jsonify(ok=True)


@app.delete("/api/sentences/<int:sid>")
def api_sentences_del(sid):
    db().execute("DELETE FROM saved_sentences WHERE id=?", (sid,))
    db().commit()
    return jsonify(ok=True)


@app.route("/notebook")
def notebook():
    words = [dict(r) for r in db().execute("SELECT * FROM my_words ORDER BY id DESC")]
    sents = []
    for r in db().execute("SELECT * FROM saved_sentences ORDER BY id DESC"):
        x = dict(r)
        try:
            x["analysis"] = json.loads(x["analysis"] or "{}")
        except ValueError:
            x["analysis"] = {}
        sents.append(x)
    return render_template("notebook.html", words=words, sents=sents, page="notebook")


@app.route("/vocabulary/my")
def vocab_my():
    rows = db().execute("SELECT id, word, meaning, context AS example, known FROM my_words ORDER BY id DESC").fetchall()
    allm = [r["meaning"] for r in db().execute("SELECT meaning FROM vocab")] + [r["meaning"] for r in rows]
    return render_template("vocab_set.html", n="my", title="⭐ Benim Kelimelerim", api="/api/myvocab/",
                           words=[dict(r) for r in rows], all_meanings=allm, page="vocab")


# --------------------------------------------------------------- admin
LISTENING_TASKS = {"choose_response", "conversation", "announcement", "academic_talk"}


def _int(v, default=0):
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return default


def validate_content(task, c):
    """Soru içeriğini doğrular ve temizlenmiş halini döndürür; hata varsa ValueError."""
    if task not in TASK_SKILL:
        raise ValueError("Geçersiz görev türü")
    if not isinstance(c, dict):
        raise ValueError("İçerik geçersiz")

    def need(cond, msg):
        if not cond:
            raise ValueError(msg)

    for k in ("time", "min_words"):
        if k in c:
            c[k] = _int(c[k])
    if task == "fill_blanks":
        _, bl = parse_blanks(c.get("text", ""))
        need(bl, "Metinde en az bir boşluk olmalı: {{başlangıç|eksik kısım}}")
    elif task in MCQ_TASKS:
        qs = c.get("questions")
        need(isinstance(qs, list) and qs, "En az bir soru ekle")
        if task == "passage":  # Read an Academic Passage: sabit 5 soru, her biri 4 şıklı
            need(len(qs) == 5, f"Akademik metinde tam 5 soru olmalı (şu an {len(qs)})")
            for i, q in enumerate(qs, 1):
                need(isinstance(q.get("options"), list) and len(q["options"]) == 4,
                     f"{i}. soruda tam 4 şık olmalı")
        for i, q in enumerate(qs, 1):
            need(str(q.get("q", "")).strip(), f"{i}. sorunun metni boş")
            opts = q.get("options")
            need(isinstance(opts, list) and len(opts) >= 2 and all(str(o).strip() for o in opts),
                 f"{i}. soruda en az 2 dolu şık olmalı")
            need(isinstance(q.get("answer"), int) and 0 <= q["answer"] < len(opts), f"{i}. soruda doğru şık seçilmeli")
        if task in LISTENING_TASKS:
            need(c.get("audio"), "Dinleme metni boş")
        else:
            need(str(c.get("text", "")).strip(), "Okuma metni boş")
    elif task == "build_sentence":
        its = c.get("items")
        need(isinstance(its, list) and its, "En az bir cümle ekle")
        for i, it in enumerate(its, 1):
            need(len(str(it.get("sentence", "")).split()) >= 2, f"{i}. cümle en az 2 kelime olmalı")
    elif task == "email":
        need(str(c.get("scenario", "")).strip() and str(c.get("instructions", "")).strip(), "Durum ve yönerge boş olamaz")
    elif task == "discussion":
        need(str(c.get("professor", "")).strip(), "Profesör sorusu boş olamaz")
    elif task == "listen_repeat":
        need(isinstance(c.get("sentences"), list) and c["sentences"], "En az bir cümle ekle")
    elif task == "interview":
        need(isinstance(c.get("questions"), list) and c["questions"], "En az bir soru ekle")
    return c


def preview_text(task, c):
    try:
        if task == "fill_blanks":
            return re.sub(r"\{\{(\w+)\|(\w+)\}\}", lambda m: m.group(1) + m.group(2), c["text"])[:90]
        if task in MCQ_TASKS:
            a = c.get("audio")
            a = a if isinstance(a, str) else (a[0]["t"] if a else "")
            return (c.get("title") or c.get("text") or a or c["questions"][0]["q"])[:90]
        if task == "build_sentence":
            return c["items"][0]["sentence"][:90]
        if task == "email":
            return c["scenario"][:90]
        if task == "discussion":
            return c["professor"][:90]
        if task == "listen_repeat":
            return c["sentences"][0][:90]
        if task == "interview":
            return c["questions"][0][:90]
    except Exception:
        pass
    return "(boş)"


@app.route("/admin")
def admin():
    bm = best_map()
    groups = []
    for key, s in SKILLS.items():
        rows = []
        for q in skill_questions(key):
            r = db().execute("SELECT content FROM questions WHERE id=?", (q["id"],)).fetchone()
            rows.append({"id": q["id"], "task": q["task"], "task_name": TASK_NAMES[q["task"]],
                         "preview": preview_text(q["task"], json.loads(r["content"])), "n": bm.get(q["id"], (None, 0))[1]})
        groups.append({"key": key, "title": s["title"], "tasks": s["tasks"], "rows": rows})
    return render_template("admin.html", groups=groups, page="admin")


@app.route("/admin/import/reading")
def admin_import_reading():
    task = request.args.get("task", "passage")
    if task not in ("passage", "daily_life"):
        abort(404)
    return render_template("admin_import_reading.html", task=task, task_name=TASK_NAMES[task],
                           back=url_for("skill_page", skill=TASK_SKILL[task], tab=task), page=TASK_SKILL[task])


@app.route("/admin/new/<task>")
def admin_new(task):
    if task not in TASK_SKILL:
        abort(404)
    return render_template("admin_edit.html", task=task, task_name=TASK_NAMES[task], qid=None, init=None,
                           back=url_for("skill_page", skill=TASK_SKILL[task], tab=task), page=TASK_SKILL[task])


@app.route("/admin/edit/<int:qid>")
def admin_edit(qid):
    row = db().execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
    if not row:
        abort(404)
    return render_template("admin_edit.html", task=row["task"], task_name=TASK_NAMES[row["task"]], qid=qid,
                           init=json.loads(row["content"]), back=url_for("skill_page", skill=row["skill"], tab=row["task"]),
                           page=row["skill"])


@app.post("/api/admin/q")
def api_admin_create():
    d = request.get_json(force=True)
    try:
        c = validate_content(d.get("task"), d.get("content"))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    cur = db().execute("INSERT INTO questions(skill,task,content) VALUES(?,?,?)",
                       (TASK_SKILL[d["task"]], d["task"], json.dumps(c, ensure_ascii=False)))
    db().commit()
    return jsonify(id=cur.lastrowid)


@app.put("/api/admin/q/<int:qid>")
def api_admin_update(qid):
    row = db().execute("SELECT task FROM questions WHERE id=?", (qid,)).fetchone()
    if not row:
        return jsonify(error="bulunamadı"), 404
    try:
        c = validate_content(row["task"], request.get_json(force=True).get("content"))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    db().execute("UPDATE questions SET content=? WHERE id=?", (json.dumps(c, ensure_ascii=False), qid))
    db().commit()
    return jsonify(ok=True)


@app.delete("/api/admin/q/<int:qid>")
def api_admin_delete(qid):
    ids = [r["id"] for r in db().execute("SELECT id FROM attempts WHERE question_id=?", (qid,))]
    for aid in ids:
        for f in UPLOADS.glob(f"{aid}_*"):
            f.unlink(missing_ok=True)
    db().execute("DELETE FROM attempts WHERE question_id=?", (qid,))
    db().execute("DELETE FROM questions WHERE id=?", (qid,))
    db().commit()
    return jsonify(ok=True)


@app.route("/admin/import", methods=["GET", "POST"])
def admin_import():
    msg = None
    if request.method == "POST":
        try:
            items = json.loads(request.form["payload"])
            if isinstance(items, dict):
                items = [items]
            clean = [(it["task"], validate_content(it["task"], it["content"])) for it in items]
            for task, c in clean:
                db().execute("INSERT INTO questions(skill,task,content) VALUES(?,?,?)",
                             (TASK_SKILL[task], task, json.dumps(c, ensure_ascii=False)))
            db().commit()
            msg = f"{len(clean)} soru eklendi."
        except Exception as e:  # noqa
            msg = f"Hata: {e}"
    return render_template("admin_import.html", msg=msg, page="admin")


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5055)))
