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
PUZZLES_FILE = DATA / "connections.json"
SCORES_FILE = DATA / "scores.json"
ROUNDS = 7

CATEGORIES = {
    "Science": "🧪",
    "Math": "📐",
    "Tech": "💻",
    "General Knowledge": "💡",
    "World Geography": "🌍",
    "American History": "🦅",
    "Indian Mythology": "🪷",
}
OFF_BY_DEFAULT = ("Indian Mythology",)  # played only when someone picks it
TOPICS_ON = [c for c in CATEGORIES if c not in OFF_BY_DEFAULT]

# The five levels, for both games. hard: which questions and puzzles (1 easy to 5 hard) are picked first.
# Trivia: seconds and guesses per question, depth multiplier, floor (more obvious answers score nothing).
# Connections (c_...): seconds, mistakes allowed, number of groups, theme hints, "one word away" messages.
LEVELS = {
    "Tide Pool": dict(icon="🐚", hard=1, seconds=60, tries=5, mult=0.6, floor=0, hint=True, typos=True,
                      c_seconds=300, c_mistakes=6, c_groups=3, c_hints=2, c_close=True),
    "Reef": dict(icon="🐠", hard=2, seconds=45, tries=4, mult=0.8, floor=0, hint=True, typos=True,
                 c_seconds=240, c_mistakes=5, c_groups=3, c_hints=1, c_close=True),
    "Deep": dict(icon="🐬", hard=3, seconds=30, tries=3, mult=1.0, floor=0, hint=True, typos=True,
                 c_seconds=240, c_mistakes=4, c_groups=4, c_hints=0, c_close=True),
    "Abyss": dict(icon="🦑", hard=4, seconds=20, tries=2, mult=1.25, floor=100, hint=False, typos=True,
                  c_seconds=150, c_mistakes=3, c_groups=4, c_hints=0, c_close=False),
    "Trench": dict(icon="🌋", hard=5, seconds=12, tries=1, mult=1.5, floor=200, hint=False, typos=False,
                   c_seconds=90, c_mistakes=2, c_groups=4, c_hints=0, c_close=False),
}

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


def check_answer(question, guess, typos=True):
    """Returns (answer name, depth), or None when the guess is wrong. typos=False wants the right spelling."""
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
    if not typos:
        return None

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
def by_level(items, target, rng=random, key="hard"):
    """In random order, but the ones that suit the level come first."""
    items = list(items)
    rng.shuffle(items)
    return sorted(items, key=lambda q: abs(q[key] - target))


def unseen(questions, categories, seen):
    return [q for q in questions if q["category"] in categories and q["id"] not in seen]


def daily_dive(questions, level, day=None, seen=()):
    """Seven questions a day, the same for everyone on a level: one per topic plus a wildcard.
    Each topic goes through its questions day by day; one that this diver already had is swapped for a new one."""
    day = (day or date.today()).toordinal()
    target = LEVELS[level]["hard"]
    rng = random.Random(f"daily {level}")
    picks, rest = [], []
    for c in TOPICS_ON:
        deck = by_level([q for q in questions if q["category"] == c], target, rng)
        main = deck[:30]
        rest += deck[30:]
        rng.shuffle(main)
        picks.append(main[day % len(main)])
    wild = by_level(rest, target, rng)[:60]
    rng.shuffle(wild)
    picks.append(wild[day % len(wild)])

    for i, q in enumerate(picks):
        if q["id"] in seen:
            fresh = [f for f in unseen(questions, TOPICS_ON, seen) if f not in picks]
            same = [f for f in fresh if f["category"] == q["category"]]
            picks[i] = by_level(same or fresh, target)[0]
    random.Random(day).shuffle(picks)
    return picks


def free_dive(questions, categories, level, seen=()):
    """Random new questions that suit the level, spread evenly over the chosen topics."""
    target = LEVELS[level]["hard"]
    picks, cats = [], list(categories)
    random.shuffle(cats)
    for i in range(ROUNDS):
        fresh = [q for q in unseen(questions, categories, seen) if q not in picks]
        same = [q for q in fresh if q["category"] == cats[i % len(cats)]]
        picks.append(by_level(same or fresh, target)[0])
    random.shuffle(picks)
    return picks


def depth_of(base, level):
    """Metres for an answer. The hardest levels pay nothing for the most obvious ones."""
    rules = LEVELS[level]
    return round(base * rules["mult"]) if base >= rules["floor"] else 0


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


@lru_cache(maxsize=1)
def puzzles():
    return json.loads(PUZZLES_FILE.read_text(encoding="utf-8"))
