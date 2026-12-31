"""Karmarkarillionaire: a deep-sea trivia dive. Run with: streamlit run code/app.py"""
import sys
import threading
import time
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

# After an update the server may still hold the old version of the other files in memory: then load them all again.
HERE = Path(__file__).resolve().parent
PARTS = ("engine", "look", "memory", "cards", "connections", "menu", "wordfish")
VERSION = [f.stat().st_mtime_ns for f in [HERE / f"{p}.py" for p in PARTS]
           + [HERE.parent / "data" / f for f in ("questions.json", "connections.json", "words.json")]]
# One visitor at a time, or players who arrive together right after an update pull the files away from each other.
with sys.__dict__.setdefault("karma_loading", threading.RLock()):
    if any(p in sys.modules and getattr(sys.modules[p], "loaded_version", None) != VERSION for p in PARTS):
        for p in PARTS:
            sys.modules.pop(p, None)

    import cards
    import connections
    import engine as eng
    import look
    import memory
    import menu
    import wordfish

    for p in (cards, connections, eng, look, memory, menu, wordfish):
        p.loaded_version = VERSION

st.set_page_config(page_title="Karmarkarillionaire", page_icon="🤿", layout="centered")
S = st.session_state
S.setdefault("screen", "home")
S.setdefault("pick", "Deep")
S.setdefault("visit", 0)
memory.load()


# ---------------------------------------------------------------- flow
def start(questions, mode, level):
    S.update(questions=questions, mode=mode, level=level, results=[], index=0, dive_date=date.today().isoformat(), dive_id=time.time_ns())
    open_question()


def open_question():
    S.seen = S.seen | {S.questions[S.index]["id"]}
    rules = eng.LEVELS[S.level]
    S.update(screen="play", tries=rules["tries"], wrong=[], deadline=time.time() + rules["seconds"])


def choose():
    """A game was picked on the start screen. What is used up starts over."""
    sent = S.menu.go or {}
    game, cats = sent.get("game"), [c for c in eng.CATEGORIES if c in sent.get("cats", [])]
    if S.screen != "home" or sent.get("level") not in eng.LEVELS or (game != "daily" and not cats):
        return
    S.update(pick=sent["level"], cats=cats or S.cats, picked=S.get("picked") or set(cats) != set(S.cats))
    if game == "trivia":
        if len(eng.unseen(eng.questions(), cats, S.seen)) < eng.ROUNDS:
            memory.forget("seen", [q["id"] for q in eng.questions() if q["category"] in cats])
        start(eng.free_dive(eng.questions(), cats, S.pick, S.seen), "Free", S.pick)
    elif game == "connections":
        if not connections.fresh():
            memory.forget("seen_puzzles", [p["id"] for p in connections.chosen()])
        connections.start(S.pick)
    elif game == "wordfish":
        if not wordfish.fresh():
            memory.forget("seen_words", [w["id"] for w in wordfish.chosen()])
        wordfish.start(S.pick)
    elif game == "daily" and daily_open():
        start(eng.daily_dive(eng.questions(), S.pick, seen=S.seen), "Daily", S.pick)


def daily_open():
    return not eng.daily_result(eng.load_scores(), S.who) and len(eng.unseen(eng.questions(), eng.TOPICS_ON, S.seen)) >= eng.ROUNDS


def finish_question(answer=None, base=0, reason=""):
    depth = eng.depth_of(base, S.level)
    if answer and not depth:
        base, reason = 0, "Too obvious"
    S.results.append({"answer": answer, "base": base, "depth": depth, "reason": reason, "left": max(0.0, S.deadline - time.time())})
    S.update(screen="reveal", shown=time.time())


def next_question():
    if S.screen != "reveal":
        return  # a second quick tap, or a tap just as it moved on by itself
    S.index += 1
    if S.index < len(S.questions):
        return open_question()
    S.screen = "end"
    # Only the daily dive is kept, for the result and the streak on the home screen.
    if S.mode == "Daily" and not eng.daily_result(eng.load_scores(), S.who, date.fromisoformat(S.dive_date)):
        eng.save_score({"name": "Diver", "mode": "Daily", "level": S.level, "depth": total_depth(), "date": S.dive_date,
                        "grid": grid(), "who": S.who})


