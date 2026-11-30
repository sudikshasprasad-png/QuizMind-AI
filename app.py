import csv
import io
import os
import uuid
from functools import wraps
from pathlib import Path
from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from ai_generator import generate_quiz, is_live_ai_configured
from database import get_connection, get_db_backend, init_db
from pdf_reader import MAX_FILE_SIZE_BYTES, allowed_file, extract_text_from_pdf

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "quizmind-ai-dev-secret-key")
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE_BYTES

# Ensure database tables are ready at startup
init_db()


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access your QuizMind AI workspace.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


@app.context_processor
def inject_globals():
    return {
        "current_user_name": session.get("user_name"),
        "current_user_email": session.get("user_email"),
        "is_authenticated": "user_id" in session,
        "live_ai_enabled": is_live_ai_configured(),
        "db_backend_name": get_db_backend(),
    }


def _get_recent_user_questions(user_id: int, limit: int = 80) -> list[str]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT q.question_text
            FROM questions q
            JOIN quizzes qz ON q.quiz_id = qz.quiz_id
            WHERE qz.user_id = %s
            ORDER BY q.question_id DESC
            LIMIT %s
            """,
            (user_id, limit),
        )
        return [row[0] for row in cur.fetchall() if row and row[0]]
    finally:
        cur.close()
        conn.close()


def _save_generated_quiz(user_id: int, topic: str, source_type: str, question_type: str, difficulty: str, questions: list) -> int:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO quizzes (user_id, topic, source_type, question_type, difficulty, total_questions)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (user_id, topic[:200], source_type, question_type, difficulty, len(questions)),
        )
        quiz_id = cur.lastrowid

        for q in questions:
            opts = q["options"]
            cur.execute(
                """
                INSERT INTO questions (
                    quiz_id, question_text, question_type,
                    option_a, option_b, option_c, option_d,
                    correct_answer, explanation,
                    figure_svg, figure_path, figure_caption
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    quiz_id,
                    q["question"],
                    q["question_type"],
                    opts.get("A"),
                    opts.get("B"),
                    opts.get("C"),
                    opts.get("D"),
                    q["answer"],
                    q["explanation"],
                    q.get("figure_svg"),
                    q.get("figure_path"),
                    q.get("figure_caption"),
                ),
            )
        conn.commit()
        return quiz_id
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/home")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not phone_number or not email or not password:
            flash("All fields are required.", "danger")
            return render_template(
                "register.html", name=name,
                phone_number=phone_number, email=email
            )

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template(
                "register.html", name=name,
                phone_number=phone_number, email=email
            )

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template(
                "register.html", name=name,
                phone_number=phone_number, email=email
            )

        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT user_id FROM users
                WHERE LOWER(email) = %s OR LOWER(name) = %s OR phone_number = %s
                """,
                (email, name.lower(), phone_number),
            )
            if cur.fetchone():
                flash(
                    "That student name, phone number, or email is already registered.",
                    "warning",
                )
                return render_template(
                    "register.html", name=name,
                    phone_number=phone_number, email=email
                )

            hashed_pw = generate_password_hash(password)
            cur.execute(
                """
                INSERT INTO users (name, username, phone_number, email, password)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (name, name.lower(), phone_number, email, hashed_pw),
            )
            conn.commit()
            flash(
                "Registration successful! Log in with your student name or phone number.",
                "success",
            )
            return redirect(url_for("login"))
        finally:
            cur.close()
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Please enter your student name or phone number and password.", "danger")
            return render_template("login.html", identifier=identifier)

        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT user_id, name, email, password FROM users
                WHERE LOWER(name) = %s
                    OR LOWER(username) = %s
                    OR phone_number = %s
                    OR LOWER(email) = %s
                """,
                (identifier.lower(), identifier.lower(), identifier, identifier.lower()),
            )
            user = cur.fetchone()
        finally:
            cur.close()
            conn.close()

        if not user or not check_password_hash(user["password"], password):
            flash("Invalid student name/phone number or password.", "danger")
            return render_template("login.html", identifier=identifier)

        session["user_id"] = user["user_id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        flash(f"Welcome back, {user['name']}!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT
                COUNT(*) AS total_attempts,
                COALESCE(AVG(percentage), 0) AS avg_percentage,
                COALESCE(MAX(percentage), 0) AS best_percentage
            FROM results
            WHERE user_id = %s
            """,
            (user_id,),
        )
        stats = cur.fetchone() or {"total_attempts": 0, "avg_percentage": 0, "best_percentage": 0}

        cur.execute("SELECT COUNT(*) AS generated_count FROM quizzes WHERE user_id = %s", (user_id,))
        gen_row = cur.fetchone() or {"generated_count": 0}

        cur.execute(
            """
            SELECT
                r.result_id, r.quiz_id, r.score, r.total_questions, r.percentage, r.submitted_at,
                q.topic, q.difficulty, q.question_type, q.source_type
            FROM results r
            JOIN quizzes q ON r.quiz_id = q.quiz_id
            WHERE r.user_id = %s
            ORDER BY r.result_id DESC
            LIMIT 5
            """,
            (user_id,),
        )
        recent_results = cur.fetchall()

        cur.execute(
            """
            SELECT
                r.percentage, q.topic, q.difficulty
            FROM results r
            JOIN quizzes q ON r.quiz_id = q.quiz_id
            WHERE r.user_id = %s
            ORDER BY r.result_id ASC
            LIMIT 10
            """,
            (user_id,),
        )
        trend_rows = cur.fetchall()

        cur.execute(
            """
            SELECT q.difficulty, AVG(r.percentage) AS avg_score, COUNT(*) AS attempts
            FROM results r
            JOIN quizzes q ON r.quiz_id = q.quiz_id
            WHERE r.user_id = %s
            GROUP BY q.difficulty
            """,
            (user_id,),
        )
        diff_rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    chart_labels = [
        (row["topic"][:18] + "...") if len(row["topic"]) > 18 else row["topic"]
        for row in trend_rows
    ]
    chart_scores = [round(float(row["percentage"]), 1) for row in trend_rows]

    diff_map = {"Easy": 0.0, "Medium": 0.0, "Hard": 0.0}
    for row in diff_rows:
        if row["difficulty"] in diff_map:
            diff_map[row["difficulty"]] = round(float(row["avg_score"]), 1)

    return render_template(
        "dashboard.html",
        total_attempts=int(stats["total_attempts"]),
        generated_count=int(gen_row["generated_count"]),
        avg_percentage=round(float(stats["avg_percentage"]), 1),
        best_percentage=round(float(stats["best_percentage"]), 1),
        recent_results=recent_results,
        chart_labels=chart_labels,
        chart_scores=chart_scores,
        diff_labels=list(diff_map.keys()),
        diff_scores=list(diff_map.values()),
    )


