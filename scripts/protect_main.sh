#!/usr/bin/env bash
# Apply only to an unprotected Maryport main. Never replace an existing policy.
set -euo pipefail
repo=Richard-Gnitnub/Maryport-Baseboards
endpoint="repos/$repo/branches/main"
if [[ $(gh api "$endpoint" --jq '.protected') != false ]]; then
    echo 'Main already has rules or its state is unknown. Inspect protection before changing it.' >&2
    exit 1
fi
gh api --method PUT "$endpoint/protection" --input - <<'JSON'
{
  "required_status_checks": {
    "strict": true,
    "checks": [{"context":"maryport-regression","app_id":15368}]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": false,
    "require_code_owner_reviews": false,
    "required_approving_review_count": 0,
    "require_last_push_approval": false
  },
  "restrictions": null,
  "required_conversation_resolution": true,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
gh api "$endpoint/protection" --jq '
  (.required_status_checks.strict == true and
   any(.required_status_checks.checks[]; .context == "maryport-regression" and .app_id == 15368) and
   .enforce_admins.enabled and .required_pull_request_reviews.require_code_owner_reviews == false and
   .required_pull_request_reviews.dismiss_stale_reviews == false and
   .required_pull_request_reviews.require_last_push_approval == false and
   .required_pull_request_reviews.required_approving_review_count == 0 and
   .required_conversation_resolution.enabled and
   .allow_force_pushes.enabled == false and .allow_deletions.enabled == false)' | grep -qx true
echo 'PASS: GitHub main protection verified'
