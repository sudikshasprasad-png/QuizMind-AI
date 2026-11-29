import os
import sqlite3
from pathlib import Path
from dotenv import load_dotenv
import mysql.connector

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
SQLITE_PATH = BASE_DIR / "quizmind.db"


class _SQLiteCursorWrapper:
    """Wraps sqlite3.Cursor to mirror mysql-connector %s placeholders and dict rows."""

    def __init__(self, cursor, dictionary=False):
        self._cursor = cursor
        self._dictionary = dictionary

    def execute(self, query, params=None):
        sqlite_query = query.replace("%s", "?")
        if params is None:
            self._cursor.execute(sqlite_query)
        else:
            self._cursor.execute(sqlite_query, params)
        return self

    def _row_to_output(self, row):
        if row is None:
            return None
        if self._dictionary:
            cols = [desc[0] for desc in self._cursor.description]
            return dict(zip(cols, row))
        return row

    def fetchone(self):
        return self._row_to_output(self._cursor.fetchone())

    def fetchall(self):
        rows = self._cursor.fetchall()
        if not self._dictionary:
            return rows
        cols = [desc[0] for desc in self._cursor.description]
        return [dict(zip(cols, r)) for r in rows]

    @property
    def lastrowid(self):
        return self._cursor.lastrowid

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def close(self):
        self._cursor.close()


class _SQLiteConnectionWrapper:
    """Wraps sqlite3.Connection to match mysql.connector connection semantics."""

    backend_name = "SQLite (local fallback)"

    def __init__(self, db_path):
        self._conn = sqlite3.connect(str(db_path))
        self._conn.execute("PRAGMA foreign_keys = ON")

    def cursor(self, dictionary=False):
        return _SQLiteCursorWrapper(self._conn.cursor(), dictionary=dictionary)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _mysql_connect(include_db=True):
    kwargs = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "connection_timeout": 3,
    }
    if include_db:
        kwargs["database"] = os.getenv("DB_NAME", "ai_quiz_db")
    return mysql.connector.connect(**kwargs)


def get_connection():
    """Return an active MySQL connection, or SQLite fallback when DB_BACKEND allows."""
    backend = os.getenv("DB_BACKEND", "auto").strip().lower()

    if backend == "sqlite":
        return _SQLiteConnectionWrapper(SQLITE_PATH)

    try:
        conn = _mysql_connect(include_db=True)
        conn.backend_name = "MySQL"
        return conn
    except mysql.connector.Error as err:
        if backend == "mysql":
            raise err
        # Auto mode: attempt creating database if MySQL is running without ai_quiz_db yet
        try:
            root_conn = _mysql_connect(include_db=False)
            cur = root_conn.cursor()
            db_name = os.getenv("DB_NAME", "ai_quiz_db")
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
            root_conn.commit()
            cur.close()
            root_conn.close()
            conn = _mysql_connect(include_db=True)
            conn.backend_name = "MySQL"
            return conn
        except mysql.connector.Error:
            return _SQLiteConnectionWrapper(SQLITE_PATH)


def get_db_backend():
    conn = get_connection()
    name = getattr(conn, "backend_name", "MySQL")
    conn.close()
    return name