@app.route("/generate", methods=["GET", "POST"])
@login_required
def generate():
    active_mode = request.args.get("mode", "topic")
    prefill_topic = request.args.get("topic", "").strip()
    if request.method == "POST":
        topic = request.form.get("topic", "").strip()
        difficulty = request.form.get("difficulty", "Medium").strip()
        question_type = request.form.get("question_type", "MCQ").strip()
        try:
            num_questions = int(request.form.get("num_questions", 5))
        except ValueError:
            num_questions = 5

        if not topic:
            flash("Please enter a quiz topic.", "danger")
            return render_template("generate_quiz.html", active_mode="topic")

        try:
            ai_result = generate_quiz(
                topic=topic,
                difficulty=difficulty,
                num_questions=num_questions,
                question_type=question_type,
                exclude_questions=_get_recent_user_questions(session["user_id"]),
            )
            quiz_id = _save_generated_quiz(
                user_id=session["user_id"],
                topic=topic,
                source_type="topic",
                question_type=question_type,
                difficulty=difficulty,
                questions=ai_result["questions"],
            )
        except Exception as exc:
            flash(f"Could not generate quiz: {exc}", "danger")
            return render_template("generate_quiz.html", active_mode="topic")

        session["active_quiz_id"] = quiz_id
        if ai_result.get("notice"):
            session["quiz_notice"] = ai_result["notice"]
        else:
            session.pop("quiz_notice", None)

        return redirect(url_for("quiz", quiz_id=quiz_id))

    return render_template("generate_quiz.html", active_mode=active_mode, prefill_topic=prefill_topic)


