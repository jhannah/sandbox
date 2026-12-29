#!/usr/bin/env bash
# Download an Online-Go.com (OGS) player's full game history as NDJSON.
#
# Usage: ./fetch_games.sh [player_id] [outfile]
#
# player_id is the number in https://online-go.com/user/view/433678
#
# Notes on the OGS API:
#   - Endpoint: GET https://online-go.com/api/v1/players/{id}/games/
#   - No token needed; game history is public.
#   - `ordering=ended` matters: the default order is not stable between pages,
#     so some games repeat and others are silently missed.

set -euo pipefail

command -v jq >/dev/null || { echo "jq is required" >&2; exit 1; }

PLAYER_ID="${1:-433678}"
OUT="${2:-games.ndjson}"
BASE="https://online-go.com/api/v1/players/${PLAYER_ID}/games/?page_size=100&ordering=ended"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fetch_page() {
  local page="$1" file="$2" attempt code
  for attempt in 1 2 3 4 5; do
    code=$(curl -sS -m 60 --compressed -w '%{http_code}' -o "$file" "${BASE}&page=${page}") || true
    if [[ "$code" == "200" ]] && jq -e '.results' "$file" >/dev/null 2>&1; then
      return 0
    fi
    echo "page ${page} attempt ${attempt}: HTTP ${code} $(head -c 120 "$file" 2>/dev/null || true)" >&2
    # 404 means a bad player id or query; retrying won't help.
    [[ "$code" == "404" ]] && return 1
    sleep $((attempt * 10))
  done
  return 1
}

page=1
while :; do
  file="$(printf '%s/page%05d.json' "$TMP" "$page")"
  fetch_page "$page" "$file" || { echo "Failed to download page ${page}" >&2; exit 1; }
  [[ "$(jq -r '.next' "$file")" == "null" ]] && break
  page=$((page + 1))
  sleep 0.5
done

# Make the file diff-friendly across re-runs:
#  - Keep only facts about the game. OGS embeds each player's *current* rating,
#    icon, etc. in every game, which would rewrite every line on each fetch.
#    The rating kept here is the historical one, from the time of the game.
#  - Sort oldest-first so new games append at the end of the file.
jq -c '
  def player($c): {
    id: .players[$c].id,
    username: .players[$c].username,
    rating: (.historical_ratings[$c].ratings.overall.rating // null
             | if . then round else . end)
  };
  .results[] | {
    id, name, started, ended, source, ranked, annulled, rengo,
    width, height, rules, handicap, komi,
    time_per_move,
    time_control: (.time_control_parameters | fromjson? // null),
    tournament, ladder,
    players: {black: player("black"), white: player("white")},
    outcome, black_lost, white_lost
  }' "$TMP"/page*.json \
  | jq -s -c 'unique_by(.id) | sort_by(.started, .id)[]' > "$TMP/games.ndjson"

want=$(jq -r '.count' "$file")
got=$(wc -l < "$TMP/games.ndjson" | tr -d ' ')
if [[ "$got" != "$want" ]]; then
  echo "OGS reports ${want} games but got ${got} unique; ${OUT} left unchanged, try again" >&2
  exit 1
fi

mv "$TMP/games.ndjson" "$OUT"
echo "OK: ${got} games written to $OUT"
