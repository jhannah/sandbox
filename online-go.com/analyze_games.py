#!/usr/bin/env python3
"""Summarize an OGS NDJSON game export: win/loss per opponent, per game type.

Usage: ./analyze_games.py [games.ndjson] [player_id] [--handicap OPPONENT]

With --handicap, show results against that one opponent by board size and
handicap instead.
"""

import argparse
import json
import sys
from collections import defaultdict

parser = argparse.ArgumentParser(description="Summarize an OGS NDJSON game export.")
parser.add_argument("infile", nargs="?", default="games.ndjson")
parser.add_argument("player_id", nargs="?", type=int, default=433678)
parser.add_argument(
    "--handicap", metavar="OPPONENT", help="break down games against OPPONENT by handicap"
)
args = parser.parse_args()
infile, me = args.infile, args.player_id

COLUMNS = ("win", "loss", "draw", "annulled", "ongoing")


def new_rec():
    return dict.fromkeys(COLUMNS, 0)


def speed(g):
    """OGS's own speed label, or one derived from time per move if missing."""
    label = (g["time_control"] or {}).get("speed")
    if label:
        return label
    secs = g["time_per_move"]
    if not secs or secs > 3600:  # 0/None is no time limit
        return "correspondence"
    return "blitz" if secs < 10 else "live"


# (opponent id, game type) -> counts. Keyed by id since usernames can change.
stats = defaultdict(new_rec)
names = {}
# (opponent id, (width, height), handicap, stones given by) -> counts
by_handicap = defaultdict(new_rec)
skipped = 0

with open(infile) as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        g = json.loads(line)

        black, white = g["players"]["black"], g["players"]["white"]
        if black["id"] == me:
            opponent, i_lost, they_lost = white, g["black_lost"], g["white_lost"]
        elif white["id"] == me:
            opponent, i_lost, they_lost = black, g["white_lost"], g["black_lost"]
        else:
            skipped += 1
            continue

        names[opponent["id"]] = opponent["username"]
        if g["ended"] is None:
            result = "ongoing"  # both *_lost flags are true until it ends
        elif g["annulled"]:
            result = "annulled"
        elif i_lost == they_lost:
            result = "draw"
        elif they_lost:
            result = "win"
        else:
            result = "loss"
        stats[(opponent["id"], f"{g['width']}x{g['height']} {speed(g)}")][result] += 1

        # Black always receives the handicap, so White is the one giving it.
        handicap = g["handicap"]
        giver = "" if not handicap else "me" if white["id"] == me else "them"
        size = (g["width"], g["height"])
        by_handicap[(opponent["id"], size, handicap, giver)][result] += 1


def type_key(game_type):
    """Sort 9x9 before 13x13 before 19x19."""
    size, label = game_type.split(" ", 1)
    return (int(size.split("x")[0]), size, label)


def row(name, game_type, rec):
    decided = rec["win"] + rec["loss"] + rec["draw"]
    score = f"{100 * (rec['win'] + 0.5 * rec['draw']) / decided:.1f}" if decided else "-"
    return (
        f"{name:<22} {game_type:<20} {rec['win']:>4} {rec['loss']:>4} {rec['draw']:>4} "
        f"{score:>8} {rec['annulled'] or '':>5} {rec['ongoing'] or '':>5}"
    ).rstrip()


def header(first, second):
    hdr = (
        f"{first:<22} {second:<20} {'W':>4} {'L':>4} {'D':>4} "
        f"{'Score%':>8} {'Annul':>5} {'Live':>5}"
    )
    print(hdr)
    print("-" * len(hdr))


if args.handicap:
    matches = [i for i, n in names.items() if n.lower() == args.handicap.lower()]
    if not matches:
        sys.exit(f"no games against '{args.handicap}' in {infile}")
    for opp in matches:
        header(names[opp], "Handicap")
        total = new_rec()
        sizes = defaultdict(new_rec)
        rows = sorted((k[1:], rec) for k, rec in by_handicap.items() if k[0] == opp)
        for (size, handicap, giver), rec in rows:
            label = f"{handicap} ({giver} giving)" if handicap else "even"
            print(row(f"{size[0]}x{size[1]}", label, rec))
            for k in COLUMNS:
                sizes[size][k] += rec[k]
                total[k] += rec[k]
        print()
        header("TOTAL by size", "")
        for size, rec in sizes.items():
            print(row(f"{size[0]}x{size[1]}", "", rec))
        print(row("ALL", "", total))
    sys.exit()

played = defaultdict(int)
by_type = defaultdict(new_rec)
overall = new_rec()
for (opp, game_type), rec in stats.items():
    for k in COLUMNS:
        played[opp] += rec[k]
        by_type[game_type][k] += rec[k]
        overall[k] += rec[k]

# Most-played opponents first, then by game type.
header("Opponent", "Type")
for opp, game_type in sorted(
    stats, key=lambda k: (-played[k[0]], names[k[0]].lower(), k[0], type_key(k[1]))
):
    print(row(names[opp], game_type, stats[(opp, game_type)]))

print()
header("TOTAL by type", "")
for game_type in sorted(by_type, key=type_key):
    print(row("", game_type, by_type[game_type]))
print(row("", "ALL", overall))

if skipped:
    print(f"\n({skipped} games skipped: player {me} did not play)", file=sys.stderr)
