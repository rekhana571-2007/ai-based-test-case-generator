import PyPDF2
from docx import Document
import os, sqlite3
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_session import Session
from werkzeug.security import generate_password_hash, check_password_hash
import PyPDF2
import requests
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    from config import API_KEY, SECRET_KEY, DATABASE
except ImportError:
    API_KEY = os.getenv("OPENAI_API_KEY", "")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
    DATABASE = os.getenv("DATABASE", "project.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

def get_db():
    c = sqlite3.connect(DATABASE)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    c = get_db()
    cur = c.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, first_name TEXT, last_name TEXT,
        email TEXT UNIQUE, phone TEXT, password TEXT, age TEXT,
        gender TEXT, address TEXT, is_admin INTEGER DEFAULT 0)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS uploads(
        id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, filename TEXT,
        extracted_text TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS test_cases(
        id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, title TEXT,
        content TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    cols={r["name"] for r in cur.execute("PRAGMA table_info(users)").fetchall()}
    for n,d in {"age":"TEXT","gender":"TEXT","address":"TEXT","is_admin":"INTEGER DEFAULT 0","fullname":"TEXT","college":"TEXT","department":"TEXT","year":"TEXT"}.items():
        if n not in cols: cur.execute(f"ALTER TABLE users ADD COLUMN {n} {d}")
    cols={r["name"] for r in cur.execute("PRAGMA table_info(uploads)").fetchall()}
    if "created_at" not in cols:
        cur.execute("ALTER TABLE uploads ADD COLUMN created_at TIMESTAMP")
        cur.execute("UPDATE uploads SET created_at=CURRENT_TIMESTAMP WHERE created_at IS NULL")
    cols={r["name"] for r in cur.execute("PRAGMA table_info(test_cases)").fetchall()}
    for n,d in {"title":"TEXT","content":"TEXT","created_at":"TIMESTAMP","updated_at":"TIMESTAMP","statuses":"TEXT"}.items():
        if n not in cols: cur.execute(f"ALTER TABLE test_cases ADD COLUMN {n} {d}")
    c.commit(); c.close()

init_db()

def login_required(f):
    @wraps(f)
    def w(*a,**k):
        if "user_id" not in session: return redirect(url_for("login"))
        return f(*a,**k)
    return w

@app.route("/")
def home(): return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method=="POST":
        fn=request.form.get("first_name","").strip()
        ln=request.form.get("last_name","").strip()
        email=request.form.get("email","").strip().lower()
        phone=request.form.get("phone","").strip()
        pw=request.form.get("password","")
        cpw=request.form.get("confirm_password","")
        errors=[]
        if not fn: errors.append("First name is required.")
        if not ln: errors.append("Last name is required.")
        if not email: errors.append("Email is required.")
        if not phone: errors.append("Phone number is required.")
        if len(pw)<8: errors.append("Password must contain at least 8 characters.")
        if pw!=cpw: errors.append("Passwords do not match.")
        if errors: return render_template("register.html",errors=errors)
        c=get_db()
        try:
            if c.execute("SELECT id FROM users WHERE email=?",(email,)).fetchone():
                return render_template("register.html",errors=["Email already exists."])
            c.execute("INSERT INTO users(first_name,last_name,email,phone,password) VALUES(?,?,?,?,?)",
                      (fn,ln,email,phone,generate_password_hash(pw)))
            c.commit()
        except Exception as e:
            c.rollback()
            return render_template("register.html",errors=[f"Registration Error: {e}"])
        finally: c.close()
        flash("Account created successfully. Please login.","success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower()
        pw=request.form.get("password","")
        c=get_db(); u=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone(); c.close()
        if u and check_password_hash(u["password"],pw):
            session["user_id"]=u["id"]; session["name"]=u["first_name"]; session["email"]=u["email"]
            return redirect(url_for("dashboard"))
        flash("Invalid Email or Password","danger")
    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    c=get_db()
    total_uploads=c.execute("SELECT COUNT(*) FROM uploads WHERE email=?",(session["email"],)).fetchone()[0]
    total_testcases=c.execute("SELECT COUNT(*) FROM test_cases WHERE email=?",(session["email"],)).fetchone()[0]
    uploads=c.execute("SELECT filename,created_at FROM uploads WHERE email=? ORDER BY id DESC LIMIT 5",(session["email"],)).fetchall()
    c.close()
    return render_template("dashboard.html",name=session["name"],email=session["email"],
                           total_uploads=total_uploads,total_testcases=total_testcases,uploads=uploads)

# ============================================================
# PROFILE
# ============================================================

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():

    conn = get_db()

    if request.method == "POST":

        fullname = request.form.get("fullname", "").strip()
        college = request.form.get("college", "").strip()
        department = request.form.get("department", "").strip()
        year = request.form.get("year", "").strip()
        phone = request.form.get("phone", "").strip()

        errors = []

        if not fullname:
            errors.append("Full Name is required.")

        if not college:
            errors.append("College/University is required.")

        if not department:
            errors.append("Department is required.")

        if not year:
            errors.append("Year/Semester is required.")

        if not phone:
            errors.append("Phone Number is required.")

        if errors:
            conn.close()
            return render_template(
                "profile.html",
                errors=errors,
                user=None
            )

        try:

            conn.execute("""
                UPDATE users
                SET fullname=?,
                    college=?,
                    department=?,
                    year=?,
                    phone=?
                WHERE id=?
            """, (
                fullname,
                college,
                department,
                year,
                phone,
                session["user_id"]
            ))

            conn.commit()

            # Update session name also
            session["name"] = fullname

            conn.close()

            flash("Profile Updated Successfully!", "success")

            return redirect(url_for("dashboard"))

        except Exception as e:

            print("PROFILE UPDATE ERROR:", e)

            conn.close()

            return render_template(
                "profile.html",
                errors=[f"Profile Update Error: {e}"],
                user=None
            )

    # GET request
    user = conn.execute("""
        SELECT *
        FROM users
        WHERE id=?
    """, (session["user_id"],)).fetchone()

    conn.close()

    return render_template(
        "profile.html",
        user=user
    )


@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():

    if request.method == "POST":

        if "file" not in request.files:
            flash("Please select a file.", "danger")
            return redirect(url_for("upload"))

        file = request.files["file"]

        if file.filename == "":
            flash("Please select a file.", "danger")
            return redirect(url_for("upload"))

        text = ""

        filename = file.filename.lower()

        # PDF
        if filename.endswith(".pdf"):

            reader = PyPDF2.PdfReader(file)

            for page in reader.pages:
                page_text = page.extract_text()

                if page_text:
                    text += page_text + "\n"

        # TXT
        elif filename.endswith(".txt"):

            text = file.read().decode("utf-8")

        # DOCX
        elif filename.endswith(".docx"):

            from docx import Document

            document = Document(file)

            for paragraph in document.paragraphs:
                text += paragraph.text + "\n"

        else:
            flash(
                "Only PDF, DOCX and TXT files are allowed.",
                "danger"
            )
            return redirect(url_for("upload"))

        if not text.strip():
            flash(
                "Could not extract text from the uploaded file.",
                "danger"
            )
            return redirect(url_for("upload"))

        # Save upload history
        conn = get_db()

        conn.execute("""
            INSERT INTO uploads
            (email, filename, extracted_text)
            VALUES (?, ?, ?)
        """, (
            session["email"],
            file.filename,
            text
        ))

        conn.commit()
        conn.close()

        # Store extracted requirement temporarily
        session["uploaded_text"] = text
        session["uploaded_filename"] = file.filename

        # Show success page FIRST
        return render_template(
            "upload_success.html",
            filename=file.filename
        )

    c = get_db()
    rows = c.execute("SELECT filename, extracted_text, created_at FROM uploads WHERE email=? ORDER BY id DESC",
                     (session["email"],)).fetchall()
    c.close()
    files = [{"name": r["filename"], "size": f"{len(r['extracted_text'] or '')} chars",
              "uploaded_at": str(r["created_at"])[:16]} for r in rows]
    return render_template("upload.html", files=files)
@app.route("/requirement")
@login_required
def requirement():

    text = session.get("uploaded_text", "")

    if not text:
        flash("Please upload a requirement file first.", "danger")
        return redirect(url_for("upload"))

    return render_template(
        "text.html",
        text=text
    )
# ============================================================
# AI GENERATION (Ollama)
# ============================================================
import json

OLLAMA_URL = "http://localhost:11434/api/chat"
# Speed knobs: fewer test cases / fewer tokens = faster. Change here or set env vars.
GEN_CASES = os.getenv("GEN_CASES", "8 to 12")
GEN_MAX_CASES = os.getenv("GEN_MAX_CASES", "12")
GEN_MAX_TOKENS = int(os.getenv("GEN_MAX_TOKENS", "1800"))
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:1.7b")   # change here, or set env var OLLAMA_MODEL

CASE_SCHEMA = {
    "type": "object",
    "properties": {"test_cases": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "test_id": {"type": "string"},
            "test_scenario": {"type": "string"},
            "test_steps": {"type": "array", "items": {"type": "string"}},
            "expected_result": {"type": "string"},
            "priority": {"type": "string", "enum": ["High", "Medium", "Low"]},
        },
        "required": ["test_id", "test_scenario", "test_steps", "expected_result", "priority"],
    }}},
    "required": ["test_cases"],
}

