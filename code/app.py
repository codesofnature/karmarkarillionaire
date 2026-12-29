"""Karmarkarillionaire: a deep-sea trivia dive. Run with: streamlit run code/app.py"""
import sys
import time
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

# After an update the server may still hold the old version of the other files in memory: then load them all again.
HERE = Path(__file__).resolve().parent
PARTS = ("engine", "look", "memory", "connections")
VERSION = [f.stat().st_mtime_ns for f in [HERE / f"{p}.py" for p in PARTS]
           + [HERE.parent / "data" / f for f in ("questions.json", "connections.json")]]
if any(p in sys.modules and getattr(sys.modules[p], "loaded_version", None) != VERSION for p in PARTS):
    for p in PARTS:
        sys.modules.pop(p, None)

import connections
import engine as eng
import look
import memory

for p in (connections, eng, look, memory):
    p.loaded_version = VERSION

st.set_page_config(page_title="Karmarkarillionaire", page_icon="🤿", layout="centered")
S = st.session_state
S.setdefault("screen", "home")
S.setdefault("name", "Diver")
S.setdefault("pick", "Deep")
S.setdefault("cats", eng.TOPICS_ON)
memory.load()


# ---------------------------------------------------------------- flow
def start(questions, mode, level):
    S.update(questions=questions, mode=mode, level=level, results=[], index=0, player=S.name.strip()[:16] or "Diver",
             dive_date=date.today().isoformat(), dive_id=time.time_ns())
    open_question()


def open_question():
    S.seen = S.seen | {S.questions[S.index]["id"]}
    rules = eng.LEVELS[S.level]
    S.update(screen="play", tries=rules["tries"], wrong=[], deadline=time.time() + rules["seconds"])


def finish_question(answer=None, base=0, reason=""):
    depth = eng.depth_of(base, S.level)
    if answer and not depth:
        base, reason = 0, f"Correct, but too obvious to count in the {S.level}."
    S.results.append({"answer": answer, "base": base, "depth": depth, "reason": reason})
    S.screen = "reveal"


def next_question():
    S.index += 1
    if S.index < len(S.questions):
        return open_question()
    S.screen = "end"
    entry = {"name": S.player, "mode": "Daily" if S.mode == "Daily" else "Free", "level": S.level,
             "depth": total_depth(), "date": S.dive_date, "grid": grid(), "who": S.who}
    already = S.mode == "Daily" and eng.daily_result(eng.load_scores(), S.player, date.fromisoformat(S.dive_date), S.who)
    if not already:
        eng.save_score(entry)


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
    <span>Dive {S.index + 1} of {len(S.questions)}</span><span>⚓ {total_depth():,} m</span></div>""")


def keep(widget, value):
    """Puts a remembered choice back in its widget after another screen was shown."""
    if widget not in S:
        S[widget] = value


# ---------------------------------------------------------------- screens
def home():
    look.paint()
    memory.sync()
    look.title("Karmarkarillionaire")
    keep("w_pick", S.pick)
    S.pick = st.segmented_control("Difficulty, for both games", list(eng.LEVELS), key="w_pick", required=True, width="stretch",
                                  format_func=lambda k: f"{eng.LEVELS[k]['icon']} {k}")
    trivia, links = st.tabs(["🤿 Trivia dive", "🔗 Connections"])
    with trivia:
        trivia_home()
    with links:
        connections.home(S.pick)


def level_text(k):
    v = eng.LEVELS[k]
    questions = {1: "The easiest questions", 2: "Easy questions", 3: "Medium questions", 4: "Hard questions", 5: "The hardest questions"}[v["hard"]]
    text = f"**{v['icon']} {k}:** {questions}, **{v['seconds']} seconds** and {v['tries']} {'guesses' if v['tries'] > 1 else 'guess'} each, depth x{v['mult']:g}."
    if not v["hint"]:
        text += f" No hints{'' if v['typos'] else ', no typos forgiven'}, and very obvious answers score nothing."
    return text


def trivia_home():
    st.html("""<div class="sub">Name something correct. Name something <b>rare</b>.<br>The rarer your answer, the deeper you dive.</div>""")
    st.markdown(level_text(S.pick))
    keep("w_name", S.name)
    S.name = st.text_input("Your diver name", key="w_name", max_chars=16)
    name = S.name.strip() or "Diver"
    scores = eng.load_scores()
    done = eng.daily_result(scores, name, who=S.who)

    if done:
        days = eng.streak(scores, name, S.who)
        st.success(f"Today's dive is done, {name}: **{done['depth']:,} m** {done['grid']}  \n"
                   f"🔥 {days}-day streak. New questions tomorrow!")
    else:
        if st.button("🤿 Start today's dive", type="primary", width="stretch",
                     disabled=len(eng.unseen(eng.questions(), eng.TOPICS_ON, S.seen)) < eng.ROUNDS):
            start(eng.daily_dive(eng.questions(), S.pick, seen=S.seen), "Daily", S.pick)
            st.rerun()
        st.caption("Seven questions, one from each topic and a wildcard. One try a day, at the difficulty you picked.")

    with st.container(border=True):
        st.markdown("#### Free dive: play as much as you like")
        keep("w_cats", S.cats)
        S.cats = cats = st.pills("Topics", list(eng.CATEGORIES), selection_mode="multi", key="w_cats",
                                 format_func=lambda c: f"{eng.CATEGORIES[c]} {c}")
        fresh = len(eng.unseen(eng.questions(), cats, S.seen))
        if st.button("Free dive", width="stretch", disabled=fresh < eng.ROUNDS, icon=":material/waves:"):
            start(eng.free_dive(eng.questions(), cats, S.pick, S.seen), "Free", S.pick)
            st.rerun()
        if not cats:
            st.caption("Pick at least one topic.")
        elif fresh >= eng.ROUNDS:
            st.caption(f"{fresh} questions here that you haven't had yet. No question ever comes back.")
        else:
            st.warning("You have had nearly every question in these topics. Pick another topic, or start these over.")
            st.button("Start these topics over", on_click=memory.forget,
                      args=([q["id"] for q in eng.questions() if q["category"] in cats],))

    with st.expander("How to play"):
        st.markdown("""
