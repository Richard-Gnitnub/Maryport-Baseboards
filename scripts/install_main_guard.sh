#!/usr/bin/env bash
# Install this clone's guard against direct pushes to main.
set -euo pipefail

repo=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
if git -C "$repo" config --get core.hooksPath >/dev/null; then
    echo 'Custom hooks path in use. Existing hooks preserved. Inspect before installing.' >&2
    exit 1
fi
hook=$(git -C "$repo" rev-parse --path-format=absolute --git-path hooks/pre-push)
mkdir -p -- "$(dirname -- "$hook")"
temp_hook=$(mktemp -- "$(dirname -- "$hook")/.pre-push-main.XXXXXX")
trap 'unlink -- "$temp_hook"' EXIT

cat > "$temp_hook" <<'HOOK'
#!/bin/sh
while read -r local_ref local_oid remote_ref remote_oid; do
    if [ "$remote_ref" = refs/heads/main ]; then
        printf '%s\n' 'Push blocked: use a pull request to update main.' >&2
        exit 1
    fi
done
HOOK
chmod 755 "$temp_hook"

if ln -T -- "$temp_hook" "$hook" 2>/dev/null; then
    printf '%s\n' 'Installed local push protection for main.'
elif [ -f "$hook" ] && [ ! -L "$hook" ] && [ -x "$hook" ] && cmp -s "$temp_hook" "$hook"; then
    printf '%s\n' 'Local push protection for main is already installed.'
else
    printf 'Could not install local push protection at %s. Existing hooks are preserved.\n' "$hook" >&2
    exit 1
fi
