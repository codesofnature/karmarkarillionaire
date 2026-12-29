"""Karmarkarillionaire: a deep-sea trivia dive. Run with: streamlit run code/app.py"""
import sys
import time
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

# After an update the server may still hold the old version of the other files in memory: then load them all again.
HERE = Path(__file__).resolve().parent
PARTS = ("engine", "look", "memory", "cards", "connections")
VERSION = [f.stat().st_mtime_ns for f in [HERE / f"{p}.py" for p in PARTS]
           + [HERE.parent / "data" / f for f in ("questions.json", "connections.json")]]
if any(p in sys.modules and getattr(sys.modules[p], "loaded_version", None) != VERSION for p in PARTS):
    for p in PARTS:
        sys.modules.pop(p, None)

import cards
import connections
import engine as eng
import look
import memory

for p in (cards, connections, eng, look, memory):
    p.loaded_version = VERSION

st.set_page_config(page_title="Karmarkarillionaire", page_icon="🤿", layout="centered")
S = st.session_state
S.setdefault("screen", "home")
S.setdefault("pick", "Deep")
S.setdefault("cats", eng.TOPICS_ON)
memory.load()


# ---------------------------------------------------------------- flow
def start(questions, mode, level):
    S.update(questions=questions, mode=mode, level=level, results=[], index=0, dive_date=date.today().isoformat(), dive_id=time.time_ns())
    open_question()


def open_question():
    S.seen = S.seen | {S.questions[S.index]["id"]}
    rules = eng.LEVELS[S.level]
    S.update(screen="play", tries=rules["tries"], wrong=[], deadline=time.time() + rules["seconds"])


def finish_question(answer=None, base=0, reason=""):
    depth = eng.depth_of(base, S.level)
    if answer and not depth:
        base, reason = 0, "Too obvious"
    S.results.append({"answer": answer, "base": base, "depth": depth, "reason": reason})
    S.screen = "reveal"


def next_question():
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
    S.screen = "home"


def header(q):
    st.html(f"""<div class="top"><span>{eng.CATEGORIES[q['category']]} {q['category']}</span>
    <span>{S.index + 1}/{len(S.questions)}</span><span>⚓ {total_depth():,} m</span></div>""")


def keep(widget, value):
    """Puts a remembered choice back in its widget after another screen was shown."""
    if widget not in S:
        S[widget] = value


# ---------------------------------------------------------------- screens
def home():
    """Difficulty and topics first, then the game. After that only the game is on screen."""
    look.paint()
    memory.sync()
    look.title("Karmarkarillionaire")
    keep("w_pick", S.pick)
    S.pick = st.segmented_control("Difficulty", list(eng.LEVELS), key="w_pick", required=True, width="stretch", label_visibility="collapsed",
                                  format_func=lambda k: f"{eng.LEVELS[k]['icon']} {k}")
    keep("w_cats", S.cats)
    S.cats = st.pills("Topics", list(eng.CATEGORIES), selection_mode="multi", key="w_cats", label_visibility="collapsed",
                      format_func=lambda c: f"{eng.CATEGORIES[c]} {c}")
    topic_ids = [q["id"] for q in eng.questions() if q["category"] in S.cats]
    if not S.cats or len(set(topic_ids) - S.seen) >= eng.ROUNDS:
        if st.button("🤿 Trivia dive", type="primary", width="stretch", disabled=not S.cats):
            start(eng.free_dive(eng.questions(), S.cats, S.pick, S.seen), "Free", S.pick)
            st.rerun()
    else:
        st.button("🤿 These topics are used up. Start over", width="stretch", on_click=memory.forget, args=(topic_ids,))
    connections.home(S.pick)

    done = eng.daily_result(eng.load_scores(), S.who)
    if done:
        st.html(f'<div class="center">Today: <b>{done["depth"]:,} m</b> {done["grid"]} 🔥 {eng.streak(eng.load_scores(), S.who)}</div>')
    elif len(eng.unseen(eng.questions(), eng.TOPICS_ON, S.seen)) >= eng.ROUNDS:
        if st.button("Today's dive", type="tertiary", width="stretch"):
            start(eng.daily_dive(eng.questions(), S.pick, seen=S.seen), "Daily", S.pick)
            st.rerun()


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
        else:
            S.wrong.append(guess.strip())
            S.tries -= 1
            if S.tries == 0:
                finish_question(reason="Out of guesses")
        st.rerun()


def reveal():
    q, r = S.questions[S.index], S.results[-1]
    look.paint(total_depth(), max_depth(), gauge=True)
    header(q)
    if r["depth"]:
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
    with st.expander("All answers"):
        st.text(", ".join(k for k, _ in ranked))


def end():
    total = total_depth()
    look.paint(total, max_depth(), gauge=True)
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
    memory.sync()
    connections.screen(go_home)


{"home": home, "play": play, "reveal": reveal, "end": end, "puzzle": puzzle}[S.screen]()
