#!/usr/bin/env python3
"""Plain-text nightly report from logs/*.txt and the commits of those files."""

import datetime
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"
SESSIONS = [
    "Monday upper body",
    "Tuesday easy run",
    "Wednesday lower body",
    "Thursday walk",
    "Friday full body",
    "Saturday sprints",
    "Sunday full rest",
]
TRAINING = SESSIONS[:6]
LIFTS = ("Bench press", "Back squat", "Deadlift")


def git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
    )


def versions(path, count=3):
    rel = path.relative_to(ROOT).as_posix()
    try:
        shas = git("log", f"-{count}", "--format=%H", "--", rel).split()
    except subprocess.CalledProcessError:
        shas = []
    texts = []
    for sha in shas:
        try:
            texts.append(git("show", f"{sha}:{rel}"))
        except subprocess.CalledProcessError:
            continue
    if not texts and path.is_file():
        texts.append(path.read_text(encoding="utf-8"))
    return texts


def parse(text):
    sessions = {}
    fields = {}
    for line in text.splitlines():
        if ": " not in line:
            continue
        key, value = line.split(": ", 1)
        if key in SESSIONS:
            sessions[key] = value.strip()
        else:
            fields[key] = value.strip()
    return {"sessions": sessions, "fields": fields}


def number(value):
    match = re.search(r"-?\d+(?:[.,]\d+)?", value or "")
    if not match:
        return None
    return float(match.group(0).replace(",", "."))


def lift_line(name, history):
    current = history[0]["fields"].get(name, "").strip()
    values = [number(item["fields"].get(name, "")) for item in history]
    if values[0] is None:
        return f"{name}: not written"
    line = f"{name}: {current}"
    if len(values) >= 2 and values[1] is not None:
        delta = values[0] - values[1]
        if delta > 0:
            line += f" (up {delta:g} from the previous save)"
        elif delta < 0:
            line += f" (down {abs(delta):g} from the previous save)"
        else:
            line += " (same as the previous save)"
    if len(values) >= 3 and None not in values[:3] and values[0] < values[1] < values[2]:
        line += ". Down two saves in a row: walk for 4–5 days and keep creatine."
    return line


def person_report(path):
    history = [parse(text) for text in versions(path)]
    if not history:
        return path.stem
    current = history[0]
    name = current["fields"].get("Nickname") or path.stem
    saved = current["fields"].get("Saved", "")
    done = [label for label in TRAINING if current["sessions"].get(label) == "done"]
    missed = [label for label in TRAINING if current["sessions"].get(label) != "done"]
    lines = [name]
    if saved:
        lines.append(f"Saved: {saved}")
    lines.append(f"Sessions: {len(done)}/6")
    if missed:
        lines.append("Still open: " + ", ".join(label.split()[0] for label in missed))
    else:
        lines.append("All six sessions are done. Sunday is full rest.")
    if current["sessions"].get("Sunday full rest") == "done":
        lines.append("Sunday rest: marked")
    for label in LIFTS:
        lines.append(lift_line(label, history))
    weight = current["fields"].get("Morning weight (kg)", "").strip()
    weight_line = f"Morning weight: {weight or 'not written'}"
    if len(history) >= 2:
        latest = number(weight)
        previous = number(history[1]["fields"].get("Morning weight (kg)", ""))
        if latest is not None and previous is not None and abs(latest - previous) >= 0.05:
            delta = latest - previous
            sign = "+" if delta > 0 else "−"
            weight_line += f" ({sign}{abs(delta):.1f} kg since the previous save)"
    lines.append(weight_line)
    sleep = current["fields"].get("Sleep (hours)", "").strip()
    sleep_line = f"Sleep: {sleep or 'not written'}"
    sleep_hours = number(sleep)
    if sleep_hours is not None and sleep_hours < 7.5:
        sleep_line += ". Under 7.5 hours. Keep the next night before adding weight."
    lines.append(sleep_line)
    energy = current["fields"].get("Energy", "").strip()
    energy_line = f"Energy: {energy or 'not written'}"
    if energy and re.search(r"drain|tired|low|exhausted|vide", energy, re.I):
        energy_line += ". Energy is low. Repeat the same weights next time."
    lines.append(energy_line)
    return "\n".join(lines)


def main():
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    files = sorted(LOGS.glob("*.txt")) if LOGS.is_dir() else []
    parts = [
        "Nightly training report",
        stamp,
        "",
        "This is the week currently saved for each nickname.",
        "",
    ]
    if not files:
        parts.append("No logs yet. Save a week on the plan page. The next night will include it.")
    else:
        parts.append("\n\n".join(person_report(path) for path in files))
    parts.extend([
        "",
        "Creatine stays at 5 g, including rest days.",
        "Walk for 4–5 days if strength drops two sessions, sleep fails, or a joint keeps hurting.",
    ])
    print("\n".join(parts))


if __name__ == "__main__":
    main()
