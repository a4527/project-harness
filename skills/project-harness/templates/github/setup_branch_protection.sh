#!/bin/sh
# project-harness: 기본 브랜치에 Ruleset을 건다(PR 필수, `checks`·`gitleaks` 통과 필수, 강제 push·삭제 금지).
# GitHub 설정을 바꾸는 작업이므로 확인을 받은 뒤 실행한다. 사용법: scripts/setup_branch_protection.sh [--yes]
set -eu

BRANCH="{{default_branch}}"

if ! command -v gh >/dev/null 2>&1; then
    echo "gh CLI가 필요하다: https://cli.github.com" >&2
    exit 1
fi

repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
echo "저장소: $repo"
echo "대상 브랜치: $BRANCH"
echo "적용 내용: PR 필수(승인 0명), Required Check 'checks'·'gitleaks', 강제 push·삭제 금지"

if [ "${1:-}" != "--yes" ]; then
    printf "적용할까? [y/N] "
    read -r answer
    case "$answer" in y|Y|yes) ;; *) echo "취소"; exit 0 ;; esac
fi

gh api --method POST "repos/$repo/rulesets" --input - <<EOF
{
  "name": "protect-$BRANCH",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["refs/heads/$BRANCH"], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 0,
      "dismiss_stale_reviews_on_push": false,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": false
    }},
    {"type": "required_status_checks", "parameters": {
      "strict_required_status_checks_policy": false,
      "required_status_checks": [{"context": "checks"}, {"context": "gitleaks"}]
    }}
  ]
}
EOF
echo "Ruleset 적용 완료. Settings → Rules → Rulesets에서 확인한다."