@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "GET":
        return redirect(url_for("generate", mode="pdf"))

    if "pdf_file" not in request.files:
        flash("Please choose a PDF file to upload.", "danger")
        return redirect(url_for("generate", mode="pdf"))

    pdf_file = request.files["pdf_file"]
    if not pdf_file or pdf_file.filename == "":
        flash("No PDF file selected.", "danger")
        return redirect(url_for("generate", mode="pdf"))

    if not allowed_file(pdf_file.filename):
        flash("Only PDF files (.pdf) are allowed.", "danger")
        return redirect(url_for("generate", mode="pdf"))

    difficulty = request.form.get("difficulty", "Medium").strip()
    question_type = request.form.get("question_type", "MCQ").strip()
    custom_title = request.form.get("custom_title", "").strip()
    try:
        num_questions = int(request.form.get("num_questions", 5))
    except ValueError:
        num_questions = 5

    safe_name = secure_filename(pdf_file.filename)
    stored_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
    saved_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_name)
    pdf_file.save(saved_path)

    try:
        extracted = extract_text_from_pdf(saved_path)
        quiz_title = custom_title or f"PDF: {Path(safe_name).stem}"
        ai_result = generate_quiz(
            topic=quiz_title,
            difficulty=difficulty,
            num_questions=num_questions,
            question_type=question_type,
            source_text=extracted["text"],
            pdf_figures=extracted.get("figures"),
            exclude_questions=_get_recent_user_questions(session["user_id"]),
        )
        quiz_id = _save_generated_quiz(
            user_id=session["user_id"],
            topic=quiz_title,
            source_type="pdf",
            question_type=question_type,
            difficulty=difficulty,
            questions=ai_result["questions"],
        )
    except Exception as exc:
        flash(f"PDF processing failed: {exc}", "danger")
        return redirect(url_for("generate", mode="pdf"))

    session["active_quiz_id"] = quiz_id
    notice_parts = []
    if extracted.get("truncated"):
        notice_parts.append(f"Read {extracted['page_count']} PDF page(s) (first 12,000 characters used).")
    if ai_result.get("notice"):
        notice_parts.append(ai_result["notice"])
    if notice_parts:
        session["quiz_notice"] = " ".join(notice_parts)
    else:
        session.pop("quiz_notice", None)

    return redirect(url_for("quiz", quiz_id=quiz_id))


