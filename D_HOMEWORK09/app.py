"""9주차 Flask + SQLite 주소록."""
import os
import re
import secrets

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import db
from db import get_db

FIELDS = ("name", "phone", "email", "address", "memo")
NAME_MAX = 30
PHONE_RE = re.compile(r"[0-9-]+")
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
CSRF_SESSION_KEY = "_csrf_token"


def validate_contact(form):
    """입력값을 strip해 돌려주고, 필드별 한글 오류 메시지를 모은다."""
    data = {field: form.get(field, "").strip() for field in FIELDS}
    errors = {}

    if not data["name"]:
        errors["name"] = "이름을 입력하세요."
    elif len(data["name"]) > NAME_MAX:
        errors["name"] = f"이름은 {NAME_MAX}자 이하로 입력하세요."

    if not data["phone"]:
        errors["phone"] = "전화번호를 입력하세요."
    elif not PHONE_RE.fullmatch(data["phone"]) or not any(
        ch.isdigit() for ch in data["phone"]
    ):
        errors["phone"] = "전화번호는 숫자와 하이픈(-)만 쓸 수 있고 숫자가 1개 이상 있어야 합니다."

    if data["email"] and not EMAIL_RE.fullmatch(data["email"]):
        errors["email"] = "이메일 형식이 올바르지 않습니다. 예: hong@example.com"

    return data, errors


def escape_like(text):
    """LIKE 와일드카드(%, _)와 이스케이프 문자(\\)를 문자 그대로 검색하게 만든다."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_contact_or_404(contact_id):
    contact = get_db().execute(
        "SELECT * FROM contacts WHERE id = ?", (contact_id,)
    ).fetchone()
    if contact is None:
        abort(404)
    return contact


def get_csrf_token():
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        # 환경값이 없으면 로컬 개발용으로 실행할 때마다 새 랜덤 키를 쓴다.
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.environ.get("ADDRESSBOOK_DATABASE")
        or os.path.join(app.instance_path, "addressbook.db"),
    )
    if test_config:
        app.config.update(test_config)

    # 상대 경로는 실행 위치(cwd)가 아니라 프로젝트 폴더 기준으로 고정한다.
    database = os.fspath(app.config["DATABASE"])
    if not os.path.isabs(database):
        database = os.path.abspath(os.path.join(app.root_path, database))
    app.config["DATABASE"] = database

    db.init_app(app)
    app.jinja_env.globals["csrf_token"] = get_csrf_token

    @app.before_request
    def check_csrf():
        if request.method != "POST":
            return
        sent = request.form.get("csrf_token", "")
        saved = session.get(CSRF_SESSION_KEY, "")
        if not sent or not saved or not secrets.compare_digest(
            sent.encode("utf-8"), saved.encode("utf-8")
        ):
            abort(400, description="보안 토큰이 없거나 올바르지 않습니다. 페이지를 새로고침한 뒤 다시 시도하세요.")

    @app.errorhandler(404)
    def not_found(error):
        return render_template("404.html"), 404

    @app.get("/")
    def index():
        q = request.args.get("q", "").strip()
        conn = get_db()
        total = conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
        if q:
            pattern = f"%{escape_like(q)}%"
            contacts = conn.execute(
                "SELECT * FROM contacts"
                " WHERE name LIKE ? ESCAPE '\\' OR phone LIKE ? ESCAPE '\\'"
                " ORDER BY name, id",
                (pattern, pattern),
            ).fetchall()
        else:
            contacts = conn.execute(
                "SELECT * FROM contacts ORDER BY name, id"
            ).fetchall()
        return render_template("index.html", contacts=contacts, total=total, q=q)

    @app.route("/add", methods=["GET", "POST"])
    def add():
        if request.method == "POST":
            data, errors = validate_contact(request.form)
            if errors:
                return (
                    render_template("form.html", mode="add", values=data, errors=errors),
                    400,
                )
            conn = get_db()
            with conn:
                conn.execute(
                    "INSERT INTO contacts (name, phone, email, address, memo)"
                    " VALUES (?, ?, ?, ?, ?)",
                    tuple(data[field] for field in FIELDS),
                )
            flash(f"{data['name']} 연락처를 추가했습니다.")
            return redirect(url_for("index"))
        return render_template("form.html", mode="add", values={}, errors={})

    @app.route("/edit/<int:contact_id>", methods=["GET", "POST"])
    def edit(contact_id):
        contact = get_contact_or_404(contact_id)
        if request.method == "POST":
            data, errors = validate_contact(request.form)
            if errors:
                return (
                    render_template(
                        "form.html", mode="edit", contact=contact, values=data, errors=errors
                    ),
                    400,
                )
            conn = get_db()
            with conn:
                conn.execute(
                    "UPDATE contacts SET name = ?, phone = ?, email = ?, address = ?, memo = ?"
                    " WHERE id = ?",
                    (*(data[field] for field in FIELDS), contact_id),
                )
            flash(f"{data['name']} 연락처를 수정했습니다.")
            return redirect(url_for("index"))
        values = {field: contact[field] for field in FIELDS}
        return render_template(
            "form.html", mode="edit", contact=contact, values=values, errors={}
        )

    @app.get("/delete-confirm/<int:contact_id>")
    def delete_confirm(contact_id):
        contact = get_contact_or_404(contact_id)
        return render_template("delete_confirm.html", contact=contact)

    @app.post("/delete/<int:contact_id>")
    def delete(contact_id):
        contact = get_contact_or_404(contact_id)
        conn = get_db()
        with conn:
            conn.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
        flash(f"{contact['name']} 연락처를 삭제했습니다.")
        return redirect(url_for("index"))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5009, debug=False)
