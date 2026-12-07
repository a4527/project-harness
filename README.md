# project-harness

프로젝트 성격을 물어 **필요한 문서·hook·스크립트만** 만드는 에이전트 스킬. Claude Code와 Codex가 같은 스킬과 같은 생성 결과(AGENTS.md 중심)를 쓴다.

큰 프로젝트에서 검증한 문서 기반 AI 개발 워크플로를 일반화했다. 다만 작은 프로젝트에서 문서가 코드보다 커지지 않게, 기본은 문서 2~3개로 시작하고 필요할 때 모듈을 더한다.

## 설치

```bash
./install.sh            # ~/.claude/skills, ~/.agents/skills에 symlink
./install.sh --uninstall
```

## 사용

에이전트에게 "이 프로젝트에 하네스 설정해줘"처럼 요청하면 스킬이 다음 순서로 진행한다.

1. 저장소를 감지한다(스택, 검사 명령, GitHub 여부).
2. 모르는 것만 묻는다(최대 7개).
3. 프리셋을 추천하고 만들 파일을 보여준 뒤 확인받는다.
4. 생성한다. 기존 파일은 덮어쓰지 않는다.

이미 설정한 저장소에서는 "ADR 모듈 추가해줘", "하네스 점검해줘"처럼 요청한다.

## 프리셋

| 프리셋 | 대상 | 문서 |
| --- | --- | --- |
| small | 혼자 짧게, 라이브러리·CLI | AGENTS.md, TASKS, DECISIONS |
| service | 웹·API 서비스 | + PRD(필요하면 유스케이스·사용 흐름), DESIGN, CONVENTIONS, CHANGELOG, GitHub CI |
| full | 팀 또는 장기 운영 | + ADR, PROGRESS·worklog·wrapup, RUNBOOK, 제안, 품질 측정, Claude hook |

모든 프리셋에 git hook(main 직접 커밋·대용량·민감 파일·Gitleaks·커밋 메시지)과 `scripts/verify.py`가 들어간다. 모듈 목록과 켜는 기준은 [references/modules.md](skills/project-harness/references/modules.md)에 있다.

직접 실행할 수도 있다.

```bash
python3 skills/project-harness/scripts/render.py --explain-preset service
python3 skills/project-harness/scripts/detect.py /path/to/repo
python3 skills/project-harness/scripts/render.py --profile profile.json --target /path/to/repo --dry-run
```

## 구조

```
skills/project-harness/
  SKILL.md            # 에이전트가 따르는 흐름
  modules.json        # 모듈·프리셋 정의
  references/         # 인터뷰, 모듈 기준, MCP 추천
  scripts/            # detect.py, render.py (Python 3.11+ 표준 라이브러리)
  templates/          # 모듈별 템플릿(이 저장소의 문서가 아니다)
tests/                # 생성 결과·hook·스크립트 테스트
```

`templates/`의 문서는 대상 프로젝트에서 **켠 모듈만** 만들어진다. 루트에는 `AGENTS.md`·`CLAUDE.md`·`README.md`(공개 저장소면 `SECURITY.md`)만 생기고, 나머지 문서는 `docs/` 아래에 생긴다(예: `product` 모듈 → `docs/PRD.md`). 이 저장소 자신은 small 프리셋이라 `docs/`에 TASKS·DECISIONS만 있다.

## 개발

[AGENTS.md](AGENTS.md)를 따른다. 검증은 `python3 scripts/verify.py`.