@app.route("/quiz", methods=["GET", "POST"])
@app.route("/quiz/<int:quiz_id>", methods=["GET", "POST"])
@login_required
def quiz(quiz_id=None):
    user_id = session["user_id"]
    resolved_quiz_id = quiz_id or session.get("active_quiz_id")

    if not resolved_quiz_id:
        flash("Generate or select a quiz first.", "info")
        return redirect(url_for("generate"))

    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            "SELECT quiz_id, user_id, topic, source_type, question_type, difficulty, total_questions FROM quizzes WHERE quiz_id = %s",
            (resolved_quiz_id,),
        )
        quiz_row = cur.fetchone()
        if not quiz_row or quiz_row["user_id"] != user_id:
            flash("Quiz not found or access denied.", "danger")
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            # Evaluate answers strictly on the server
            cur.execute(
                """
                SELECT question_id, correct_answer
                FROM questions
                WHERE quiz_id = %s
                ORDER BY question_id ASC
                """,
                (resolved_quiz_id,),
            )
            answer_rows = cur.fetchall()
            total_q = len(answer_rows)
            score = 0
            evaluated = []

            for row in answer_rows:
                qid = row["question_id"]
                selected = request.form.get(f"q_{qid}", "").strip().upper()
                is_correct = 1 if selected and selected == row["correct_answer"].strip().upper() else 0
                if is_correct:
                    score += 1
                evaluated.append((qid, selected or None, is_correct))

            percentage = round((score / total_q) * 100, 2) if total_q > 0 else 0.0
            try:
                time_taken = max(0, int(request.form.get("time_taken_seconds", 0)))
            except ValueError:
                time_taken = 0

            cur.execute(
                """
                INSERT INTO results (user_id, quiz_id, score, total_questions, percentage, time_taken_seconds)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (user_id, resolved_quiz_id, score, total_q, percentage, time_taken),
            )
            result_id = cur.lastrowid

            for qid, selected, is_correct in evaluated:
                cur.execute(
                    """
                    INSERT INTO answers (result_id, question_id, selected_answer, is_correct)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (result_id, qid, selected, is_correct),
                )
            conn.commit()
            session["latest_result_id"] = result_id
            session.pop("quiz_notice", None)
            return redirect(url_for("result", result_id=result_id))

        # GET: Fetch ONLY question text, options, and figures — never send correct_answer or explanation to the client!
        cur.execute(
            """
            SELECT question_id, question_text, question_type, option_a, option_b, option_c, option_d,
                   figure_svg, figure_path, figure_caption
            FROM questions
            WHERE quiz_id = %s
            ORDER BY question_id ASC
            """,
            (resolved_quiz_id,),
        )
        questions = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    per_question_seconds = {"Easy": 45, "Medium": 60, "Hard": 75}.get(quiz_row["difficulty"], 60)
    total_seconds = max(60, len(questions) * per_question_seconds)
    quiz_notice = session.get("quiz_notice")

    return render_template(
        "quiz.html",
        quiz=quiz_row,
        questions=questions,
        total_seconds=total_seconds,
        quiz_notice=quiz_notice,
    )