- Type **one** answer that fits the prompt and press **Enter**.
- Obvious answers barely get you wet. Obscure ones sink you up to **1,000 m**, times the depth of your level.
- Run out of air or guesses and that dive scores 0 m.
- Not sure of a rare one? A safe answer beats no answer.
- A question you have seen never comes back in this browser.""")
        st.table([{"Level": f"{v['icon']} {k}", "Air": f"{v['seconds']} s", "Guesses": str(v["tries"]), "Depth": f"x{v['mult']:g}",
                   "Hints": "yes" if v["hint"] else "no", "Scores from": f"{v['floor']} m" if v["floor"] else "any answer"}
                  for k, v in eng.LEVELS.items()])
    with st.expander("Leaderboard"):
        tabs = st.tabs(["Today's dive", "Best free dives"])
        today = date.today().isoformat()
        boards = ([s for s in scores if s["mode"] == "Daily" and s["date"] == today],
                  [s for s in scores if s["mode"] == "Free"])
        for tab, board in zip(tabs, boards):
            with tab:
                leaderboard(board)


def leaderboard(board):
    board = sorted(board, key=lambda s: -s["depth"])[:10]
    if board:
        look.rows((f"{i}. {s['name']}  {s['grid']}  {s.get('level', '')}", f"{s['depth']:,} m") for i, s in enumerate(board, 1))
    else:
        st.caption("No dives yet. Be the first!")


@st.fragment(run_every=1.0)
def clock():
    left = S.get("deadline", 0) - time.time()
    if S.screen == "play" and left <= 0:
        finish_question(reason="You ran out of air!")
        st.rerun()
    look.clock_face(left, eng.LEVELS[S.level]["seconds"], S.tries)


def play():
    q, rules = S.questions[S.index], eng.LEVELS[S.level]
    look.paint(total_depth(), max_depth(), gauge=True)
    memory.sync()
    header(q)
    hint = f'<div class="hint">{escape(q["hint"])}</div>' if rules["hint"] else ""
    st.html(f'<div class="prompt">{escape(q["prompt"])}</div>{hint}')
    look.air(rules["seconds"], S.deadline, time.time())
    clock()
    with st.form(f"form_{S.dive_id}_{S.index}", clear_on_submit=True, border=False):
        guess = st.text_input("Your answer", placeholder="Type an answer, press Enter", max_chars=60, autocomplete="off")
        sent = st.form_submit_button("Dive!", type="primary", width="stretch")
    if S.wrong:
        shake = "shake" if len(S.wrong) % 2 else "shake2"
        st.html(f'<div class="wrong" role="alert" style="animation:{shake} .6s">Not accepted: {escape(", ".join(S.wrong))}</div>')
    if st.button("Skip this one", type="tertiary"):
        finish_question(reason="You skipped this one.")
        st.rerun()
    st.html(f"""<script>/* {S.dive_id}-{S.index}-{len(S.wrong)} */
    setTimeout(() => {{ const box = document.querySelector('.stTextInput input'); if (!box) return;
      // Phones would otherwise "correct" the answer.
      for (const [k, v] of [["autocorrect", "off"], ["autocapitalize", "off"], ["spellcheck", "false"], ["enterkeyhint", "go"]]) box.setAttribute(k, v);
      box.focus(); }}, 150);</script>""", unsafe_allow_javascript=True)

    if sent and guess.strip():
        if time.time() > S.deadline + 1:
            finish_question(reason="You ran out of air!")
        elif found := eng.check_answer(q, guess, rules["typos"]):
            finish_question(*found)
        else:
            S.wrong.append(guess.strip())
            S.tries -= 1
            if S.tries == 0:
                finish_question(reason="Out of guesses!")
        st.rerun()


def reveal():
    q, r = S.questions[S.index], S.results[-1]
    look.paint(total_depth(), max_depth(), gauge=True)
    header(q)
    if r["depth"]:
        cheer = ("Safe, but shallow." if r["base"] < 300 else "Nice and deep!" if r["base"] < 600
                 else "Wow, that's a rare one!" if r["base"] < 850 else "ABYSSAL! Hardly anyone says that!")
        if r["base"] >= 600:
            look.burst("💎🐚⭐🫧" if r["base"] >= 850 else "🫧🐚")
        look.drop("🤿")
        look.big(r["depth"], f"{S.dive_id}{S.index}")
        st.html(f'<div class="center"><b>{escape(r["answer"])}</b><br>{cheer}</div>')
    else:
        said = f"<b>{escape(r['answer'])}</b><br>" if r["answer"] else ""
        st.html(f'<div class="big miss">0 m</div><div class="center">{said}{escape(r["reason"])}</div>')
    last = S.index + 1 == len(S.questions)
    st.button("See your results" if last else "Next dive", type="primary", width="stretch", on_click=next_question,
              shortcut="Enter", key=f"next_{S.dive_id}_{S.index}")

    st.markdown(f"**{q['prompt']}**: you could have said")
    ranked = sorted(q["answers"].items(), key=lambda kv: kv[1]["depth"])
    n = len(ranked)
    sample = [ranked[i] for i in sorted({0, n // 4, n // 2, 3 * n // 4, n - 2, n - 1}) if i >= 0]
    look.rows((k, f"{eng.depth_of(v['depth'], S.level):,} m") for k, v in sample)
    with st.expander(f"All {n} accepted answers"):
        st.text(", ".join(k for k, _ in ranked))


def end():
    total = total_depth()
    look.paint(total, max_depth(), gauge=True)
    title, emoji, message = eng.rank_for(total, eng.LEVELS[S.level]["mult"])
    if total:
        look.burst(f"{emoji}🫧⭐🐚")
    look.drop(emoji)
    st.html(f'<div class="center">{escape(S.player)}, you reached</div>')
    look.big(total, f"{S.dive_id}end")
    st.html(f'<div class="center"><b>{title}</b><br>{message}</div>')
    look.rows((f"{eng.square(r['base'])} {q['prompt']}: {r['answer'] or '(no answer)'}", f"{r['depth']:,} m")
              for q, r in zip(S.questions, S.results))
    label = f"Daily {S.dive_date} ({S.level})" if S.mode == "Daily" else f"Free dive ({S.level})"
    st.caption("Copy this to challenge a friend:")
    st.code(f"Karmarkarillionaire 🤿 {label}\n{grid()} {total:,} m\n{emoji} {title}", language=None)
    st.button("Back to the surface", type="primary", width="stretch", on_click=go_home)


def puzzle():
    look.paint(connections.depth(), 1000 * eng.LEVELS[S.c_level]["mult"])
    memory.sync()
    connections.screen(go_home)


{"home": home, "play": play, "reveal": reveal, "end": end, "puzzle": puzzle}[S.screen]()
