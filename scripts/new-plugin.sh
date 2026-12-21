#!/usr/bin/env bash
# 새 플러그인 뼈대를 만들고 marketplace.json 에 등록합니다.
# 사용법: scripts/new-plugin.sh <plugin-name> "<설명>" [first-skill-name]
set -euo pipefail

NAME="${1:?플러그인 이름을 주세요 (kebab-case)}"
DESC="${2:?설명을 주세요}"
SKILL="${3:-$NAME}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MP="$ROOT/.claude-plugin/marketplace.json"
DIR="$ROOT/plugins/$NAME"

[[ "$NAME" =~ ^[a-z0-9][a-z0-9._-]*$ ]] || { echo "이름은 소문자·숫자·.-_ 만, 영문/숫자로 시작" >&2; exit 1; }
[[ -e "$DIR" ]] && { echo "이미 있음: $DIR" >&2; exit 1; }
command -v jq >/dev/null || { echo "jq 가 필요합니다" >&2; exit 1; }

OWNER="$(jq -r '.owner.name' "$MP")"
mkdir -p "$DIR/.claude-plugin" "$DIR/skills/$SKILL"

jq -n --arg n "$NAME" --arg d "$DESC" --arg o "$OWNER" \
  '{name:$n, description:$d, author:{name:$o}}' > "$DIR/.claude-plugin/plugin.json"

cat > "$DIR/skills/$SKILL/SKILL.md" <<SKILLMD
---
name: $SKILL
description: TODO 언제 이 스킬을 써야 하는지 한 문장으로.
---

# $SKILL

TODO: 스킬 지침을 작성하세요.
SKILLMD

tmp="$(mktemp)"
jq --arg n "$NAME" --arg d "$DESC" \
  '.plugins += [{name:$n, source:("./plugins/"+$n), description:$d}]' "$MP" > "$tmp"
mv "$tmp" "$MP"

echo "생성됨: plugins/$NAME (스킬: $SKILL)"
echo "다음: SKILL.md 작성 → claude plugin validate . → commit & push"