RULES = """Write professional software test cases for the requirement below.

RULES:
- Every field of every test case MUST contain real content. Never leave a field empty.
- Write @CASES@ test cases IN TOTAL (never more than @MAX@). Cover every numbered requirement section
  at least once, mixing positive (valid input) and negative (invalid input / error) cases.
- Keep every test step short: one line each, 3 to 5 steps per test case.
- Change only ONE thing in each negative test; every other input must be valid.
- Valid passwords must have 8+ characters with upper case, lower case and a digit (e.g. SecurePass123).
- For a "missing required field" test, the steps must say the exact field is left EMPTY (e.g. "Leave email empty").
- Include a duplicate-email registration test and a password reset test if the requirement mentions them.
- Use specific details from the requirement (field names, messages, pages). No generic filler.
- Test IDs run TC001, TC002, TC003, ...
- Priority is High, Medium or Low.
- No introduction, no conclusion, no reasoning."""
RULES = RULES.replace("@CASES@", GEN_CASES).replace("@MAX@", GEN_MAX_CASES)

EXAMPLE = """Output format (this is only an example of STYLE - write about the requirement, do not copy it):

Test ID: TC001
Test Scenario: Login with a valid email and password
Test Steps:
1. Open the login page
2. Enter a registered email and the correct password
3. Click the Login button
Expected Result: The user is redirected to the dashboard
Priority: High
"""

