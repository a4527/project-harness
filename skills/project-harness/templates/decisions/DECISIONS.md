# 결정 목록

**무엇이 언제 결정됐고 지금 유효한가.** 상태: `Proposed`, `Accepted`, `Superseded`, `Partially Superseded`, `Rejected`.

## 기록 규칙

- 결정마다 `DEC-XXXX` ID를 붙인다. `python3 scripts/new.py decision "제목"`{{#if adr}}(대안·절충이 큰 결정은 `--adr`){{/if}}이 다음 번호를 붙여 준다.
{{#if adr}}- ADR 번호는 DEC 번호와 같게 둔다(`DEC-0007` ↔ `ADR-0007`). ADR이 있으면 여기에는 한 줄 요약과 링크만 둔다.
{{/if}}- 결정을 바꿀 때 기존 기록을 고쳐 쓰지 않는다. 새 결정을 만들고 기존 결정의 상태를 `Superseded`로 바꿔 서로 연결한다.
- 사용자 동의가 필요한 결정은 동의 전까지 `Proposed`로 둔다.

## 결정

<!-- 새 결정은 이 아래에 추가된다 -->