def total_depth():
    return sum(r["depth"] for r in S.results)


def grid():
    return "".join(eng.square(r["base"]) for r in S.results)


def max_depth():
    return round(eng.ROUNDS * 1000 * eng.LEVELS[S.level]["mult"])


def go_home():
    S.update(screen="home", visit=S.visit + 1)


def header(q):
    st.html(f"""<div class="top"><span>{eng.CATEGORIES[q['category']]} {q['category']}</span>
    <span>{S.index + 1}/{len(S.questions)}</span><span>⚓ {total_depth():,} m</span></div>""")


# ---------------------------------------------------------------- screens
def home():
    """Difficulty and topics first, then the game. After that only the game is on screen."""
    look.paint()
    memory.sync()
    left = {c: len(eng.unseen(eng.questions(), [c], S.seen)) for c in eng.CATEGORIES}
    # A new player begins with one topic by chance, until they choose for themselves.
    if "cats" not in S or (not S.get("picked") and sum(left[c] for c in S.cats) < eng.ROUNDS):
        S.cats = eng.random_topic(eng.questions(), S.seen)
    look.title("Karmarkarillionaire")
    menu.show(choose, id=f"{S.visit} {S.cats}", level=S.pick, cats=S.cats, rounds=eng.ROUNDS, daily=daily_open(),
              levels=[[v["icon"], k] for k, v in eng.LEVELS.items()],
              topics=[[icon, eng.SHORT.get(c, c), c, left[c]] for c, icon in eng.CATEGORIES.items()])
    if done := eng.daily_result(eng.load_scores(), S.who):
        st.html(f'<div class="center">Today: <b>{done["depth"]:,} m</b> {done["grid"]} 🔥 {eng.streak(eng.load_scores(), S.who)}</div>')


@st.fragment(run_every=1.0)
def clock():
    left = S.get("deadline", 0) - time.time()
    if S.screen == "play" and left <= 0:
        finish_question(reason="Out of air")
        st.rerun()
    look.clock_face(left, eng.LEVELS[S.level]["seconds"], S.tries)


def play():
    q, rules = S.questions[S.index], eng.LEVELS[S.level]
    look.paint(total_depth(), max_depth(), gauge=True)
    look.home_button(go_home)
    memory.sync()
    header(q)
    hint = f'<details class="hint"><summary>💡</summary>{escape(q["hint"])}</details>' if rules["hint"] else ""
    st.html(f'<div class="prompt">{escape(q["prompt"])}</div>{hint}')
    look.air(rules["seconds"], S.deadline, time.time())
    clock()
    with st.form(f"form_{S.dive_id}_{S.index}", clear_on_submit=True, border=False):
        guess = st.text_input("Your answer", label_visibility="collapsed", placeholder="Your answer", max_chars=60, autocomplete="off")
        sent = st.form_submit_button("Dive", type="primary", width="stretch")
    if S.wrong:
        shake = "shake" if len(S.wrong) % 2 else "shake2"
        st.html(f'<div class="wrong" role="alert" style="animation:{shake} .6s">✗ {escape(", ".join(S.wrong))}</div>')
    if st.button("Skip", type="tertiary"):
        finish_question(reason="Skipped")
        st.rerun()
    st.html(f"""<script>/* {S.dive_id}-{S.index}-{len(S.wrong)} */
    setTimeout(() => {{ const box = document.querySelector('.stTextInput input'); if (!box) return;
      // Phones would otherwise "correct" the answer.
      for (const [k, v] of [["autocorrect", "off"], ["autocapitalize", "off"], ["spellcheck", "false"], ["enterkeyhint", "go"]]) box.setAttribute(k, v);
      box.focus(); }}, 150);</script>""", unsafe_allow_javascript=True)

    if sent and guess.strip():
        if time.time() > S.deadline + 1:
            finish_question(reason="Out of air")
        elif found := eng.check_answer(q, guess, rules["typos"]):
            finish_question(*found)
        elif eng.normalize(guess) not in [eng.normalize(w) for w in S.wrong]:  # the same wrong guess costs nothing twice
            S.wrong.append(guess.strip())
            S.tries -= 1
            if S.tries == 0:
                finish_question(reason="Out of guesses")
        st.rerun()


