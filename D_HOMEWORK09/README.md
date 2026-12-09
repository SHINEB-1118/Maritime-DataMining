# 9주차 Flask + SQLite 주소록

이름, 전화번호, 이메일, 주소, 메모를 저장하는 간단한 주소록 웹 앱입니다.
연락처 목록(가나다순)과 검색, 추가, 수정, 삭제(확인 화면 거침)를 할 수 있습니다.

제공된 ZIP에는 교안만 있어 새 프로젝트를 구현했습니다. 로그인된 Claude Code로 계획 → 구현 → 실제 테스트 실패와 표 배치 문제 수정의 반복을 수행했습니다. 자동 검사 27개가 통과했고, 실제 브라우저에서 등록·수정·검색·오류 안내·삭제 확인 및 취소·360px 배치를 검증했습니다.

- [문제점과 수정 이유](ISSUES.md)
- [실행·검증 결과](VERIFICATION.md)
- [Claude Code 실제 요청과 응답](evidence/00-task-and-prompts.md)
- [본인이 직접 반복할 연습과 기록표](PRACTICE.md)

이 자료는 사용자의 요청에 따른 AI 보조 실습 기록입니다. 학생 본인이 직접 반복해서 익혔다는 기록은 별도로 작성해야 합니다. 기존 저장소의 `D_HOMEWORK09.ipynb`와 별도의 폴더에 자료를 추가했습니다.

## 핵심 증적

![Claude Code 반복 수정 응답을 확인한 VS Code](screenshots/08-vscode-claude-repeat.png)

![27개 자동 검사 결과를 확인한 VS Code](screenshots/09-vscode-verification.png)

![수정 후 실제 주소록 실행 화면](screenshots/06-browser-list-after-fix.jpg)

![서버 입력 검증과 입력값 보존](screenshots/04-browser-validation.jpg)

## 폴더 구조

```
app.py               # create_app(), 라우트, 입력 검증, CSRF 확인
db.py                # SQLite 연결 관리, init-db 명령
templates/           # base, index, form, delete_confirm, 404
static/style.css     # 화면 스타일 (외부 CDN 없음)
tests/test_app.py    # pytest 테스트
requirements.txt
```

## 1. 설치

Python 3.10 이상을 준비하세요.

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

가상환경 활성화 스크립트를 실행할 수 없다면 활성화 대신 `.venv\Scripts\python.exe -m pip install -r requirements.txt`처럼 가상환경의 Python을 직접 실행하면 됩니다. DB 초기화는 `.venv\Scripts\python.exe -m flask --app app init-db`, 앱 실행은 `.venv\Scripts\python.exe app.py`, 테스트는 `.venv\Scripts\python.exe -m pytest -v`로 실행할 수 있습니다.

**Mac (터미널)**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## 2. 데이터베이스 초기화

앱을 import하기만 해서는 DB가 만들어지지 않습니다. 처음 한 번 아래 명령을 실행하세요.

```
flask --app app init-db
```

- 기본 위치: `instance/addressbook.db`
- `CREATE TABLE IF NOT EXISTS`를 사용하므로 다시 실행해도 기존 연락처는 지워지지 않습니다.
- 다른 위치를 쓰려면 환경변수 `ADDRESSBOOK_DATABASE`를 설정하세요. 상대 경로는 프로젝트 폴더 기준입니다.

```powershell
# Windows PowerShell
$env:ADDRESSBOOK_DATABASE = "instance\practice.db"
```

```bash
# Mac
export ADDRESSBOOK_DATABASE=instance/practice.db
```

## 3. 실행

```
python app.py
```

브라우저에서 <http://127.0.0.1:5009> 를 엽니다. (debug 모드는 꺼져 있습니다.)

`flask --app app run --port 5009`로 실행해도 됩니다.

### SECRET_KEY

환경변수 `SECRET_KEY`가 없으면 실행할 때마다 임의의 키를 만듭니다(로컬 개발용).
이 경우 서버를 다시 켜면 세션과 CSRF 토큰이 초기화되므로, 열려 있던 폼은 새로고침 후 제출하세요.

## 4. 테스트

```
python -m pytest
```

테스트는 pytest의 `tmp_path`에 임시 DB를 만들어 쓰므로 `instance/addressbook.db`의 데이터에 영향을 주지 않습니다.
주요 확인 항목: 목록/등록/정렬/수정/삭제, 삭제 GET 405, 없는 id 404, 이름·전화 검색,
잘못된 입력 400 및 입력 유지, SQL 인젝션 검색, XSS 이스케이프, `%`·`_`·`\` 문자 그대로 검색,
`init-db` 재실행 시 데이터 보존, CSRF 토큰 거부, 테스트 DB 격리.

## 입력 규칙

| 항목 | 규칙 |
| --- | --- |
| 이름 | 필수, 앞뒤 공백 제거 후 30자 이하 |
| 전화번호 | 필수, 숫자와 하이픈(-)만, 숫자 1개 이상 |
| 이메일 | 선택, 입력하면 `이름@도메인.최상위` 형식 |
| 주소, 메모 | 선택 |

잘못 입력하면 400 응답과 함께 입력한 값이 폼에 그대로 남고, 각 칸 아래 한글 안내가 표시됩니다.

## 보안 포인트 (수업 내용)

- SQL은 모두 `?` 바인딩, 수정/삭제는 `WHERE id = ?`.
- 검색어의 `%`, `_`, `\`는 이스케이프한 뒤 `LIKE ? ESCAPE '\'`로 검색합니다.
- 화면 출력은 Jinja 자동 이스케이프(`|safe` 사용 안 함).
- 모든 POST 폼에 세션 기반 hidden CSRF 토큰(`secrets.token_urlsafe` 발급, `secrets.compare_digest` 비교).
- 삭제는 POST로만 처리하며, 먼저 확인 화면을 보여 줍니다.
