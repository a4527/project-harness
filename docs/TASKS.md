# 작업 목록

**무슨 작업이 남았고 무엇을 확인해야 완료인가.** 상태: `TODO`, `IN PROGRESS`, `DONE`, `BLOCKED`, `CANCELLED`.

- 수용 기준은 확인할 동작·경계로 적는다. 요구사항·설계 상세는 복사하지 않고 링크한다.
- `DONE`은 수용 기준을 확인한 근거(테스트·PR·기록)와 함께 표시한다.
- 새 작업은 `python3 scripts/new.py task "제목" --priority P1`로 추가하면 ID가 자동으로 붙는다.

| ID | 우선순위 | 상태 | 작업 / 완료 기준 |
| --- | --- | --- | --- |
| T-01 | P0 | DONE | 하네스 초기 설정 확인. `git config --local core.hooksPath .githooks`, `scripts/install_gitleaks.sh`, `python3 scripts/verify.py --all` 통과. 2026-12-06: hook 연결, Gitleaks 8.30.1 설치, verify 통과(ruff·테스트 41개·문서 검사) |
| T-02 | P1 | TODO | Codex CLI에서 스킬로 빈 저장소 설정을 실제로 실행해 Claude 결과와 비교 |
| T-03 | P2 | TODO | GitHub 원격 연결 후 github 모듈 추가(CI·비밀값 스캔·Dependabot) |
| T-04 | P2 | DONE | 유스케이스·사용 흐름 문서(product_flows) 추가. 플래그가 켜질 때만 docs/product/USE_CASES.md 생성·PRD 링크·문서 지도 반영, 꺼지면 흔적 없음, 기존 PRD는 그대로. 2026-12-07: test_render의 product_flows 테스트 3개, verify 통과(ruff·테스트 44개·문서 검사) |