@app.route("/result")
@app.route("/result/<int:result_id>")
@login_required
def result(result_id=None):
    user_id = session["user_id"]
    resolved_result_id = result_id or session.get("latest_result_id")

    if not resolved_result_id:
        flash("No quiz result found yet. Take a quiz to view results.", "info")
        return redirect(url_for("history"))

    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT
                r.result_id, r.user_id, r.quiz_id, r.score, r.total_questions,
                r.percentage, r.time_taken_seconds, r.submitted_at,
                q.topic, q.difficulty, q.question_type, q.source_type
            FROM results r
            JOIN quizzes q ON r.quiz_id = q.quiz_id
            WHERE r.result_id = %s AND r.user_id = %s
            """,
            (resolved_result_id, user_id),
        )
        result_row = cur.fetchone()
        if not result_row:
            flash("Result not found or access denied.", "danger")
            return redirect(url_for("history"))

        cur.execute(
            """
            SELECT
                qs.question_id, qs.question_text, qs.question_type,
                qs.option_a, qs.option_b, qs.option_c, qs.option_d,
                qs.correct_answer, qs.explanation,
                qs.figure_svg, qs.figure_path, qs.figure_caption,
                a.selected_answer, a.is_correct
            FROM questions qs
            LEFT JOIN answers a
                ON qs.question_id = a.question_id AND a.result_id = %s
            WHERE qs.quiz_id = %s
            ORDER BY qs.question_id ASC
            """,
            (resolved_result_id, result_row["quiz_id"]),
        )
        review_items = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    correct_count = int(result_row["score"])
    total_q = int(result_row["total_questions"])
    incorrect_count = max(0, total_q - correct_count)

    return render_template(
        "result.html",
        result=result_row,
        review_items=review_items,
        correct_count=correct_count,
        incorrect_count=incorrect_count,
    )


@app.route("/history")
@login_required
def history():
    user_id = session["user_id"]
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT
                r.result_id, r.quiz_id, r.score, r.total_questions,
                r.percentage, r.time_taken_seconds, r.submitted_at,
                q.topic, q.difficulty, q.question_type, q.source_type
            FROM results r
            JOIN quizzes q ON r.quiz_id = q.quiz_id
            WHERE r.user_id = %s
            ORDER BY r.result_id DESC
            """,
            (user_id,),
        )
        attempts = cur.fetchall()

        cur.execute(
            """
            SELECT
                q.quiz_id, q.topic, q.source_type, q.question_type, q.difficulty, q.total_questions, q.created_at
            FROM quizzes q
            WHERE q.user_id = %s
            ORDER BY q.quiz_id DESC
            LIMIT 10
            """,
            (user_id,),
        )
        created_quizzes = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    chronological = list(reversed(attempts))
    trend_labels = [
        (a["topic"][:18] + "...") if len(a["topic"]) > 18 else a["topic"]
        for a in chronological
    ]
    trend_scores = [round(float(a["percentage"]), 1) for a in chronological]

    diff_buckets = {"Easy": [], "Medium": [], "Hard": []}
    for a in attempts:
        if a["difficulty"] in diff_buckets:
            diff_buckets[a["difficulty"]].append(float(a["percentage"]))

    diff_averages = [
        round(sum(vals) / len(vals), 1) if vals else 0.0
        for vals in diff_buckets.values()
    ]

    overall_avg = round(sum(trend_scores) / len(trend_scores), 1) if trend_scores else 0.0
    total_correct = sum(int(a["score"]) for a in attempts)
    total_answered = sum(int(a["total_questions"]) for a in attempts)

    return render_template(
        "history.html",
        attempts=attempts,
        created_quizzes=created_quizzes,
        trend_labels=trend_labels,
        trend_scores=trend_scores,
        diff_labels=list(diff_buckets.keys()),
        diff_averages=diff_averages,
        overall_avg=overall_avg,
        total_correct=total_correct,
        total_answered=total_answered,
    )