def _ollama(prompt, fmt=None):
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": "You write complete, detailed software test cases. You never leave fields blank."},
            {"role": "user", "content": "/no_think\n" + prompt},
        ],
        "stream": False, "think": False,
        "options": {"temperature": 0.2, "num_predict": GEN_MAX_TOKENS},
        "keep_alive": "30m",
    }
    if fmt:
        payload["format"] = fmt
    import time
    t0 = time.time()
    print(f"[generate] sending to Ollama model={OLLAMA_MODEL} json_mode={bool(fmt)} ...", flush=True)
    r = requests.post(OLLAMA_URL, json=payload, timeout=300)
    if r.status_code != 200:
        print(f"[generate] Ollama returned {r.status_code}: {r.text[:200]}", flush=True)
        raise RuntimeError(f"Ollama Error: {r.text}")
    data = r.json()
    secs = time.time() - t0
    toks = data.get("eval_count")
    speed = f"{toks / secs:.1f} tokens/sec" if toks else "?"
    print(f"[generate] finished in {secs:.0f}s, tokens={toks}, speed={speed}", flush=True)
    out = data.get("message", {}).get("content", "").strip()
    return re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()

def _json_to_text(raw):
    data = json.loads(raw)
    items = data.get("test_cases", []) if isinstance(data, dict) else data
    blocks = []
    for i, t in enumerate(items, 1):
        steps = t.get("test_steps") or []
        if isinstance(steps, str):
            steps = [steps]
        steps = "\n".join(f"{n}. {str(x).lstrip('0123456789. ')}" for n, x in enumerate(steps, 1))
        blocks.append(f"Test ID: {t.get('test_id') or f'TC{i:03d}'}\n"
                      f"Test Scenario: {t.get('test_scenario', '')}\n"
                      f"Test Steps:\n{steps}\n"
                      f"Expected Result: {t.get('expected_result', '')}\n"
                      f"Priority: {t.get('priority', 'Medium')}")
    return "\n\n".join(blocks)

