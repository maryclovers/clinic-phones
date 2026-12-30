"""a made-up clinic's phone line, played out one call at a time, to see which change would help most.

python phones.py writes calls.csv (one made-up week) and options.json (200 weeks for each option).
"""
import csv
import heapq
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
OPEN, CLOSE = 8.5 * 60, 17 * 60  # minutes after midnight

# calls an hour, from half past 8. mornings are worse and Monday is worst
CALLS_AN_HOUR = {8: 64, 9: 52, 10: 38, 11: 30, 12: 22, 13: 24, 14: 27, 15: 25, 16: 18}
BUSIER = {"Monday": 1.35, "Tuesday": 1.05, "Wednesday": 0.95, "Thursday": 0.9, "Friday": 0.95}

# why they ring, how often, and how many minutes it takes to sort out
REASONS = {
    "Change or cancel an appointment": (0.31, 3.2),
    "Check when an appointment is": (0.17, 1.8),
    "Book a new appointment": (0.22, 4.5),
    "Ask about a test result": (0.12, 3.8),
    "Ask about a prescription": (0.08, 3.0),
    "Ask about a letter": (0.06, 3.5),
    "Something else": (0.04, 4.0),
}
BY_TEXT = ["Change or cancel an appointment", "Check when an appointment is"]
PATIENCE = 5.0  # minutes the average person holds before giving up
RING_AGAIN = 0.6  # the share of people who give up and try again later


def people_on_phones(minute, option):
    morning = OPEN <= minute < 11 * 60
    return 2 + (1 if "third person" in option and morning else 0)


def one_day(day, option, rng, text_take_up=0.4):
    names = list(REASONS)
    calls, number = [], 0
    for hour, rate in CALLS_AN_HOUR.items():
        start, end = max(hour * 60, OPEN), (hour + 1) * 60
        expected = rate * BUSIER[day] * (end - start) / 60
        for minute in np.sort(rng.uniform(start, end, rng.poisson(expected))):
            reason = names[rng.choice(len(names), p=[REASONS[n][0] for n in names])]
            if "text" in option and reason in BY_TEXT and rng.random() < text_take_up:
                continue  # they replied to the text, so they never ring
            heapq.heappush(calls, (float(minute), number, reason, 1))
            number += 1
    free_at, log = [OPEN] * 3, []
    while calls:
        minute, _, reason, attempt = heapq.heappop(calls)
        if minute >= CLOSE:
            continue
        staff = people_on_phones(minute, option)
        who = min(range(staff), key=lambda i: free_at[i])
        wait = max(0.0, free_at[who] - minute)
        patience = rng.exponential(PATIENCE)
        answered = wait <= patience
        if answered:
            free_at[who] = minute + wait + rng.gamma(4, REASONS[reason][1] / 4) + 0.5  # half a minute to write it down
        elif rng.random() < RING_AGAIN and attempt < 4:
            number += 1
            heapq.heappush(calls, (minute + patience + rng.uniform(5, 60), number, reason, attempt + 1))
        log.append({"day": day, "time": f"{int(minute // 60):02d}:{int(minute % 60):02d}", "reason": reason, "attempt": attempt,
                    "waited_minutes": round(wait if answered else patience, 1), "answered": "yes" if answered else "no"})
    return log


def one_week(option, rng, **kw):
    return [call for day in DAYS for call in one_day(day, option, rng, **kw)]


def sum_up(weeks):
    def middle(values):
        return {"middle": round(float(np.median(values)), 1), "low": round(float(np.quantile(values, 0.05)), 1), "high": round(float(np.quantile(values, 0.95)), 1)}
    share = lambda calls: 100 * np.mean([c["answered"] == "yes" for c in calls])
    monday = [[c for c in w if c["day"] == "Monday" and c["time"] < "10:00"] for w in weeks]
    return {"calls": middle([len(w) for w in weeks]), "answered": middle([share(w) for w in weeks]), "answered_monday_before_10": middle([share(m) for m in monday])}


def main(weeks=200):
    with open(HERE / "calls.csv", "w", newline="") as f:
        week = one_week("today", np.random.default_rng(7))
        writer = csv.DictWriter(f, fieldnames=list(week[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(week)
    options = {}
    for option in ["today", "third person", "text", "text and third person"]:
        rng = np.random.default_rng(11)
        options[option] = sum_up([one_week(option, rng) for _ in range(weeks)])
    # nobody knows how many people will reply to the text, so try it low and high
    options["text, by how many people reply"] = {
        f"{int(t * 100)}%": sum_up([one_week("text", np.random.default_rng(s), text_take_up=t) for s in range(60)])["answered"]["middle"] for t in (0.1, 0.2, 0.4, 0.6)}
    reasons = [c["reason"] for c in week if c["attempt"] == 1]
    options["one week"] = {"calls": len(week), "answered": sum(c["answered"] == "yes" for c in week), "why": {r: reasons.count(r) for r in REASONS}, "first calls": len(reasons)}
    (HERE / "options.json").write_text(json.dumps(options, indent=1))
    return options


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
