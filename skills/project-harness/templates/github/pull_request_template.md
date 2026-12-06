## 범위

- 포함:
- 제외:

<!-- harness:begin pr-checks -->
## 검증

- [ ] `python3 scripts/verify.py` 통과 (건너뛴 그룹이 있으면 이유)
- [ ] 셀프 리뷰: diff를 제품 불변식{{#if tasks}}·수용 기준{{/if}}과 대조

## 문서

- [ ] AGENTS.md의 "변경과 함께 갱신할 문서" 표대로 갱신
{{#if decisions}}- [ ] 새 결정이면 `docs/DECISIONS.md` 기록과 동의 근거
{{/if}}{{#if tasks}}- [ ] `docs/TASKS.md` 상태와 검증 근거
{{/if}}- [ ] 비밀값·민감 정보 미포함
<!-- harness:end pr-checks -->