def init_db():
    """Initialize required tables in MySQL or SQLite."""
    conn = get_connection()
    is_sqlite = isinstance(conn, _SQLiteConnectionWrapper)
    cur = conn.cursor()

    if is_sqlite:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                username VARCHAR(50),
                phone_number VARCHAR(30),
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS quizzes (
                quiz_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                topic TEXT NOT NULL,
                source_type TEXT DEFAULT 'topic',
                question_type TEXT DEFAULT 'MCQ',
                difficulty TEXT NOT NULL,
                total_questions INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS questions (
                question_id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                question_type TEXT DEFAULT 'MCQ',
                option_a TEXT,
                option_b TEXT,
                option_c TEXT,
                option_d TEXT,
                correct_answer TEXT NOT NULL,
                explanation TEXT,
                figure_svg TEXT,
                figure_path TEXT,
                figure_caption TEXT,
                FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS results (
                result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                quiz_id INTEGER NOT NULL,
                score INTEGER NOT NULL,
                total_questions INTEGER NOT NULL,
                percentage REAL NOT NULL,
                time_taken_seconds INTEGER DEFAULT 0,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS answers (
                answer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                result_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                selected_answer TEXT,
                is_correct INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (result_id) REFERENCES results(result_id) ON DELETE CASCADE,
                FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE
            )
            """,
        ]
    else:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                username VARCHAR(50),
                phone_number VARCHAR(30),
                email VARCHAR(100) NOT NULL UNIQUE,
                password VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS quizzes (
                quiz_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                topic VARCHAR(200) NOT NULL,
                source_type VARCHAR(20) DEFAULT 'topic',
                question_type VARCHAR(20) DEFAULT 'MCQ',
                difficulty VARCHAR(30) NOT NULL,
                total_questions INT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS questions (
                question_id INT AUTO_INCREMENT PRIMARY KEY,
                quiz_id INT NOT NULL,
                question_text TEXT NOT NULL,
                question_type VARCHAR(20) DEFAULT 'MCQ',
                option_a TEXT,
                option_b TEXT,
                option_c TEXT,
                option_d TEXT,
                correct_answer VARCHAR(10) NOT NULL,
                explanation TEXT,
                figure_svg MEDIUMTEXT,
                figure_path VARCHAR(255),
                figure_caption VARCHAR(255),
                FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS results (
                result_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                quiz_id INT NOT NULL,
                score INT NOT NULL,
                total_questions INT NOT NULL,
                percentage FLOAT NOT NULL,
                time_taken_seconds INT DEFAULT 0,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS answers (
                answer_id INT AUTO_INCREMENT PRIMARY KEY,
                result_id INT NOT NULL,
                question_id INT NOT NULL,
                selected_answer VARCHAR(10),
                is_correct TINYINT(1) NOT NULL DEFAULT 0,
                FOREIGN KEY (result_id) REFERENCES results(result_id) ON DELETE CASCADE,
                FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE
            )
            """,
        ]

    for stmt in statements:
        cur.execute(stmt)

    if is_sqlite:
        cur.execute("PRAGMA table_info(users)")
        user_columns = {row[1] for row in cur.fetchall()}
        cur.execute("PRAGMA table_info(questions)")
        question_columns = {row[1] for row in cur.fetchall()}
    else:
        cur.execute("SHOW COLUMNS FROM users")
        user_columns = {row[0] for row in cur.fetchall()}
        cur.execute("SHOW COLUMNS FROM questions")
        question_columns = {row[0] for row in cur.fetchall()}

    if "username" not in user_columns:
        cur.execute("ALTER TABLE users ADD COLUMN username VARCHAR(50)")
    if "phone_number" not in user_columns:
        cur.execute("ALTER TABLE users ADD COLUMN phone_number VARCHAR(30)")

    if "figure_svg" not in question_columns:
        cur.execute("ALTER TABLE questions ADD COLUMN figure_svg TEXT" if is_sqlite else "ALTER TABLE questions ADD COLUMN figure_svg MEDIUMTEXT")
    if "figure_path" not in question_columns:
        cur.execute("ALTER TABLE questions ADD COLUMN figure_path VARCHAR(255)")
    if "figure_caption" not in question_columns:
        cur.execute("ALTER TABLE questions ADD COLUMN figure_caption VARCHAR(255)")

    if is_sqlite:
        cur.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)"
        )
        cur.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_phone_number ON users(phone_number)"
        )
    else:
        cur.execute("SHOW INDEX FROM users WHERE Key_name = 'idx_users_username'")
        if not cur.fetchone():
            cur.execute("CREATE UNIQUE INDEX idx_users_username ON users(username)")
        cur.execute("SHOW INDEX FROM users WHERE Key_name = 'idx_users_phone_number'")
        if not cur.fetchone():
            cur.execute(
                "CREATE UNIQUE INDEX idx_users_phone_number ON users(phone_number)"
            )

    conn.commit()
    cur.close()
    conn.close()