def _is_complete(result):
    cases = parse_cases(result)
    if not cases:
        return False
    good = sum(1 for c in cases if c["steps"] and c["expected"] and c["title"] != c["id"])
    return good > 0 and good >= int(len(cases) * 0.8)

# ---------- FAST MODE: rule-based NLP (instant, no LLM) ----------
GEN_MODE = os.getenv("GEN_MODE", "fast")   # "fast" = instant rule-based NLP, "llm" = Ollama only

_VERBS = {"allow": "allows", "display": "displays", "validate": "validates", "prevent": "prevents",
          "generate": "generates", "extract": "extracts", "provide": "provides", "store": "stores",
          "show": "shows", "send": "sends", "verify": "verifies", "create": "creates",
          "update": "updates", "save": "saves", "redirect": "redirects", "support": "supports"}

# (keyword in section title, valid steps, invalid steps, expected result for the invalid case)
_FEATURES = [
    ("reset", ["Open the Forgot Password page", "Enter the registered email address",
               "Enter the correct verification code", "Enter and confirm a new valid password", "Click Reset Password"],
     ["Open the Forgot Password page", "Enter the registered email address",
      "Enter an incorrect verification code (all other inputs valid)", "Click Verify Code"],
     "An error message is displayed and the password is not changed."),
    ("regist", ["Open the Registration page", "Enter first name, last name, email, phone number",
                "Enter a valid password (8+ characters) and the same confirm password", "Click Create Account"],
     ["Open the Registration page", "Leave the Email field empty (all other fields valid)", "Click Create Account"],
     "Registration fails and a required-field error is displayed."),
    ("login", ["Open the Login page", "Enter a registered email and the correct password", "Click Login"],
     ["Open the Login page", "Enter a registered email and a wrong password", "Click Login"],
     "Error message \"Invalid Email or Password\" is displayed."),
    ("profile", ["Log in to the application", "Open the Profile page", "Update full name, college, department, year and phone",
                 "Click Save Profile"],
     ["Log in to the application", "Open the Profile page", "Clear the Full Name field (other fields valid)", "Click Save Profile"],
     "A validation error is displayed and the profile is not updated."),
    ("upload", ["Log in to the application", "Open the Upload Requirement page", "Select a valid PDF file", "Click Upload"],
     ["Log in to the application", "Open the Upload Requirement page", "Select an empty or unreadable file", "Click Upload"],
     "An error message is displayed and no text is extracted."),
    ("generat", ["Log in and upload a requirement document", "Open the Generate Test Cases page",
                 "Review the extracted requirement text", "Click Generate Test Cases"],
     ["Log in and open the Generate Test Cases page", "Clear the requirement text box", "Click Generate Test Cases"],
     "An error is displayed and no test cases are generated."),
    ("dashboard", ["Log in to the application", "Open the Dashboard"],
     ["Open the Dashboard URL without logging in"],
     "The user is redirected to the Login page."),
]

