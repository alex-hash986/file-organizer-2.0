import os
import json
import shutil
from datetime import datetime

from flask import Flask, jsonify, request

import psycopg2
from psycopg2.extras import Json

app = Flask(__name__)

# --- Paths (как у тебя было) ---
BASE_DIR = "/workspace/File-Organizer-2.0"
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
ORGANIZED_DIR = os.path.join(BASE_DIR, "organized")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

os.makedirs(DOWNLOADS_DIR, exist_ok=True)
os.makedirs(ORGANIZED_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL")


def get_db_conn():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set")
    return psycopg2.connect(DATABASE_URL)


def init_db():
    """Создаёт таблицу логов, если её ещё нет."""
    try:
        conn = get_db_conn()
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS api_logs (
                        id          SERIAL PRIMARY KEY,
                        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        endpoint    TEXT NOT NULL,
                        method      TEXT NOT NULL,
                        status_code INT  NOT NULL,
                        payload     JSONB
                    );
                """)
        conn.close()
        app.logger.info("DB init OK: api_logs table is ready")
    except Exception as e:
        # Важно: не роняем API, просто пишем в лог.
        app.logger.exception(f"DB init failed: {e}")


def log_event(endpoint: str, method: str, status_code: int, payload: dict | None = None):
    """Пишет событие в Postgres. Если БД недоступна — не ломаем API."""
    try:
        conn = get_db_conn()
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO api_logs (endpoint, method, status_code, payload)
                    VALUES (%s, %s, %s, %s);
                    """,
                    (endpoint, method, int(status_code), Json(payload or {}))
                )
        conn.close()
    except Exception as e:
        app.logger.exception(f"DB log_event failed: {e}")


def categorize(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()

    images = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
    code = {".py", ".js", ".ts", ".java", ".go", ".rs", ".cpp", ".c", ".cs", ".html", ".css"}
    docs = {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf"}

    if ext in images:
        return "images"
    if ext in code:
        return "code"
    if ext in docs:
        return "documents"
    return "other"


@app.get("/status")
def status():
    # Считаем файлы
    downloads_files = [f for f in os.listdir(DOWNLOADS_DIR) if os.path.isfile(os.path.join(DOWNLOADS_DIR, f))]
    organized_files = []
    categories_count = {}

    if os.path.exists(ORGANIZED_DIR):
        for root, _, files in os.walk(ORGANIZED_DIR):
            for f in files:
                organized_files.append(f)
                cat = os.path.basename(root)  # имя папки категории
                categories_count[cat] = categories_count.get(cat, 0) + 1

    data = {
        "categories": categories_count,
        "downloads_count": len(downloads_files),
        "organized_count": len(organized_files),
    }

    log_event("/status", "GET", 200, data)
    return jsonify(data), 200


@app.post("/organize")
def organize():
    organized = []
    errors = []

    files = [f for f in os.listdir(DOWNLOADS_DIR) if os.path.isfile(os.path.join(DOWNLOADS_DIR, f))]

    for filename in files:
        src = os.path.join(DOWNLOADS_DIR, filename)
        category = categorize(filename)
        dst_dir = os.path.join(ORGANIZED_DIR, category)
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, filename)

        try:
            shutil.move(src, dst)
            organized.append({"filename": filename, "category": category})
        except Exception as e:
            errors.append({"filename": filename, "error": str(e)})

    resp = {"organized": organized, "errors": errors}
    status_code = 200 if not errors else 207

    log_event("/organize", "POST", status_code, resp)
    return jsonify(resp), status_code


# Инициализация БД на старте контейнера
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
