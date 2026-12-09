"""SQLite 연결 관리와 init-db 명령."""
import os
import sqlite3

import click
from flask import current_app, g
from flask.cli import with_appcontext

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    email      TEXT NOT NULL DEFAULT '',
    address    TEXT NOT NULL DEFAULT '',
    memo       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_contacts_name ON contacts (name);
"""


def _connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def get_db():
    """요청마다 하나의 연결을 g에 저장해 재사용한다."""
    if "db" not in g:
        path = current_app.config["DATABASE"]
        if not os.path.exists(path):
            raise RuntimeError(
                f"데이터베이스 파일이 없습니다: {path}\n"
                "먼저 'flask --app app init-db'를 실행하세요."
            )
        g.db = _connect(path)
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """테이블이 없을 때만 만든다. 기존 연락처는 지우지 않는다."""
    path = current_app.config["DATABASE"]
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    conn = _connect(path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
    return path


@click.command("init-db")
@with_appcontext
def init_db_command():
    """주소록 테이블을 만든다(재실행해도 기존 데이터 보존)."""
    path = init_db()
    click.echo(f"데이터베이스 준비 완료: {path} (기존 연락처는 유지됩니다)")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