def _cut(t, n):
    t = " ".join((t or "").split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:") + "..."

def _expected_from(sentence):
    m = re.search(r"\b(?:shall|should|must|will)\s+(\w+)\s*(.*)$", sentence.strip().rstrip("."), re.I)
    if not m:
        return "The requirement is satisfied: " + _cut(sentence, 200)
    verb = _VERBS.get(m.group(1).lower(), m.group(1).lower() + "s")
    return _cut(f"The system {verb} {m.group(2)}", 230).rstrip(".") + "."

def _sections(text):
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    lines = [l for l in lines if not re.match(r"(?i)^(sample\s+)?acceptance criteria|^id\s+requirement|^ac-\d+", l)]
    secs, cur = [], None
    for l in lines:
        m = re.match(r"^(\d+)[.)]\s+(.{3,60})$", l)
        if m and not re.search(r"[.!?]$", m.group(2)):
            cur = {"title": m.group(2).strip(), "body": []}
            secs.append(cur)
        elif cur:
            cur["body"].append(l)
    return secs

def fast_generate(text):
    secs = _sections(text) or [{"title": "Requirement", "body": [text or ""]}]
    out = []
    for sec in secs:
        title, low = sec["title"], sec["title"].lower()
        sents = re.split(r"(?<=[.!?])\s+", " ".join(sec["body"]))
        reqs = [x for x in sents if re.search(r"\b(shall|should|must)\b", x, re.I)] or [x for x in sents if x][:2]
        if not reqs:
            continue
        feat = next((f for f in _FEATURES if f[0] in low), None)
        pos = feat[1] if feat else [f"Open the {title} feature", "Enter valid input in all required fields", "Submit the request"]
        neg = feat[2] if feat else [f"Open the {title} feature", "Leave a required field empty", "Submit the request"]
        neg_exp = feat[3] if feat else "A validation error is displayed and the action is not completed."
        out.append((f"{title} with valid input", pos, _expected_from(reqs[0]), "High"))
        out.append((f"{title} with invalid or missing input", neg, neg_exp, "High"))
        # one extra case from a "prevent ..." clause, else from the next requirement sentence
        extra = None
        for sentence in reqs:
            m = re.search(r"\bprevent\s+(.*?)(?:[.;]|$)", sentence, re.I)
            if m:
                extra = (f"Verify the system prevents {_cut(m.group(1), 80)}", pos[:-1] + ["Repeat the action with data that already exists"],
                         "The request is rejected and an error message is displayed.", "High")
                break
        if not extra and len(reqs) > 1:
            clause = re.sub(r"(?i)^.*?\b(shall|should|must)\s+", "", reqs[1])
            clause = clause[:1].upper() + clause[1:]
            extra = (f"{title}: {_cut(clause, 70)}", pos, _expected_from(reqs[1]), "Medium")
        if extra:
            out.append(extra)
    return "\n\n".join(
        f"Test ID: TC{i:03d}\nTest Scenario: {sc}\nTest Steps:\n" + "\n".join(f"{n}. {x}" for n, x in enumerate(st, 1)) +
        f"\nExpected Result: {ex}\nPriority: {pr}" for i, (sc, st, ex, pr) in enumerate(out, 1))

def _llm_generate(text):
    """Ollama: structured JSON first, then plain text fallback. Returns text or None."""
    base = f"{RULES}\n\nRequirement:\n{text}\n"
    try:
        candidate = _json_to_text(_ollama(base + "\nReturn JSON with a 'test_cases' array.", fmt=CASE_SCHEMA))
        if _is_complete(candidate):
            return candidate
    except (ValueError, KeyError, TypeError, AttributeError, RuntimeError):
        pass   # older Ollama / bad JSON -> plain text
    candidate = _ollama(f"{EXAMPLE}\n{base}")
    return candidate if _is_complete(candidate) else None

@app.route("/generate", methods=["POST"])
@login_required
def generate():
    text = request.form.get("text", "").strip()
    if not text:
        flash("Requirement text is empty.", "danger")
        return redirect(url_for("upload"))

    result = None
    if GEN_MODE == "fast":                      # instant, rule-based NLP
        candidate = fast_generate(text)
        if _is_complete(candidate):
            result = candidate
    if not result:                              # LLM mode (or fast mode found nothing)
        try:
            result = _llm_generate(text)
        except requests.exceptions.ConnectionError:
            flash("Ollama is not running. Please start Ollama and try again.", "danger")
            return redirect(url_for("requirement"))
        except requests.exceptions.Timeout:
            flash("Ollama request timed out. Please try again.", "danger")
            return redirect(url_for("requirement"))
        except Exception as e:
            flash(f"Ollama Error: {e}", "danger")
            return redirect(url_for("requirement"))
    if not result:
        flash("The AI returned incomplete test cases. Please click Generate again.", "danger")
        return redirect(url_for("requirement"))

    try:
        c = get_db()
        cur = c.execute(
            """INSERT INTO test_cases (email, title, content, created_at, updated_at)
               VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
            (session["email"], "Generated Test Cases", result))
        case_id = cur.lastrowid
        c.commit(); c.close()
    except Exception as e:
        return f"Database Error: {e}", 500

    return render_template("result.html", result=result, case_id=case_id, cases=parse_cases(result))

@app.route("/test-cases")
@login_required
def test_cases():
    c=get_db(); cases=c.execute("SELECT * FROM test_cases WHERE email=? ORDER BY id DESC",(session["email"],)).fetchall(); c.close()
    return render_template("manage.html",cases=cases)

# ============================================================
# TEST CASE HELPERS  (parse AI output: Test ID / Scenario / Steps / Expected / Priority)
# ============================================================
import io, re
from xml.sax.saxutils import escape as xml_escape
from flask import abort, send_file

_LABEL = re.compile(
    r"^[ \t>*#\-\d.)]*\**\s*(Test\s*ID|Test\s*Scenario|Test\s*Steps|Expected\s*Results?|Priority)\s*\**\s*:\s*\**",
    re.I | re.M)

def _clean(v):
    v = re.sub(r"[*`]+", "", v or "")
    v = re.sub(r"\n\s*-{3,}\s*$", "", v.strip())
    return v.strip()

def parse_cases(text):
    text = text or ""
    ms = list(_LABEL.finditer(text))
    cases, cur = [], None
    for i, m in enumerate(ms):
        label = re.sub(r"\s+", " ", m.group(1)).lower()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        val = _clean(text[m.end():end])
        if label == "test id":
            tid = val.splitlines()[0].strip() if val else ""
            cur = {"id": tid or f"TC{len(cases) + 1:03d}", "title": "", "steps": "", "expected": "",
                   "priority": "Medium", "status": "Pending", "_start": m.start()}
            cases.append(cur)
        elif cur is None:
            continue
        elif label == "test scenario":
            cur["title"] = val
        elif label == "test steps":
            cur["steps"] = val
        elif label.startswith("expected"):
            cur["expected"] = val
        elif label == "priority":
            p = (val.split() or ["Medium"])[0].capitalize()
            cur["priority"] = p if p in ("High", "Medium", "Low") else "Medium"
    for i, c in enumerate(cases):
        stop = cases[i + 1]["_start"] if i + 1 < len(cases) else len(text)
        c["raw"] = text[c.pop("_start"):stop].strip()
        c["description"] = c["expected"] or c["title"] or "-"
        c["title"] = c["title"] or c["id"]
    return cases

def _get_case(case_id):
    c = get_db()
    row = c.execute("SELECT * FROM test_cases WHERE id=? AND email=?",
                    (case_id, session["email"])).fetchone()
    c.close()
    if row is None:
        abort(404)
    return row

# ---------- STATUS (Passed / Pending / Failed) ----------
def _apply_statuses(cases, row):
    try:
        saved = json.loads((row["statuses"] if "statuses" in row.keys() else None) or "{}")
    except ValueError:
        saved = {}
    for c in cases:
        c["status"] = saved.get(c["id"], c["status"])
    return cases

@app.route("/test-cases/view/<int:case_id>")
@login_required
def view_test_case(case_id):
    case = _get_case(case_id)
    cases = _apply_statuses(parse_cases(case["content"]), case)
    return render_template("result.html", result=case["content"], case_id=case_id, cases=cases)

@app.route("/test-cases/status/<int:case_id>", methods=["POST"])
@login_required
def set_status(case_id):
    case = _get_case(case_id)
    data = request.get_json(silent=True) or {}
    tid, st = str(data.get("test_id", "")).strip(), data.get("status")
    if not tid or st not in ("Passed", "Pending", "Failed"):
        return {"ok": False}, 400
    try:
        saved = json.loads((case["statuses"] if "statuses" in case.keys() else None) or "{}")
    except ValueError:
        saved = {}
    saved[tid] = st
    c = get_db()
    c.execute("UPDATE test_cases SET statuses=? WHERE id=? AND email=?", (json.dumps(saved), case_id, session["email"]))
    c.commit(); c.close()
    return {"ok": True}

# ---------- EDIT ----------
@app.route("/test-cases/edit/<int:case_id>", methods=["GET", "POST"])
@login_required
def edit_test_case(case_id):
    case = _get_case(case_id)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not title or not content:
            flash("Title and content are required.", "danger")
            return render_template("edit.html", case=case)
        c = get_db()
        c.execute("UPDATE test_cases SET title=?, content=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND email=?",
                  (title, content, case_id, session["email"]))
        c.commit(); c.close()
        flash("Test case updated successfully.", "success")
        return redirect(url_for("test_cases"))
    return render_template("edit.html", case=case)

# ---------- DELETE ----------
@app.route("/test-cases/delete/<int:case_id>", methods=["POST"])
@login_required
def delete_test_case(case_id):
    _get_case(case_id)
    c = get_db()
    c.execute("DELETE FROM test_cases WHERE id=? AND email=?", (case_id, session["email"]))
    c.commit(); c.close()
    flash("Test case deleted.", "success")
    return redirect(url_for("test_cases"))

# ---------- PDF ----------
@app.route("/report/pdf/<int:case_id>")
@login_required
def report_pdf(case_id):
    case = _get_case(case_id)
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=14*mm, rightMargin=14*mm,
                            topMargin=14*mm, bottomMargin=14*mm, title=case["title"] or "Test Cases")
    ss = getSampleStyleSheet()
    h = ParagraphStyle("h", parent=ss["Title"], textColor=colors.HexColor("#17325c"))
    small = ParagraphStyle("s", parent=ss["Normal"], textColor=colors.grey, fontSize=9)
    cell = ParagraphStyle("c", parent=ss["Normal"], fontSize=8.5, leading=11)
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=10, leading=14)
    P = lambda t, st=cell: Paragraph(xml_escape(t or "").replace("\n", "<br/>"), st)

    story = [Paragraph(xml_escape(case["title"] or "Generated Test Cases"), h),
             Paragraph(f"Created: {xml_escape(str(case['created_at']))}", small), Spacer(1, 8)]
    rows = _apply_statuses(parse_cases(case["content"]), case)
    if rows:
        data = [["ID", "Test Scenario", "Test Steps", "Expected Result", "Priority", "Status"]]
        for r in rows:
            data.append([P(r["id"]), P(r["title"]), P(r["steps"]), P(r["expected"]), r["priority"], r["status"]])
        t = Table(data, colWidths=[20*mm, 48*mm, 80*mm, 60*mm, 20*mm, 22*mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a73e8")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c5d9f5")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f8fe")]),
        ]))
        story.append(t)
    else:
        for line in (case["content"] or "").splitlines():
            story.append(Paragraph(xml_escape(line) or "&nbsp;", body))
    doc.build(story)
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True,
                     download_name=f"test_cases_{case_id}.pdf")

# ---------- EXCEL ----------
@app.route("/report/excel/<int:case_id>")
@login_required
def report_excel(case_id):
    case = _get_case(case_id)
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook(); ws = wb.active; ws.title = "Test Cases"
    ws.append(["Test ID", "Test Scenario", "Test Steps", "Expected Result", "Priority", "Status"])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1A73E8")
    rows = _apply_statuses(parse_cases(case["content"]), case)
    if rows:
        for r in rows:
            ws.append([r["id"], r["title"], r["steps"], r["expected"], r["priority"], r["status"]])
    else:
        ws.append(["TC001", case["title"], case["content"], "", "Medium", "Pending"])
    for col, w in zip("ABCDEF", (12, 38, 60, 45, 12, 12)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return send_file(buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     as_attachment=True, download_name=f"test_cases_{case_id}.xlsx")

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("home"))

@app.route("/forgot-password")
def forgot_password(): return render_template("forgot_password.html")
@app.route("/verify-code")
def verify_code(): return render_template("verify_code.html")
@app.route("/reset-password")
def reset_password(): return render_template("reset_password.html")

if __name__=="__main__": app.run(debug=True)