import os
import re
import sqlite3
import sys

import pytest

# tests/ 폴더에서 실행해도 프로젝트 루트의 app.py를 import할 수 있게 한다.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402

TOKEN_RE = re.compile(r'name="csrf_token" value="([^"]+)"')


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE": str(tmp_path / "test_addressbook.db"),
            "SECRET_KEY": "test-secret",
        }
    )
    result = app.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0, result.output
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def get_token(client, url="/add"):
    """폼 페이지 HTML에서 hidden CSRF 토큰을 정규식으로 꺼낸다."""
    response = client.get(url)
    match = TOKEN_RE.search(response.get_data(as_text=True))
    assert match, f"{url} 페이지에 CSRF 토큰이 없습니다."
    return match.group(1)


def query(app, sql, params=()):
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def count(app):
    return query(app, "SELECT COUNT(*) AS n FROM contacts")[0]["n"]


def add_contact(client, **fields):
    data = {"name": "홍길동", "phone": "010-1234-5678", "email": "", "address": "", "memo": ""}
    data.update(fields)
    data["csrf_token"] = get_token(client)
    return client.post("/add", data=data)


def test_index_empty(client):
    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "전체 연락처 0명" in html
    assert "아직 등록된 연락처가 없습니다." in html


def test_add_and_sorted_by_name(app, client):
    assert client.get("/add").status_code == 200
    for name in ["하늘", "가람", "나래"]:
        response = add_contact(client, name=name)
        assert response.status_code == 302
    assert count(app) == 3

    response = client.get("/")
    html = response.get_data(as_text=True)
    assert "나래 연락처를 추가했습니다." in html
    assert "전체 연락처 3명" in html
    table = html[html.index("<tbody>"):]  # flash 문구를 빼고 표 안에서만 순서 확인
    assert table.index("가람") < table.index("나래") < table.index("하늘")


def test_add_strips_and_saves_all_fields(app, client):
    add_contact(
        client,
        name="  홍길동  ",
        phone=" 02-123-4567 ",
        email="hong@example.com",
        address="서울시 종로구",
        memo="동아리 선배",
    )
    row = query(app, "SELECT * FROM contacts")[0]
    assert row["name"] == "홍길동"
    assert row["phone"] == "02-123-4567"
    assert row["email"] == "hong@example.com"
    assert row["address"] == "서울시 종로구"
    assert row["memo"] == "동아리 선배"
    assert row["created_at"]


def test_edit_shows_existing_values_and_updates(app, client):
    add_contact(client, name="홍길동", phone="010-1111-2222", email="hong@example.com")
    contact_id = query(app, "SELECT id FROM contacts")[0]["id"]

    response = client.get(f"/edit/{contact_id}")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'value="홍길동"' in html
    assert 'value="010-1111-2222"' in html
    assert 'value="hong@example.com"' in html

    response = client.post(
        f"/edit/{contact_id}",
        data={
            "name": "홍길순",
            "phone": "010-3333-4444",
            "email": "",
            "address": "부산시",
            "memo": "수정됨",
            "csrf_token": get_token(client, f"/edit/{contact_id}"),
        },
    )
    assert response.status_code == 302
    row = query(app, "SELECT * FROM contacts WHERE id = ?", (contact_id,))[0]
    assert (row["name"], row["phone"], row["email"], row["address"], row["memo"]) == (
        "홍길순",
        "010-3333-4444",
        "",
        "부산시",
        "수정됨",
    )
    assert count(app) == 1


def test_delete_by_post(app, client):
    add_contact(client)
    contact_id = query(app, "SELECT id FROM contacts")[0]["id"]
    token = get_token(client, f"/delete-confirm/{contact_id}")

    response = client.post(f"/delete/{contact_id}", data={"csrf_token": token})
    assert response.status_code == 302
    assert count(app) == 0


def test_delete_get_not_allowed(app, client):
    add_contact(client)
    contact_id = query(app, "SELECT id FROM contacts")[0]["id"]
    assert client.get(f"/delete/{contact_id}").status_code == 405
    assert count(app) == 1