@app.route("/topics")
@login_required
def topics():
    curated_topics = [
        {
            "category": "Computer Science",
            "title": "Database Management Systems",
            "description": "Primary & foreign keys, SQL queries, normalization (1NF-3NF), and ACID transactions.",
            "recommended_level": "Medium",
            "prompt": "Database Management System: SQL keys, normalization, and ACID properties",
        },
        {
            "category": "Programming",
            "title": "Python Programming",
            "description": "Lists, dictionaries, sets, generators, context managers, and OOP fundamentals.",
            "recommended_level": "Easy - Medium",
            "prompt": "Python Programming: data structures, generators, and functions",
        },
        {
            "category": "Web Development",
            "title": "Web Technologies & HTTP",
            "description": "REST APIs, HTTP status codes, HTML5 semantics, CSS Grid/Flexbox, and TLS security.",
            "recommended_level": "Medium",
            "prompt": "Web Development: HTTP status codes, CSS Grid, and HTTPS security",
        },
        {
            "category": "Computer Science",
            "title": "Data Structures & Algorithms",
            "description": "Trees, graphs, hash tables, recursion, sorting complexity, and dynamic programming.",
            "recommended_level": "Hard",
            "prompt": "Data Structures and Algorithms: trees, graphs, sorting, and Big-O complexity",
        },
        {
            "category": "AI & Data",
            "title": "Machine Learning Basics",
            "description": "Supervised vs unsupervised learning, overfitting, validation splits, and metrics.",
            "recommended_level": "Medium",
            "prompt": "Machine Learning: supervised learning, evaluation metrics, and overfitting",
        },
        {
            "category": "Systems",
            "title": "Operating Systems",
            "description": "Processes, threads, CPU scheduling, deadlocks, paging, and virtual memory.",
            "recommended_level": "Hard",
            "prompt": "Operating Systems: process scheduling, deadlocks, and virtual memory",
        },
        {
            "category": "Networking",
            "title": "Computer Networks",
            "description": "OSI model, TCP vs UDP, DNS resolution, IP subnetting, and routing protocols.",
            "recommended_level": "Medium",
            "prompt": "Computer Networks: OSI layers, TCP/UDP, DNS, and routing",
        },
        {
            "category": "Quantitative",
            "title": "Probability & Statistics",
            "description": "Bayes' theorem, distributions, variance, hypothesis testing, and correlation.",
            "recommended_level": "Medium",
            "prompt": "Probability and Statistics: Bayes theorem, distributions, and hypothesis testing",
        },
    ]
    return render_template("topics.html", curated_topics=curated_topics)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = session["user_id"]
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    try:
        cur.execute(
            "SELECT user_id, name, username, phone_number, email, password FROM users WHERE user_id = %s",
            (user_id,),
        )
        user = cur.fetchone()
        if not user:
            session.clear()
            return redirect(url_for("login"))

        if request.method == "POST":
            action = request.form.get("action", "update_info")

            if action == "update_info":
                name = request.form.get("name", "").strip()
                phone_number = request.form.get("phone_number", "").strip()
                email = request.form.get("email", "").strip().lower()

                if not name or not phone_number or not email:
                    flash("All profile fields are required.", "danger")
                    return render_template("profile.html", user=user)

                cur.execute(
                    """
                    SELECT user_id FROM users
                    WHERE (LOWER(name) = %s OR phone_number = %s OR LOWER(email) = %s)
                      AND user_id != %s
                    """,
                    (name.lower(), phone_number, email, user_id),
                )
                if cur.fetchone():
                    flash("Another account already uses that student name, phone number, or email.", "warning")
                    return render_template("profile.html", user=user)

                cur.execute(
                    """
                    UPDATE users
                    SET name = %s, username = %s, phone_number = %s, email = %s
                    WHERE user_id = %s
                    """,
                    (name, name.lower(), phone_number, email, user_id),
                )
                conn.commit()
                session["user_name"] = name
                session["user_email"] = email
                flash("Profile updated successfully.", "success")
                return redirect(url_for("profile"))

            if action == "change_password":
                current_pw = request.form.get("current_password", "")
                new_pw = request.form.get("new_password", "")
                confirm_pw = request.form.get("confirm_new_password", "")

                if not check_password_hash(user["password"], current_pw):
                    flash("Current password is incorrect.", "danger")
                    return render_template("profile.html", user=user)

                if len(new_pw) < 6:
                    flash("New password must be at least 6 characters long.", "danger")
                    return render_template("profile.html", user=user)

                if new_pw != confirm_pw:
                    flash("New passwords do not match.", "danger")
                    return render_template("profile.html", user=user)

                cur.execute(
                    "UPDATE users SET password = %s WHERE user_id = %s",
                    (generate_password_hash(new_pw), user_id),
                )
                conn.commit()
                flash("Password updated successfully.", "success")
                return redirect(url_for("profile"))

        return render_template("profile.html", user=user)
    finally:
        cur.close()
        conn.close()


@app.route("/guide")
@login_required
def guide():
    return render_template("guide.html")


