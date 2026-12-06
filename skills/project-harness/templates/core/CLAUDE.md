@AGENTS.md

<!-- harness:begin claude -->
## Claude Code 전용

- 작업 순서 4단계(셀프 리뷰)에서는 커밋 전에 `/code-review`를 실행하고, 실제 문제로 확인된 지적만 고친다.
{{#if progress}}- 하루 작업을 마칠 때는 `wrapup` 스킬로 문서 정합성을 대조한다.
{{/if}}{{#if claude-hooks}}- `.claude/hooks/guard.py`가 위험 명령을 막거나 확인을 요청한다. 막히면 우회하지 말고 사용자에게 알린다.
{{/if}}<!-- harness:end claude -->