def test_delete_confirm_and_cancel_keeps_data(app, client):
    add_contact(client, name="김보존")
    contact_id = query(app, "SELECT id FROM contacts")[0]["id"]

    response = client.get(f"/delete-confirm/{contact_id}")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "김보존" in html
    assert f'action="/delete/{contact_id}"' in html
    assert '<a class="btn btn-secondary" href="/">취소</a>' in html

    # 확인 화면을 보고 취소 링크(목록)로 돌아가도 데이터는 그대로다.
    assert client.get("/").status_code == 200
    assert count(app) == 1


def test_aria_labels_distinguish_contacts(client):
    add_contact(client, name="이몽룡", phone="010-1000-0001")
    add_contact(client, name="이몽룡", phone="010-1000-0002")
    html = client.get("/").get_data(as_text=True)
    assert 'aria-label="이몽룡(010-1000-0001) 연락처 수정"' in html
    assert 'aria-label="이몽룡(010-1000-0002) 연락처 삭제"' in html


def test_missing_id_returns_404(client):
    token = get_token(client)
    assert client.get("/edit/999").status_code == 404
    assert client.get("/delete-confirm/999").status_code == 404
    data = {"name": "a", "phone": "1", "csrf_token": token}
    assert client.post("/edit/999", data=data).status_code == 404
    assert client.post("/delete/999", data={"csrf_token": token}).status_code == 404
    assert "페이지를 찾을 수 없습니다" in client.get("/edit/999").get_data(as_text=True)


def tbody_of(html):
    """검색창 placeholder 등을 빼고 결과 표의 <tbody> 부분만 돌려준다."""
    assert "<tbody>" in html, "검색 결과 표가 없습니다."
    return html[html.index("<tbody>"):html.index("</tbody>")]


def test_search_by_name_and_phone(client):
    add_contact(client, name="홍길동", phone="010-1111-2222")
    add_contact(client, name="성춘향", phone="010-9999-8888")

    html = client.get("/?q=춘향").get_data(as_text=True)
    assert "검색 결과 1명" in html
    rows = tbody_of(html)
    assert "성춘향" in rows and "010-9999-8888" in rows
    assert "홍길동" not in rows and "010-1111-2222" not in rows

    html = client.get("/?q=1111").get_data(as_text=True)
    assert "검색 결과 1명" in html
    rows = tbody_of(html)
    assert "홍길동" in rows and "010-1111-2222" in rows
    assert "성춘향" not in rows and "010-9999-8888" not in rows

    html = client.get("/?q=없는사람").get_data(as_text=True)
    assert "검색 결과가 없습니다." in html


@pytest.mark.parametrize(
    "fields, message, kept",
    [
        ({"name": "   "}, "이름을 입력하세요.", 'value="서울시 마포구"'),
        ({"phone": "abc"}, "전화번호는 숫자와 하이픈(-)만", 'value="abc"'),
        ({"phone": "---"}, "숫자가 1개 이상", 'value="---"'),
        ({"phone": ""}, "전화번호를 입력하세요.", 'value="서울시 마포구"'),
        ({"name": "가" * 31}, "이름은 30자 이하로", 'value="' + "가" * 31 + '"'),
        ({"email": "not-an-email"}, "이메일 형식이 올바르지 않습니다.", 'value="not-an-email"'),
    ],
)
def test_invalid_input_rejected_and_kept(app, client, fields, message, kept):
    data = {
        "name": "홍길동",
        "phone": "010-1234-5678",
        "email": "",
        "address": "서울시 마포구",
        "memo": "입력 유지 확인",
    }
    data.update(fields)
    data["csrf_token"] = get_token(client)

    response = client.post("/add", data=data)
    html = response.get_data(as_text=True)
    assert response.status_code == 400
    assert message in html
    assert kept in html
    assert "입력 유지 확인" in html
    assert count(app) == 0


