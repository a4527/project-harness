# 모듈

모듈별 생성 파일은 `render.py --explain-preset <preset>`으로 본다. 정의는 `modules.json`에 있다. 여기에는 **켤지 판단하는 기준**만 둔다.

## 항상 켜짐

| 모듈 | 하는 일 |
| --- | --- |
| core | AGENTS.md(작업 순서·문서 지도·위험한 작업·환경 함정), CLAUDE.md(`@AGENTS.md`), README, `.editorconfig`, `.gitattributes`, `.gitignore`(`.env`·`.tools/`와 스택별 항목. 기존 줄은 두고 없는 줄만 추가). 공개 저장소면 SECURITY.md |
| githooks | pre-commit(main 직접 커밋·5MB 초과 파일·민감 파일명·Gitleaks), commit-msg(Conventional Commits), pre-push(전체 이력 Gitleaks), 버전·체크섬 고정 Gitleaks 설치 스크립트 |
| verify | `scripts/verify.py` + `.harness/verify.toml`. 변경 경로에 맞는 검사만 실행하고 CI도 같은 설정을 쓴다 |

## 문서 모듈

| 모듈 | 켜는 기준 | 끄는 기준 |
| --- | --- | --- |
| tasks | 작업이 며칠 이상 이어진다 | 하루짜리 스크립트 |
| decisions | 거의 항상. 나중에 "왜 이렇게 했지?"를 막는다 | 일회성 실험 |
| adr | 팀이거나, 대안 비교가 큰 결정이 자주 있다 | 혼자 하는 작은 프로젝트(DECISIONS의 짧은 결정으로 충분) |
| product | 사용자에게 약속하는 기능·제약이 있다. 사용자가 여러 단계·분기를 거치는 흐름이 있으면 `product_flows` 플래그로 유스케이스·사용 흐름 문서(`docs/product/USE_CASES.md`)를 더한다 | 내부 도구·라이브러리 |
| design | 구성 요소가 여러 개이고 경계·흐름을 설명해야 한다. API·데이터 하위 문서는 플래그로 고른다 | 파일 몇 개짜리 |
| conventions | 도메인 용어가 많거나 이름이 자주 헷갈린다(이름 규칙 + 용어집) | 용어가 일반적인 프로젝트 |
| progress | 혼자 몇 달 이상, 세션이 자주 끊긴다. PROGRESS(다음 세션 시작점) + worklog + `wrapup` 스킬 | 짧은 프로젝트(TASKS로 충분) |
| changelog | 사용자·고객이 변경을 알아야 한다 | 배포가 없다 |
| ops | 실제 배포·운영을 한다. RUNBOOK + TROUBLESHOOTING | 로컬에서만 돈다 |
| proposals | 승인 전 후보 비교가 잦다 | 결정을 혼자 바로 내린다 |
| eval | LLM·ML 품질을 측정·비교한다 | 결정적 코드뿐 |

## 도구 모듈

| 모듈 | 켜는 기준 |
| --- | --- |
| doc-lint | 문서 모듈이 3개 이상이면 자동. 링크·anchor·DEC 참조·ADR 링크·TASK ID/상태를 검사 |
| github | GitHub를 쓴다. PR 템플릿, CI(`checks`), 비밀값 스캔, Dependabot, 브랜치 보호 스크립트(실행은 확인 후) |
| claude-hooks | Claude Code를 쓴다. 위험 명령 deny/ask, 세션 시작 시 브랜치·진행 중 작업·다음 세션 시작점 주입 |

## 모듈 간 관계

- `adr`는 `decisions`를 필요로 한다(자동 포함). ADR 번호는 DEC 번호와 같게 둔다(`scripts/new.py decision --adr`).
- `tasks`·`decisions`가 있으면 `scripts/new.py`가 생긴다. 번호를 사람이 고르지 않게 한다.
- `progress`의 `wrapup` 스킬은 `.agents/skills/wrapup/`(Codex)에 두고 `.claude/skills/wrapup`(Claude)이 링크한다.
