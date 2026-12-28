"""Game rules: loading questions, checking answers, scoring and saved scores."""
import json
import random
import re
import threading
import unicodedata
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
QUESTIONS_FILE = DATA / "questions.json"
SCORES_FILE = DATA / "scores.json"
ROUNDS = 7
TRIES = 3

CATEGORIES = {
    "Science": "🧪",
    "Math": "📐",
    "Tech": "💻",
    "General Knowledge": "🌍",
    "Indian Mythology": "🪷",
    "American History": "🦅",
}

# name -> (seconds per question, depth multiplier)
LEVELS = {"Reef": (45, 0.8), "Deep": (25, 1.0), "Abyss": (15, 1.25)}

# (minimum average metres per question, title, emoji, message)
RANKS = [
    (850, "Churner of the Cosmic Ocean", "🌌", "Amrita is yours. This is absurd."),
    (650, "Kraken Whisperer", "🐙", "The abyss knows your name."),
    (450, "Submarine Captain", "🚢", "Seriously deep knowledge."),
    (280, "Pearl Diver", "🦪", "You found some real gems."),
    (120, "Reef Explorer", "🐠", "Good dive. Go weirder next time."),
    (0, "Beach Paddler", "🏖️", "Your ankles are wet. Dive again!"),
]


def load_questions():
    return json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- matching
def normalize(text, ignore=()):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = text.replace("+", " plus ").replace("#", " sharp ").replace("&", " and ").replace("'", "")
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    if len(words) > 1 and words[0] == "the":
        words = words[1:]
    kept = [w for w in words if w not in ignore]
    return "".join(kept or words)


def sound_key(s):
    """Folds common spelling variants of Sanskrit names (Shiva/Siva, Laxman/Lakshmana)."""
    s = s.replace("x", "ksh")
    s = re.sub(r"(?<=[bcdgjkpst])h", "", s)
    s = s.replace("ee", "i").replace("oo", "u").replace("w", "v")
    s = re.sub(r"(.)\1+", r"\1", s)
    return s[:-1] if len(s) > 3 and s.endswith("a") else s


def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


def _numerals(text):
    """Digits and roman numerals must match exactly, so Henry VII is not a typo of Henry VI."""
    return re.findall(r"\d+|\b[ivx]+\b", text.lower())


def check_answer(question, guess):
    """Returns (answer name, depth), or None when the guess is wrong."""
    ignore = question.get("ignore_words", ())
    g = normalize(guess, ignore)
    if not g:
        return None
    spellings = [(name, name) for name in question["answers"]]
    spellings += [(alt, name) for name, a in question["answers"].items() for alt in a["alt"]]

    def hit(name):
        return name, question["answers"][name]["depth"]

    for text, name in spellings:
        if normalize(text, ignore) == g:
            return hit(name)
    if question.get("exact"):
        return None

    key = sound_key if question.get("transliterated") else (lambda s: s)
    gk = key(g)
    keyed = [(key(normalize(text, ignore)), text, name) for text, name in spellings]
    for k, _, name in keyed:
        if k == gk:
            return hit(name)

    # Forgive small typos, but only when they point to a single answer.
    best, names = 3, set()
    for k, text, name in keyed:
        shortest = min(len(k), len(gk))
        allowed = 2 if shortest >= 9 else 1 if shortest >= 5 else 0
        if not allowed or k[0] != gk[0] or abs(len(k) - len(gk)) > allowed:
            continue
        if _numerals(text) != _numerals(guess):
            continue
        d = edit_distance(k, gk)
        if d <= allowed and d < best:
            best, names = d, {name}
        elif d <= allowed and d == best:
            names.add(name)
    return hit(names.pop()) if len(names) == 1 else None


# ---------------------------------------------------------------- dives
def daily_dive(questions, day=None):
    """Everyone gets the same seven questions on the same date: one per category plus a wildcard."""
    rng = random.Random((day or date.today()).isoformat())
    picks = [rng.choice([q for q in questions if q["category"] == c]) for c in CATEGORIES]
    picks.append(rng.choice([q for q in questions if q not in picks]))
    rng.shuffle(picks)
    return picks


def free_dive(questions, categories, seen=()):
    """Random dive, spread evenly over the chosen categories and avoiding recent questions."""
    picks, cats = [], list(categories)
    random.shuffle(cats)
    for i in range(ROUNDS):
        pool = [q for q in questions if q["category"] == cats[i % len(cats)] and q not in picks]
        fresh = [q for q in pool if q["id"] not in seen]
        picks.append(random.choice(fresh or pool))
    random.shuffle(picks)
    return picks


def rank_for(total, multiplier=1.0):
    average = total / ROUNDS / multiplier
    return next(r[1:] for r in RANKS if average >= r[0])


def square(depth):
    return "⬛" if depth <= 0 else "🟦" if depth < 300 else "🟩" if depth < 600 else "🟨" if depth < 850 else "🟪"


# ---------------------------------------------------------------- saved scores
_lock = threading.Lock()


def load_scores():
    try:
        return json.loads(SCORES_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_score(entry):
    with _lock:
        scores = load_scores()
        scores.append(entry)
        tmp = SCORES_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(scores, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(SCORES_FILE)


def mine(score, name, who=""):
    """Same diver: the same name in the same browser. Scores saved before browsers were told apart go by name."""
    return score["name"].lower() == name.lower() and score.get("who", who) == who


def daily_result(scores, name, day=None, who=""):
    day = (day or date.today()).isoformat()
    return next((s for s in scores if s["mode"] == "Daily" and s["date"] == day
                 and mine(s, name, who)), None)


def streak(scores, name, who=""):
    days = {s["date"] for s in scores if s["mode"] == "Daily" and mine(s, name, who)}
    d = date.today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    n = 0
    while d.isoformat() in days:
        n, d = n + 1, d - timedelta(days=1)
    return n


@lru_cache(maxsize=1)
def questions():
    return load_questions()