@st.fragment(run_every=1.0)
def move_on():
    """After a right answer, or when the time ran out, the next question comes by itself."""
    if S.screen == "reveal" and time.time() - S.shown >= (4 if S.results[-1]["depth"] else 3):
        next_question()
        st.rerun()


def badges():
    """What was special about the last right answer, the best first."""
    r, streak, seconds = S.results[-1], 0, eng.LEVELS[S.level]["seconds"]
    for x in reversed(S.results):
        if not x["depth"]:
            break
        streak += 1
    found = []
    if streak == len(S.questions):
        found.append("🏆 Perfect dive")
    elif streak >= 3:
        found.append(f"🔥 {streak} in a row")
    if r["base"] >= 850:
        found.append("💎 Rare find")
    if r["left"] >= seconds * .85:
        found.append("⚡ Lightning")
    elif r["left"] <= seconds * .1:
        found.append("🫧 Last breath")
    if len(S.results) > 1 and streak == 1:
        found.append("💪 Comeback")
    if r["base"] >= 600 and r["base"] < 850:
        found.append("🐚 Deep find")
    return found


def reveal():
    q, r = S.questions[S.index], S.results[-1]
    look.paint(total_depth(), max_depth(), gauge=True)
    look.home_button(go_home)
    header(q)
    if r["depth"]:
        look.cheer(f"{S.dive_id}{S.index}", badges(), look.DESI if q["category"].startswith("Indian") else look.CHEERS)
        if r["base"] >= 600:
            look.burst("💎🐚⭐🫧" if r["base"] >= 850 else "🫧🐚")
        look.drop("🤿")
        look.big(r["depth"], f"{S.dive_id}{S.index}")
        st.html(f'<div class="center"><b>{escape(r["answer"])}</b></div>')
    else:
        said = f"<b>{escape(r['answer'])}</b><br>" if r["answer"] else ""
        st.html(f'<div class="big miss">0 m</div><div class="center">{said}{escape(r["reason"])}</div>')
    last = S.index + 1 == len(S.questions)
    st.button("Results" if last else "Next", type="primary", width="stretch", on_click=next_question,
              shortcut="Enter", key=f"next_{S.dive_id}_{S.index}")

    st.html(f'<div class="asked">{escape(q["prompt"])}</div>')
    ranked = sorted(q["answers"].items(), key=lambda kv: kv[1]["depth"])
    n = len(ranked)
    sample = [ranked[i] for i in sorted({0, n // 3, 2 * n // 3, n - 1}) if i >= 0]
    look.rows((k, f"{eng.depth_of(v['depth'], S.level):,} m") for k, v in sample)
    if r["depth"] or r["reason"] == "Out of air":
        move_on()


def end():
    total = total_depth()
    look.paint(total, max_depth(), gauge=True)
    look.home_button(go_home)
    title, emoji, _ = eng.rank_for(total, eng.LEVELS[S.level]["mult"])
    if total:
        look.burst(f"{emoji}🫧⭐🐚")
    look.drop(emoji)
    look.big(total, f"{S.dive_id}end")
    st.html(f'<div class="center"><b>{title}</b></div>')
    look.rows((f"{eng.square(r['base'])} {q['prompt']}: {r['answer'] or '(no answer)'}", f"{r['depth']:,} m")
              for q, r in zip(S.questions, S.results))
    label = f"Daily {S.dive_date} ({S.level})" if S.mode == "Daily" else f"Free dive ({S.level})"
    st.code(f"Karmarkarillionaire 🤿 {label}\n{grid()} {total:,} m\n{emoji} {title}", language=None)
    st.button("Home", type="primary", width="stretch", on_click=go_home)


def puzzle():
    look.paint(connections.depth(), 1000 * eng.LEVELS[S.c_level]["mult"])
    look.home_button(go_home)
    memory.sync()
    connections.screen(go_home)


def fish():
    look.paint(wordfish.depth(), 1000 * eng.LEVELS[S.w_level]["mult"])
    look.home_button(go_home)
    memory.sync()
    wordfish.screen(go_home)


{"home": home, "play": play, "reveal": reveal, "end": end, "puzzle": puzzle, "fish": fish}[S.screen]()
