---
name: project-harness
description: 새 프로젝트나 기존 저장소에 문서 기반 AI 개발 워크플로(AGENTS.md·CLAUDE.md, 필요한 문서만, git hook, 비밀값 검사, 변경 경로 기반 검증, 문서 린트, GitHub CI)를 프로젝트 규모에 맞게 설정한다. 사용자가 "프로젝트 시작", "하네스 설정", "AGENTS.md 만들어줘", "에이전트 워크플로 세팅", "project harness", "문서 구조 잡아줘"라고 하거나, 이미 설정된 저장소에 모듈(ADR·운영 문서 등)을 추가하거나 하네스를 점검하려 할 때 사용한다.
---

# Project Harness

프로젝트 성격을 물어 **필요한 문서·hook·스크립트만** 만든다. 작은 프로젝트는 문서 2~3개로 시작하고, 커지면 모듈을 추가한다.

이 SKILL.md가 있는 디렉터리를 `<skill>`, 설정할 저장소를 `<target>`이라 부른다. 스크립트는 Python 3.11+ 표준 라이브러리만 쓴다.

## 원칙

- **문서는 직접 쓰지 않는다.** 파일은 `render.py`가 템플릿으로 만든다. 모델은 인터뷰 답(프로필)만 채운다. 그래야 같은 답에 같은 결과가 나온다.
- **기존 파일을 덮어쓰지 않는다.** `render.py`가 seed 문서는 건너뛰고, AGENTS.md 같은 managed 파일은 `<!-- harness:... -->` 구간만 바꾼다. 먼저 `--dry-run`으로 보여준다.
- **이미 아는 것은 묻지 않는다.** `detect.py`가 찾은 스택·검사 명령·GitHub 여부는 확인만 받는다.
- **외부에 영향을 주는 작업은 확인 후에만 한다:** GitHub 브랜치 보호 설정, push, 커밋.

## 모드 고르기

- `<target>/.harness/profile.json`이 **없으면** → [새로 설정](#새로-설정)
- **있고** 모듈을 더하거나 빼려면 → [모듈 추가·변경](#모듈-추가변경)
- **있고** 상태만 보려면 → [점검](#점검)

## 새로 설정

### 1. 감지

```bash
python3 <skill>/scripts/detect.py <target>
```

결과의 `stack`, `verify_groups`(검사 명령), `ci_setup`, `github`, `existing_docs`를 기억한다. 이미 문서가 많은 저장소면 어떤 문서가 하네스 모듈과 겹치는지 먼저 알린다.

### 2. 인터뷰

[references/interview.md](references/interview.md)의 질문 중 감지로 답이 정해지지 않은 것만, **한 번에 묶어서** 묻는다(최대 7개). 질문 도구가 있으면 쓰고, 없으면 번호 목록으로 묻는다.

### 3. 추천과 확인

interview.md의 규칙으로 프리셋과 추가·제외 모듈을 정하고, 무엇이 만들어지는지 보여준다.

```bash
python3 <skill>/scripts/render.py --explain-preset <preset>
```

모듈별 켜는 기준은 [references/modules.md](references/modules.md)에 있다. 사용자가 모듈을 넣고 빼면 반영한다.

### 4. 생성

프로필을 임시 파일로 쓰고(형식은 interview.md의 "프로필"), 먼저 dry-run으로 보여준 뒤 생성한다.

```bash
python3 <skill>/scripts/render.py --profile /tmp/profile.json --target <target> --dry-run
python3 <skill>/scripts/render.py --profile /tmp/profile.json --target <target>
```

`render.py`가 `<target>/.harness/profile.json`에 최종 프로필을 남긴다. 이후 재실행은 이 파일을 입력으로 쓴다.

### 5. 마무리 설정

`<target>`에서 실행한다.

```bash
git config --local core.hooksPath .githooks
scripts/install_gitleaks.sh            # GitHub 릴리스에서 버전·체크섬 고정 설치(.tools/)
python3 scripts/verify.py --all --list # 검사 명령 확인
python3 scripts/check_docs.py          # doc-lint 모듈이 있을 때
```

- 검사 명령이 저장소에 맞지 않으면 `.harness/verify.toml`을 고친다(사람 소유 파일).
- AGENTS.md의 "제품 불변식"이 비어 있으면 사용자에게 1~3개를 받아 채운다.
- 첫 커밋은 main 직접 커밋 차단 hook 때문에 `HARNESS_ALLOW_MAIN_COMMIT=1 git commit ...`이 필요하다. 커밋은 사용자가 원할 때만 한다.
- github 모듈이 있으면 `scripts/setup_branch_protection.sh`로 Ruleset을 걸 수 있다고 알린다. **실행은 사용자 확인 후에만** 한다(GitHub 설정을 바꾼다).

### 6. MCP 추천과 보고

[references/mcp.md](references/mcp.md)에서 프로젝트 성격에 맞는 MCP만 골라 **추천과 설정 예시만** 보여준다. MCP 설정은 도구·사용자 환경에 속하므로 저장소에 쓰지 않는다.

마지막으로 짧게 보고한다: 만든 파일 수와 주요 문서, 건너뛴 파일과 이유, 남은 할 일(불변식·검사 명령 확인, 브랜치 보호).

## 모듈 추가·변경

1. `<target>/.harness/profile.json`을 읽고 `add`/`remove`나 하위 문서 플래그(`product_flows`·`design_api`·`design_data`)만 바꾼 프로필을 만든다. 플래그로 새로 생기는 문서는 기존 seed 문서(PRD 등)에 링크가 없으니 사용자에게 알린다. `modules`·`harness_version` 키는 지운다(render가 다시 계산).
2. `render.py --dry-run`으로 바뀌는 파일을 보여주고 확인 후 실행한다.
3. 모듈을 빼도 이미 만든 문서는 지우지 않는다. 지울지는 사용자에게 묻는다. AGENTS.md 문서 지도에서는 자동으로 빠진다.
4. `--force-tools`는 사람이 고친 스크립트를 덮어쓴다. 사용자가 원할 때만 쓴다.

## 점검

1. `.harness/profile.json`으로 같은 프로필 dry-run을 돌려 "갱신"·"건너뜀"이 있는지 본다(하네스 버전 차이, 사람이 고친 파일).
2. `python3 scripts/check_docs.py`, `python3 scripts/verify.py --all --list`를 실행한다.
3. `git config core.hooksPath`가 `.githooks`인지, `.tools/gitleaks`가 있는지 확인한다.
4. 결과를 표로 보고하고, 고칠지는 사용자에게 묻는다.
