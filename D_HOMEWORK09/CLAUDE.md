# CLAUDE.md — 9주차 Flask/SQLite 주소록

AI 도우미가 이 프로젝트를 수정할 때 지킬 규칙입니다.

## 구조
- `app.py`: `create_app(test_config=None)` 팩토리, 라우트, 서버 측 검증, CSRF 확인. 모듈 끝에 `app = create_app()`.
- `db.py`: `g`에 요청별 연결 저장, `teardown_appcontext`로 닫기, `flask --app app init-db` 명령.
- `templates/`: `base.html`, `index.html`, `form.html`, `delete_confirm.html`, `404.html`.
- `static/style.css`: 외부 CDN 없이 직접 작성한 스타일.
- `tests/test_app.py`: pytest. 임시 DB(`tmp_path`)만 사용.

## 반드시 지킬 것
- SQL은 항상 `?` 바인딩. 문자열 포매팅으로 SQL을 만들지 않는다. UPDATE/DELETE에는 `WHERE id = ?`를 반드시 넣는다.
- 검색은 `escape_like()` 후 `LIKE ? ESCAPE '\'`. `%`, `_`, `\`는 문자 그대로 검색되어야 한다.
- 템플릿에서 `|safe`, `Markup` 사용 금지. Jinja 자동 이스케이프에 맡긴다.
- 모든 POST 폼에 `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`를 넣는다. 토큰이 틀리면 400.
- 삭제는 `POST /delete/<id>`만. 확인 화면은 `GET /delete-confirm/<id>`.
- 스키마는 `CREATE TABLE IF NOT EXISTS`만. `DROP TABLE` 금지(재실행해도 데이터 보존).
- 앱 import나 `create_app()`만으로 DB 파일을 만들지 않는다. DB 생성은 `init-db`가 담당.
- 개발 서버는 `127.0.0.1:5009`, `debug=False`.
- 로그인, 사용자 관리, 외부 전송, 외부 CDN 등 범위 밖 기능은 추가하지 않는다.

## 검증 규칙
- 이름: 필수, 앞뒤 공백 제거 후 30자 이하.
- 전화번호: 필수, 숫자와 하이픈만, 숫자 1개 이상.
- 이메일: 선택, 입력한 경우만 기본 형식(`x@y.z`) 검사.
- 실패 시 상태코드 400, 입력값 유지, 필드 아래 한글 오류 메시지.

## 테스트
```
python -m pytest
```
테스트는 `create_app({"TESTING": True, "DATABASE": <tmp_path 파일>})`와 `init-db`를 쓰므로 실제 `instance/addressbook.db`를 건드리지 않는다. 기능을 바꾸면 테스트도 함께 고친다.