@app.route("/flashcards")
@app.route("/flashcards/<int:quiz_id>")
@login_required
def flashcards(quiz_id=None):
    user_id = session["user_id"]
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT quiz_id, topic, difficulty, question_type, total_questions
            FROM quizzes
            WHERE user_id = %s
            ORDER BY quiz_id DESC
            """,
            (user_id,),
        )
        all_quizzes = cur.fetchall()
        if not all_quizzes:
            flash("Generate a quiz first to study with flashcards.", "info")
            return redirect(url_for("generate"))

        target_id = quiz_id or session.get("active_quiz_id") or all_quizzes[0]["quiz_id"]
        selected_quiz = next((q for q in all_quizzes if q["quiz_id"] == target_id), all_quizzes[0])

        cur.execute(
            """
            SELECT question_id, question_text, question_type,
                   option_a, option_b, option_c, option_d,
                   correct_answer, explanation,
                   figure_svg, figure_path, figure_caption
            FROM questions
            WHERE quiz_id = %s
            ORDER BY question_id ASC
            """,
            (selected_quiz["quiz_id"],),
        )
        raw_cards = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    cards = []
    for c in raw_cards:
        opts = {"A": c["option_a"], "B": c["option_b"], "C": c["option_c"], "D": c["option_d"]}
        ans_key = (c["correct_answer"] or "A").strip().upper()
        cards.append({
            "question_id": c["question_id"],
            "question_text": c["question_text"],
            "question_type": c["question_type"],
            "answer_key": ans_key,
            "answer_text": opts.get(ans_key) or ans_key,
            "explanation": c["explanation"],
            "figure_svg": c["figure_svg"],
            "figure_path": c["figure_path"],
            "figure_caption": c["figure_caption"],
        })

    return render_template(
        "flashcards.html",
        quiz=selected_quiz,
        cards=cards,
        all_quizzes=all_quizzes,
    )


@app.route("/history/export")
@login_required
def export_history():
    user_id = session["user_id"]
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT
                q.topic, q.source_type, q.question_type, q.difficulty,
                r.score, r.total_questions, r.percentage, r.time_taken_seconds, r.submitted_at
            FROM results r
            JOIN quizzes q ON r.quiz_id = q.quiz_id
            WHERE r.user_id = %s
            ORDER BY r.result_id DESC
            """,
            (user_id,),
        )
        rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Topic", "Source", "Format", "Difficulty",
        "Score", "Total Questions", "Percentage (%)", "Time Taken (s)", "Submitted At",
    ])
    for r in rows:
        writer.writerow([
            r["topic"],
            "PDF" if r["source_type"] == "pdf" else "Topic",
            r["question_type"],
            r["difficulty"],
            r["score"],
            r["total_questions"],
            round(float(r["percentage"]), 1),
            r["time_taken_seconds"],
            r["submitted_at"],
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=quizmind_history.csv"},
    )


@app.route("/quiz/<int:quiz_id>/delete", methods=["POST"])
@login_required
def delete_quiz(quiz_id):
    user_id = session["user_id"]
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT user_id FROM quizzes WHERE quiz_id = %s", (quiz_id,))
        row = cur.fetchone()
        if not row or row["user_id"] != user_id:
            flash("Quiz not found or access denied.", "danger")
            return redirect(url_for("history"))

        cur.execute("DELETE FROM quizzes WHERE quiz_id = %s AND user_id = %s", (quiz_id, user_id))
        conn.commit()
        if session.get("active_quiz_id") == quiz_id:
            session.pop("active_quiz_id", None)
        flash("Quiz deleted from your library.", "info")
    finally:
        cur.close()
        conn.close()

    return redirect(url_for("history"))


@app.route("/quiz/<int:quiz_id>/live-marks", methods=["POST"])
@login_required
def live_marks(quiz_id):
    user_id = session["user_id"]
    payload = request.get_json(silent=True) or {}
    selections = payload.get("selections") or {}

    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT user_id FROM quizzes WHERE quiz_id = %s", (quiz_id,))
        quiz_row = cur.fetchone()
        if not quiz_row or quiz_row["user_id"] != user_id:
            return jsonify({"error": "Quiz not found"}), 404

        cur.execute(
            "SELECT question_id, correct_answer FROM questions WHERE quiz_id = %s",
            (quiz_id,),
        )
        rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    marks = 0
    for row in rows:
        qid = row["question_id"]
        chosen = str(selections.get(f"q_{qid}", "")).strip().upper()
        if chosen and chosen == row["correct_answer"].strip().upper():
            marks += 1

    return jsonify({"marks": marks, "total": len(rows)})


@app.route("/analytics")
@login_required
def analytics():
    user_id = session["user_id"]
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT
                r.result_id, r.quiz_id, r.score, r.total_questions,
                r.percentage, r.time_taken_seconds, r.submitted_at,
                q.topic, q.difficulty, q.question_type, q.source_type
            FROM results r
            JOIN quizzes q ON r.quiz_id = q.quiz_id
            WHERE r.user_id = %s
            ORDER BY r.result_id ASC
            """,
            (user_id,),
        )
        attempts = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    total_attempts = len(attempts)
    trend_labels = [
        (a["topic"][:18] + "...") if len(a["topic"]) > 18 else a["topic"]
        for a in attempts
    ]
    trend_scores = [round(float(a["percentage"]), 1) for a in attempts]
    overall_avg = round(sum(trend_scores) / total_attempts, 1) if total_attempts else 0.0
    best_score = round(max(trend_scores), 1) if trend_scores else 0.0
    total_correct = sum(int(a["score"]) for a in attempts)
    total_answered = sum(int(a["total_questions"]) for a in attempts)
    avg_time_seconds = (
        round(sum(int(a["time_taken_seconds"] or 0) for a in attempts) / total_attempts)
        if total_attempts
        else 0
    )

    diff_buckets = {"Easy": [], "Medium": [], "Hard": []}
    source_buckets = {"topic": [], "pdf": []}
    format_buckets = {"MCQ": [], "True/False": [], "Mixed": []}
    topic_map = {}

    for a in attempts:
        pct = float(a["percentage"])
        if a["difficulty"] in diff_buckets:
            diff_buckets[a["difficulty"]].append(pct)

        src = a["source_type"] if a["source_type"] in source_buckets else "topic"
        source_buckets[src].append(pct)

        fmt = a["question_type"] if a["question_type"] in format_buckets else "Mixed"
        format_buckets[fmt].append(pct)

        t_name = a["topic"]
        entry = topic_map.setdefault(
            t_name,
            {"topic": t_name, "attempts": 0, "total_score": 0, "total_questions": 0, "pcts": []},
        )
        entry["attempts"] += 1
        entry["total_score"] += int(a["score"])
        entry["total_questions"] += int(a["total_questions"])
        entry["pcts"].append(pct)

    diff_averages = [
        round(sum(vals) / len(vals), 1) if vals else 0.0
        for vals in diff_buckets.values()
    ]
    source_stats = {
        key: {
            "count": len(vals),
            "avg": round(sum(vals) / len(vals), 1) if vals else 0.0,
        }
        for key, vals in source_buckets.items()
    }
    format_stats = {
        key: {
            "count": len(vals),
            "avg": round(sum(vals) / len(vals), 1) if vals else 0.0,
        }
        for key, vals in format_buckets.items()
    }
    topic_breakdown = sorted(
        [
            {
                "topic": v["topic"],
                "attempts": v["attempts"],
                "total_score": v["total_score"],
                "total_questions": v["total_questions"],
                "avg_pct": round(sum(v["pcts"]) / len(v["pcts"]), 1),
                "best_pct": round(max(v["pcts"]), 1),
            }
            for v in topic_map.values()
        ],
        key=lambda x: x["avg_pct"],
        reverse=True,
    )

    return render_template(
        "analytics.html",
        total_attempts=total_attempts,
        overall_avg=overall_avg,
        best_score=best_score,
        total_correct=total_correct,
        total_answered=total_answered,
        avg_time_seconds=avg_time_seconds,
        trend_labels=trend_labels,
        trend_scores=trend_scores,
        diff_labels=list(diff_buckets.keys()),
        diff_averages=diff_averages,
        source_stats=source_stats,
        format_stats=format_stats,
        topic_breakdown=topic_breakdown,
    )


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="127.0.0.1", port=5000, debug=debug_mode)
