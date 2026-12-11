# SPDX-License-Identifier: Apache-2.0
"""An estimate of what an extension's tool calls spent, from the audit log and a table of known prices (templates/extensions/<name>/costs.json).

The audit log says which tool ran, and for a few arguments that are plain switches (`mode`, `confirm`, `max_mode`) which way they were set. This
module adds up the tools that finished and prices them from the table. It is an ESTIMATE: Suno decides what a call costs, a retried call can be
counted twice, a Max Mode call costs more than the table says, and a call the table does not price is listed as unpriced, never guessed. The real
balance is what Suno's `account-usage` says; the agent quotes it on the card.
"""
import collections
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_table(server, root=ROOT):
    with open(os.path.join(root, "templates", "extensions", server, "costs.json"), encoding="utf-8") as handle:
        return json.load(handle)


def price_of(table, name, vals):
    """(song credits, downloads) one finished call of tool `name` is estimated to have used, or None when the table does not price it."""
    entry = table.get("tools", {}).get(name)
    if not entry:
        return None
    if entry.get("only_when") and vals.get(entry["only_when"]) is not True:
        return (0, 0)  # a download asked without `confirm` only asks; it spends nothing
    credits = entry.get("credits", 0)
    if "credits_by_mode" in entry:
        credits = entry["credits_by_mode"].get(vals.get("mode"), 0)
    return (credits, entry.get("downloads", 0))


def estimate(records, server, table):
    """Totals for the finished, successful calls of one extension server, in all and by tool and by turn."""
    tools, turns = collections.defaultdict(lambda: [0, 0, 0]), collections.defaultdict(lambda: [0, 0])
    unpriced, flagged = collections.Counter(), 0
    for item in records:
        if item.get("phase") != "done" or item.get("kind") != "mcp" or item.get("server") != server or item.get("outcome") != "ok":
            continue
        name, vals = item.get("name", "?"), item.get("vals") or {}
        price = price_of(table, name, vals)
        if price is None:
            unpriced[name] += 1
            continue
        if vals.get("max_mode") is True:
            flagged += 1
        row = tools[name]
        row[0] += 1
        row[1] += price[0]
        row[2] += price[1]
        turn = turns[item.get("turn", "-")]
        turn[0] += price[0]
        turn[1] += price[1]
    credits, downloads = sum(row[1] for row in tools.values()), sum(row[2] for row in tools.values())
    plan = table.get("plan", {})
    return {"server": server, "as_of": table.get("as_of"), "credits": credits, "downloads": downloads,
            "usd_at_list_price": round(credits * table.get("usd_per_song_credit", 0) + downloads * table.get("usd_per_download", 0), 2),
            "plan": plan, "plan_share": {"credits": round(credits / plan["song_credits"], 3) if plan.get("song_credits") else None,
                                         "downloads": round(downloads / plan["downloads"], 3) if plan.get("downloads") else None},
            "by_tool": {name: {"calls": row[0], "credits": row[1], "downloads": row[2]} for name, row in sorted(tools.items())},
            "by_turn": {turn: {"credits": row[0], "downloads": row[1]} for turn, row in turns.items() if row[0] or row[1]},
            "unpriced_calls": dict(unpriced), "max_mode_calls": flagged}


def render(report, hours):
    plan = report["plan"]
    lines = ["%s estimate (last %s; prices as of %s, subject to change)" % (report["server"], ("%d hours" % hours) if hours else "all time", report["as_of"])]
    lines.append("  song credits about %d, downloads about %d" % (report["credits"], report["downloads"]))
    if plan:
        lines.append("  plan %s: %d credits and %d downloads a month, $%s; this window used %s of the credits and %s of the downloads" % (
            plan.get("name"), plan.get("song_credits", 0), plan.get("downloads", 0), plan.get("usd_per_month"),
            "%d%%" % round(100 * (report["plan_share"]["credits"] or 0)), "%d%%" % round(100 * (report["plan_share"]["downloads"] or 0))))
    lines.append("  at list price that would be $%.2f if you had to buy it; inside the plan you pay nothing extra" % report["usd_at_list_price"])
    for name, row in report["by_tool"].items():
        lines.append("    %-24s %3d calls  %5d credits  %3d downloads" % (name, row["calls"], row["credits"], row["downloads"]))
    if report["max_mode_calls"]:
        lines.append("  %d call(s) used Max Mode: they cost more than the table says" % report["max_mode_calls"])
    if report["unpriced_calls"]:
        lines.append("  not priced (they ran, the table has no price): " + ", ".join("%s %d" % item for item in report["unpriced_calls"].items()))
    lines.append("  The real balance is Suno's `account-usage`; it is quoted on the card. This is a log estimate.")
    return "\n".join(lines)
