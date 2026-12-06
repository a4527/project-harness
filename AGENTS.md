# project-harness 에이전트 안내

프로젝트 성격을 물어 필요한 문서·hook·스크립트만 만드는 에이전트 스킬(Claude Code·Codex 공통).

이 파일은 Claude Code·Codex 등 모든 코딩 에이전트가 읽는 단일 기준이다. `<!-- harness:... -->` 구간은 project-harness가 관리하므로 그 밖에 적는다.

## 제품 불변식

어떤 작업에서도 깨지면 안 되는 조건이다. 충돌하는 요청을 받으면 구현하지 말고 먼저 알린다.

- 같은 프로필이면 같은 결과가 나온다. 파일 내용은 `render.py`와 템플릿이 정하고, 모델이 즉석에서 쓰지 않는다.
- 사용자 저장소의 기존 파일을 덮어쓰지 않는다. seed는 건너뛰고, managed는 `harness` 구간만, tool은 하네스가 쓴 그대로일 때만 바꾼다.
- 스킬과 생성물은 Python 3.11+ 표준 라이브러리만 쓴다. 생성된 스크립트는 넓은 ruff 규칙(`pyproject.toml`)을 통과한다.
- Claude Code와 Codex가 같은 내용을 읽는다. 공통 규칙은 AGENTS.md에, 도구 전용은 CLAUDE.md나 선택 모듈에만 둔다.

<!-- harness:begin verify -->
## 개발 환경과 검증

- 검증: `python3 scripts/verify.py`가 `origin/main` 대비 변경 경로에 맞는 검사를 골라 실행한다. `--list`는 실행 없이 명령만, `--all`은 전체를 돌린다. 검사 그룹은 `.harness/verify.toml`에 있고 CI도 같은 파일을 쓴다.
- 도구가 없어 건너뛴 그룹은 완료 근거로 쓰지 않는다. 실행하지 않은 검증은 실행하지 않았다고 보고한다.
<!-- harness:end verify -->

<!-- harness:begin workflow -->
## 작업 순서

1. **계획:** 해당 TASK ID와 수용 기준, 영향받는 문서(아래 문서 지도)를 확인한다. 새 결정이 필요하면 결정 논의 규칙을 먼저 따른다.
2. **구현:** `main`에서 `type/kebab-case` 브랜치(`feature/`, `fix/`, `docs/`, `refactor/`, `test/`, `chore/`)를 만들어 작업한다. `main`에 직접 커밋하지 않는다.
3. **검증:** `scripts/verify.py`를 통과시킨다.
4. **셀프 리뷰:** 커밋 전에 diff 전체를 제품 불변식·수용 기준과 대조하고, 빠진 테스트와 비밀값 노출을 확인한다.
5. **문서 동기화:** 아래 "변경과 함께 갱신할 문서" 표대로 같은 변경에서 갱신한다.
6. **커밋:** Conventional Commits(`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`)로, 하나의 검토 가능한 관심사마다 나눈다.
<!-- harness:end workflow -->

<!-- harness:begin docs -->
## 문서 지도

필요한 문서만 연다. 문서는 **답하는 질문**으로 나뉘며, 같은 내용을 여러 문서에 복사하지 않고 짧은 요약과 링크만 둔다.

| 질문 | 문서 |
| --- | --- |
| 프로젝트 소개·설치·실행 | [README.md](README.md) |
| 무슨 작업이 남았고 무엇을 확인해야 완료인가 | [TASKS.md](docs/TASKS.md) |
| 무엇이 언제 결정됐고 지금 유효한가 | [DECISIONS.md](docs/DECISIONS.md) |

### 변경과 함께 갱신할 문서

| 이런 변경이면 | 같은 PR에서 갱신 |
| --- | --- |
| 설치·실행 방법 | `README.md` |
| 검사 명령·검사 경로 | `.harness/verify.toml`(CI가 같은 파일을 쓴다) |
| 작업 상태·수용 기준 | `docs/TASKS.md` |
| 오래 유지될 선택과 그 이유 | `docs/DECISIONS.md` |

- 코드와 문서가 충돌하면 실행 가능한 코드(스키마·Contract·테스트)를 기준으로 보고, 같은 변경에서 문서를 맞춘다. 단, 구현이 승인된 약속을 자동으로 대체하지는 않는다. 다르면 차이를 알린다.
- 링크·ID·상태값 같은 기계적 불일치는 `scripts/check_docs.py`가 잡는다. 사람과 에이전트는 내용의 불일치에 집중한다.
<!-- harness:end docs -->

<!-- harness:begin decisions -->
## 결정 논의 규칙

아키텍처·주요 기능·배포 방식·사용자 데이터처럼 영향이 큰 **새 결정**이나 기존 결정의 변경은 구현 전에 논의한다.

1. 관련된 기존 결정(`docs/DECISIONS.md`)과 근거를 확인한다.
2. 대안별 장단점과 비용·일정·사용자 경험·데이터·운영 영향을 구체적으로 제시한다.
3. 사용자와 이유까지 합의하고 **명시적 동의**를 받은 뒤에만 결정과 관련 문서·구현을 바꾼다.
4. 동의 전에는 충돌하지 않는 조사와 제안만 하고, 미확정안을 채택된 결정처럼 기록하지 않는다.

단순한 문구 정리나 기존 결정 안에서의 구현은 이 절차의 대상이 아니다. 최신 파일이라는 이유만으로 충돌을 덮어쓰지 않는다.
<!-- harness:end decisions -->

<!-- harness:begin records -->
## 기록 원칙

- 외부 자료는 관찰·추정·미확인을 구분하고 출처와 한계를 남긴다.
- 완료는 확인한 근거와 함께 표시한다. 측정 결과에는 조건과 한계를 남긴다.
<!-- harness:end records -->

<!-- harness:begin safety -->
## 위험한 작업

아래는 사용자의 명시적 요청 없이 실행하지 않는다.

- 강제 push(`git push --force`), `main` 브랜치 재작성, `git reset --hard`, `git clean -fdx`
- 홈·루트·저장소 전체를 지우는 `rm -rf`
- 실제 인프라·데이터 변경(`terraform apply/destroy`, 운영 DB 쓰기, 배포)
- `.env`·키·토큰 파일 읽기와 출력

커밋 전에는 스테이징된 파일과 diff를 확인한다. `.githooks/`가 main 직접 커밋, 대용량 파일, 민감 파일명, 비밀값(Gitleaks)을 막는다. 처음 clone하면 `git config --local core.hooksPath .githooks`와 `scripts/install_gitleaks.sh`를 실행한다. 검사 통과만으로 안전을 단정하지 말고 로그·출력의 비밀값 노출도 확인한다.
<!-- harness:end safety -->

## 환경 함정

에이전트가 반복해서 걸린 환경 문제와 해결법을 쌓는다.

- `templates/`의 `.py`는 `{{default_branch}}` 같은 자리표시자를 문자열 안에만 둔다. 그래야 ruff와 테스트가 템플릿 파일을 그대로 검사할 수 있다.
- `ruff check --fix`가 `tests/helpers.py`의 재노출 import를 지울 수 있다. `__all__`을 유지한다.
