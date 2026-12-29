# Online-Go.com game history — win/loss by opponent and game type

Pulls the full game history for an [OGS](https://online-go.com) account and
reports wins / losses broken down by opponent and by game type (board size plus
speed, such as `19x19 correspondence`). Sibling of [lichess.org](../lichess.org).

Account analyzed: <https://online-go.com/user/view/433678> (dferret)

## Procedure

No API token is needed. Requires `curl`, `jq` and Python 3.

```sh
./fetch_games.sh 433678 games.ndjson
./analyze_games.py games.ndjson 433678 > analyze_games.txt
```

Both default to those arguments. The number is the player ID from the profile URL.

For one opponent's results by board size and handicap:

```sh
./analyze_games.py --handicap DanTup
```

- **W / L / D** — wins, losses, draws.
- **Score%** — `(W + 0.5*D) / (W + L + D)`.
- **Annul** — games OGS annulled; not counted in W / L / D or Score%.
- **Live** — games still in progress; not counted either.

## Notes on the OGS API

Verified against the live API on 2026-12-28:

- `GET /api/v1/players/{id}/games/` works anonymously, up to at least 100 games
  per page.
- **Always pass `ordering=ended`.** The default order is not stable between
  pages: it returned 751 rows but only 708 different games. `fetch_games.sh`
  also checks the number of unique games against the API's `count`.
- `ordering=id` and `ordering=started` are rejected, with a 404.
- A game in progress has `ended: null` and *both* `black_lost` and `white_lost`
  set to true.
- Many older games have no speed label. For those, `analyze_games.py` uses the
  time per move: under 10s is blitz, up to an hour is live, more is
  correspondence.
- `players.*.ratings` is the player's *current* rating. The rating at the time of
  the game is in `historical_ratings`, which is what `games.ndjson` keeps.
- The list has no moves. Those are available per game, as SGF, from
  `/api/v1/games/{id}/sgf` (not downloaded here).

## Files

- [fetch_games.sh](fetch_games.sh) — downloads the history, one game per line, oldest first.
- [analyze_games.py](analyze_games.py) — computes the per-opponent, per-type table.
- `games.ndjson` — the downloaded history.
- `analyze_games.txt` — the latest results.
