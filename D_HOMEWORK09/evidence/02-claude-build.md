요청한 파일을 모두 현재 폴더(`D_HOMEWORK09`)에 만들었습니다. 다만 **pytest와 서버는 한 번도 실행하지 않았고 브라우저 확인도 하지 않았습니다.** 코드를 직접 읽으면서 맞지 않는 부분만 고쳤습니다(작은따옴표가 이스케이프되는 flash 문구, Windows 상대경로 비교, 정렬 테스트에 flash 문구가 섞이는 문제).

**만든 파일:** `app.py`, `db.py`, `templates/` 5개, `static/style.css`, `tests/test_app.py`, `requirements.txt`, `.gitignore`, `CLAUDE.md`, `README.md`

**중요 설계**
- **DB 경로:** 기본값은 `instance/addressbook.db`이고, 우선순위는 `test_config` > `ADDRESSBOOK_DATABASE` > 기본값입니다. 상대경로는 실행 위치가 아니라 프로젝트 폴더 기준으로 바꿉니다.
- **DB 생성 시점:** import나 `create_app()`만으로는 DB를 만들지 않습니다. DB 파일이 없으면 init-db를 먼저 실행하라는 오류를 냅니다.
- **init-db:** `IF NOT EXISTS`만 써서 다시 실행해도 기존 연락처가 남습니다.
- **쓰기 작업:** `with conn:` 트랜잭션으로 처리하고, 연결은 `g`와 teardown으로 닫습니다.
- **검색:** `%`, `_`, `\`를 이스케이프한 뒤 `LIKE ? ESCAPE '\'`로 바인딩합니다. 수정·삭제 SQL은 모두 `WHERE id = ?`입니다.
- **CSRF:** `before_request`에서 모든 POST의 토큰을 `compare_digest`로 비교하고, 맞지 않으면 400입니다.
- **수정·삭제 링크의 aria-label:** 이름이 같은 연락처도 구별되도록 "이름(전화) 연락처 수정/삭제" 형식입니다.
- **테스트:** `tmp_path` 임시 DB를 쓰고, fixture에서 init-db를 실행하며, CSRF 토큰은 정규식으로 꺼냅니다. 요청한 항목 외에 수정 실패 시 DB 미변경과 상대경로 처리도 확인합니다.

`python -m pytest`를 직접 실행해서 결과를 확인해 주세요.