def test_invalid_edit_keeps_db_unchanged(app, client):
    add_contact(client, name="홍길동", phone="010-1234-5678")
    contact_id = query(app, "SELECT id FROM contacts")[0]["id"]
    response = client.post(
        f"/edit/{contact_id}",
        data={"name": "", "phone": "abc", "csrf_token": get_token(client, f"/edit/{contact_id}")},
    )
    assert response.status_code == 400
    assert 'value="abc"' in response.get_data(as_text=True)
    row = query(app, "SELECT name, phone FROM contacts WHERE id = ?", (contact_id,))[0]
    assert (row["name"], row["phone"]) == ("홍길동", "010-1234-5678")


def test_sql_injection_search_returns_nothing(app, client):
    add_contact(client)
    for q in ["' OR '1'='1", "'; DROP TABLE contacts; --"]:
        response = client.get("/", query_string={"q": q})
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "검색 결과 0명" in html
        assert "검색 결과가 없습니다." in html
    assert count(app) == 1


def test_xss_is_escaped(client):
    add_contact(client, name="<script>alert(1)</script>", memo="<b>굵게</b>")
    html = client.get("/").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<b>굵게</b>" not in html
    assert "&lt;b&gt;굵게&lt;/b&gt;" in html


@pytest.mark.parametrize(
    "q, expected",
    [("%", "50%회원"), ("_", "김_철수"), ("\\", "역\\슬래시")],
)
def test_search_wildcards_are_literal(client, q, expected):
    for name in ["김_철수", "김철수", "50%회원", "50회원", "역\\슬래시"]:
        add_contact(client, name=name)
    html = client.get("/", query_string={"q": q}).get_data(as_text=True)
    assert "검색 결과 1명" in html
    assert expected in html


def test_init_db_is_not_destructive(app, client):
    add_contact(client, name="남아있기")
    result = app.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0
    assert "기존 연락처는 유지됩니다" in result.output
    assert count(app) == 1
    assert query(app, "SELECT name FROM contacts")[0]["name"] == "남아있기"


def test_csrf_missing_or_wrong_token_rejected(app, client):
    data = {"name": "토큰없음", "phone": "010-0000-0000"}
    assert client.post("/add", data=data).status_code == 400
    get_token(client)  # 세션에 진짜 토큰이 생긴 뒤에도
    assert client.post("/add", data={**data, "csrf_token": "wrong"}).status_code == 400
    assert count(app) == 0

    add_contact(client)
    contact_id = query(app, "SELECT id FROM contacts")[0]["id"]
    assert client.post(f"/delete/{contact_id}", data={"csrf_token": "wrong"}).status_code == 400
    assert client.post(
        f"/edit/{contact_id}", data={**data, "csrf_token": "wrong"}
    ).status_code == 400
    assert count(app) == 1
    assert query(app, "SELECT name FROM contacts")[0]["name"] == "홍길동"


def test_test_database_is_isolated(app, client, tmp_path, monkeypatch):
    assert app.config["DATABASE"] == str(tmp_path / "test_addressbook.db")
    add_contact(client)
    assert count(app) == 1

    # 테스트 설정이 환경변수보다 우선한다.
    monkeypatch.setenv("ADDRESSBOOK_DATABASE", str(tmp_path / "env.db"))
    other = create_app({"TESTING": True, "DATABASE": str(tmp_path / "other.db")})
    assert other.config["DATABASE"] == str(tmp_path / "other.db")


def test_env_database_and_no_db_on_create(tmp_path, monkeypatch):
    env_db = tmp_path / "from_env.db"
    monkeypatch.setenv("ADDRESSBOOK_DATABASE", str(env_db))
    app = create_app()
    assert app.config["DATABASE"] == str(env_db)
    # create_app()만으로는 DB 파일을 만들지 않는다. init-db가 만든다.
    assert not env_db.exists()
    app.test_cli_runner().invoke(args=["init-db"])
    assert env_db.exists()


def test_relative_database_path_is_project_based(monkeypatch):
    monkeypatch.delenv("ADDRESSBOOK_DATABASE", raising=False)
    app = create_app({"DATABASE": "instance/relative.db"})
    assert os.path.isabs(app.config["DATABASE"])
    assert app.config["DATABASE"] == os.path.abspath(
        os.path.join(app.root_path, "instance", "relative.db")
    )
