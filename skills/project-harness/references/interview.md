# 인터뷰와 프로필

## 질문

감지 결과로 답이 정해지는 질문은 건너뛴다. 한 번에 묶어서 묻는다.

| # | 질문 | 선택지 | 결정하는 것 |
| --- | --- | --- | --- |
| 1 | 어떤 프로젝트인가? | 라이브러리·CLI / 웹·API 서비스 / 인프라 / 데이터·ML·LLM 앱 / 기타 | 프리셋, `design_api`, `product_flows`, `eval` |
| 2 | 누가, 얼마나 오래 하나? | 혼자 며칠~몇 주 / 혼자 몇 달 이상 / 팀 | 프리셋, `progress`, `adr` |
| 3 | 실제로 배포·운영하나? | 아니오 / 배포만 / 운영(장애 대응 포함) | `ops`, `changelog` |
| 4 | 외부에 약속하는 API·데이터 형식이 있나? | 없음 / API / 저장 데이터 모델 / 둘 다 | `design_api`, `design_data` |
| 5 | LLM·ML 결과 품질을 측정해야 하나? | 예 / 아니오 | `eval` |
| 6 | 공개 저장소인가? GitHub를 쓰나? | (감지된 remote로 먼저 추정) | `public`, `github` |
| 7 | 절대 깨지면 안 되는 조건 1~3개는? | 자유 답(없으면 비워 둔다) | `invariants` |

Claude Code를 쓰면 `claude-hooks`(위험 명령 차단·세션 상황 주입)를 켤지 묻는다. Codex만 쓰면 끈다(AGENTS.md "위험한 작업" 절이 같은 규칙을 문장으로 준다).

## 프리셋 추천 규칙

1. **small**: 혼자 몇 주 이하이거나 라이브러리·CLI, 배포 없음.
   - 모듈: core, githooks, verify, tasks, decisions. 문서는 AGENTS.md·TASKS·DECISIONS 정도다.
2. **service**: 웹·API 서비스이거나 사용자에게 약속하는 기능이 있음.
   - small에 product, design, conventions, changelog, doc-lint, github를 더한다.
3. **full**: 팀이거나, 혼자라도 몇 달 이상 운영하는 서비스.
   - service에 adr, progress, ops, proposals, eval, claude-hooks를 더한다.

프리셋을 고른 뒤 답에 따라 조정한다(`add`/`remove`):

- 배포·운영이면 `ops` 추가, 배포가 없으면 `changelog` 제거 검토
- 혼자 몇 달 이상이면 `progress` 추가(세션 간 연속성)
- LLM·ML 품질 측정이면 `eval` 추가
- `product`가 켜지고 1번 답이 웹·API 서비스나 데이터·ML·LLM 앱이면 `product_flows: true`를 제안한다(여러 단계를 거치는 사용 흐름이 없다고 하면 끈다). 질문을 따로 늘리지 않고 추천 확인 때 함께 보여준다
- GitHub를 안 쓰면 `github` 제거
- full인데 제안 비교가 드물면 `proposals` 제거
- 문서 모듈이 3개 이상이면 `doc-lint`가 자동으로 켜진다

애매하면 **작은 쪽**을 추천한다. 모듈은 나중에 언제든 추가할 수 있다.

## 프로필

`render.py --profile`에 넘기는 JSON이다. 값이 없는 키는 생략한다.

```json
{
  "name": "demo",
  "description": "한 줄 소개",
  "preset": "service",
  "add": ["ops"],
  "remove": ["changelog"],
  "public": false,
  "design_api": true,
  "design_data": false,
  "product_flows": true,
  "default_branch": "main",
  "invariants": ["사용자 데이터는 삭제 요청 후 30일 안에 지운다"],
  "pitfalls": []
}
```

- `stack`, `verify_groups`, `ci_setup`, `node_dirs`를 생략하면 `render.py`가 `detect.py`로 채운다. 감지 결과를 사용자가 고쳤을 때만 직접 넣는다.
- `verify_groups` 항목 형식: `{"name": "python", "paths": ["**/*.py"], "commands": ["{python} -m pytest -q"], "requires": []}`. `requires`의 도구가 없으면 그 그룹은 건너뛴다.
