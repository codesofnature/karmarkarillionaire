"""Karmarkarillionaire: a deep-sea trivia dive. Run with: streamlit run code/app.py"""
import re
import time
import uuid
from datetime import date
from html import escape

import streamlit as st

import connections
import engine as eng

st.set_page_config(page_title="Karmarkarillionaire", page_icon="🤿", layout="centered")
S = st.session_state
S.setdefault("screen", "home")
S.setdefault("seen", [])
S.setdefault("name", "Diver")
if "who" not in S:
    # A random number kept in this browser, so two visitors with the same name don't share a daily dive.
    kept = st.context.cookies.get("diver", "")
    S.who = kept if re.fullmatch(r"[0-9a-f]{32}", kept) else uuid.uuid4().hex


# ---------------------------------------------------------------- look
def paint(total=0, limit=7000, gauge=False):
    f = min(1.0, total / limit)
    top = f"hsl({195 + 45 * f:.0f} {75 - 15 * f:.0f}% {30 - 20 * f:.0f}%)"
    bottom = f"hsl({225 + 25 * f:.0f} 65% {11 - 7 * f:.0f}%)"
    st.html(f"""<style>
    .stApp {{ background: linear-gradient({top}, {bottom}) fixed; }}
    [data-testid="stHeader"] {{ background: transparent; }}
    .block-container {{ max-width: 720px; padding-top: 3rem; }}
    .title {{ font-size: clamp(1.7rem, 8.5vw, 4rem); font-weight: 800; line-height: 1; text-align: center; color: #ffd166; }}
    .sub {{ text-align: center; font-size: 1.15rem; margin-top: .6rem; }}
    .top {{ display: flex; justify-content: space-between; gap: 1rem; font-weight: 600; }}
    .prompt {{ font-size: clamp(1.5rem, 5vw, 2.2rem); font-weight: 700; line-height: 1.2; margin: 1.2rem 0 .4rem; text-wrap: balance; }}
    .hint {{ color: #b9dcea; }}
    .bar {{ height: 12px; border-radius: 6px; background: #ffffff22; overflow: hidden; }}
    .bar i {{ display: block; height: 100%; background: #ffd166; transform-origin: left; animation: air linear forwards; }}
    @keyframes air {{ from {{ transform: scaleX(1); }} 75% {{ background: #ffd166; }} to {{ transform: scaleX(0); background: #ff5d5d; }} }}
    .clock {{ font-size: 1.1rem; font-weight: 700; font-variant-numeric: tabular-nums; }}
    .big {{ font-size: clamp(3rem, 14vw, 5rem); font-weight: 800; line-height: 1; text-align: center; color: #ffd166;
            animation: sink .6s ease-out; }}
    .miss {{ color: #ff9d9d; }}
    @keyframes sink {{ from {{ transform: translateY(-60px); opacity: 0; }} }}
    .center {{ text-align: center; font-size: 1.2rem; }}
    .row {{ display: flex; justify-content: space-between; gap: 1rem; padding: .3rem 0; border-bottom: 1px solid #ffffff1f; }}
    .row b {{ font-variant-numeric: tabular-nums; white-space: nowrap; }}
    .gauge {{ position: fixed; left: max(24px, calc(50vw - 470px)); top: 14vh; height: 72vh; width: 6px; border-radius: 3px; background: #ffffff22; }}
    .gauge span {{ position: absolute; left: -17px; font-size: 2rem; top: calc({f * 100:.1f}% - 20px); transition: top 1s; }}
    .gauge em {{ position: absolute; left: 20px; font-style: normal; font-size: .85rem; color: #b9dcea; white-space: nowrap; }}
    @media (max-width: 1000px) {{ .gauge {{ display: none; }} }}
    @media (prefers-reduced-motion: reduce) {{ .big {{ animation: none; }} }}
    </style>""")
    if gauge:
        st.html(f"""<div class="gauge" aria-hidden="true"><em style="top:-10px">0 m</em>
        <em style="top:calc(50% - 10px)">{limit // 2:,} m</em><em style="bottom:-10px">{limit:,} m</em><span>🤿</span></div>""")


def rows(items):
    st.html("".join(f'<div class="row"><span>{escape(str(a))}</span><b>{escape(str(b))}</b></div>' for a, b in items))


# ---------------------------------------------------------------- flow
def start(questions, mode, level):
    S.update(questions=questions, mode=mode, level=level, results=[], index=0, player=S.name.strip()[:16] or "Diver",
             dive_date=date.today().isoformat(), dive_id=time.time_ns())
    S.seen = (S.seen + [q["id"] for q in questions])[-28:]
    open_question()


def open_question():
    S.update(screen="play", tries=eng.TRIES, wrong=[], deadline=time.time() + eng.LEVELS[S.level][0])


def finish_question(answer=None, base=0, reason=""):
    depth = round(base * eng.LEVELS[S.level][1])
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
    return round(eng.ROUNDS * 1000 * eng.LEVELS[S.level][1])


def go_home():
    S.screen = "home"


def header(q):
    st.html(f"""<div class="top"><span>{eng.CATEGORIES[q['category']]} {q['category']}</span>
    <span>Dive {S.index + 1} of {len(S.questions)}</span><span>⚓ {total_depth():,} m</span></div>""")


# ---------------------------------------------------------------- screens
def home():
    paint()
    st.html(f"""<script>document.cookie = "diver={S.who}; path=/; max-age=31536000; SameSite=Lax";</script>""",
            unsafe_allow_javascript=True)
    st.html('<div class="title">Karmarkarillionaire</div>')
    trivia, links = st.tabs(["🤿 Trivia dive", "🔗 Connections"])
    with trivia:
        trivia_home()
    with links:
        connections.render()


def trivia_home():
    st.html("""<div class="sub">Name something correct. Name something <b>rare</b>.<br>The rarer your answer, the deeper you dive.</div>""")
    # A separate widget key keeps the name when this screen is not on display.
    S.name = st.text_input("Your diver name", value=S.name, max_chars=16)
    name = S.name.strip() or "Diver"
    scores = eng.load_scores()
    done = eng.daily_result(scores, name, who=S.who)

    if done:
        days = eng.streak(scores, name, S.who)
        st.success(f"Today's dive is done, {name}: **{done['depth']:,} m** {done['grid']}  \n"
                   f"🔥 {days}-day streak. New questions tomorrow!")
    else:
        st.button("🤿 Start today's dive", type="primary", width="stretch",
                  on_click=start, args=(eng.daily_dive(eng.questions()), "Daily", "Deep"))
        st.caption("Seven questions, 25 seconds each, the same for everyone today. One try a day.")

    with st.container(border=True):
        st.markdown("#### Free dive: play as much as you like")
        cats = st.pills("Topics", list(eng.CATEGORIES), selection_mode="multi", default=list(eng.CATEGORIES),
                        format_func=lambda c: f"{eng.CATEGORIES[c]} {c}")
        level = st.segmented_control("Difficulty", list(eng.LEVELS), default="Deep", required=True,
                                     format_func=lambda k: f"{k} · {eng.LEVELS[k][0]}s · x{eng.LEVELS[k][1]:g}")
        if st.button("Free dive", width="stretch", disabled=not cats, icon=":material/waves:"):
            start(eng.free_dive(eng.questions(), cats, S.seen), "Free", level)
            st.rerun()
        if not cats:
            st.caption("Pick at least one topic.")

    with st.expander("How to play"):
        st.markdown(f"""
- Type **one** answer that fits the prompt and press **Enter**.
- Obvious answers barely get you wet. Obscure ones sink you up to **1,000 m**.
- You get **{eng.TRIES} guesses** per question. Small typos are forgiven.
- Run out of air or guesses and that dive scores 0 m.
- Not sure of a rare one? A safe answer beats no answer.""")
    with st.expander("Leaderboard"):
        tabs = st.tabs(["Today's dive", "Best free dives"])
        today = date.today().isoformat()
        boards = ([s for s in scores if s["mode"] == "Daily" and s["date"] == today],
                  [s for s in scores if s["mode"] == "Free"])
        for tab, board in zip(tabs, boards):
            with tab:
                board = sorted(board, key=lambda s: -s["depth"])[:10]
                if board:
                    rows((f"{i}. {s['name']}  {s['grid']}", f"{s['depth']:,} m") for i, s in enumerate(board, 1))
                else:
                    st.caption("No dives yet. Be the first!")


@st.fragment(run_every=1.0)
def clock():
    left = S.get("deadline", 0) - time.time()
    if S.screen == "play" and left <= 0:
        finish_question(reason="You ran out of air!")
        st.rerun()
    st.html(f'<div class="clock">🫧 {max(0, int(left + .99))}s of air &nbsp; {"❤️" * S.tries}</div>')


def play():
    q = S.questions[S.index]
    paint(total_depth(), max_depth(), gauge=True)
    header(q)
    st.html(f'<div class="prompt">{escape(q["prompt"])}</div><div class="hint">{escape(q["hint"])}</div>')
    seconds = eng.LEVELS[S.level][0]
    # A negative delay keeps the bar in step with the real clock after a wrong guess.
    used = seconds - (S.deadline - time.time())
    st.html(f'<div class="bar"><i style="animation-duration:{seconds}s;animation-delay:-{used:.2f}s"></i></div>')
    clock()
    with st.form(f"form_{S.dive_id}_{S.index}", clear_on_submit=True, border=False):
        guess = st.text_input("Your answer", placeholder="Type an answer, press Enter", max_chars=60, autocomplete="off")
        sent = st.form_submit_button("Dive!", type="primary", width="stretch")
    if S.wrong:
        st.error("Not accepted: " + ", ".join(w.replace("*", "").replace("[", "(") for w in S.wrong))
    if st.button("Skip this one", type="tertiary"):
        finish_question(reason="You skipped this one.")
        st.rerun()
    st.html(f"""<script>/* {S.index}-{len(S.wrong)} */
    setTimeout(() => document.querySelector('.stTextInput input')?.focus(), 150);</script>""", unsafe_allow_javascript=True)

    if sent and guess.strip():
        if time.time() > S.deadline + 1:
            finish_question(reason="You ran out of air!")
        elif found := eng.check_answer(q, guess):
            finish_question(*found)
        else:
            S.wrong.append(guess.strip())
            S.tries -= 1
            if S.tries == 0:
                finish_question(reason="Out of guesses!")
        st.rerun()


def reveal():
    q, r = S.questions[S.index], S.results[-1]
    paint(total_depth(), max_depth(), gauge=True)
    header(q)
    if r["answer"]:
        cheer = ("Safe, but shallow." if r["base"] < 300 else "Nice and deep!" if r["base"] < 600
                 else "Wow, that's a rare one!" if r["base"] < 850 else "ABYSSAL! Hardly anyone says that!")
        st.html(f'<div class="big">{r["depth"]:,} m</div><div class="center"><b>{escape(r["answer"])}</b><br>{cheer}</div>')
        if r["base"] >= 850:
            st.balloons()
    else:
        st.html(f'<div class="big miss">0 m</div><div class="center">{escape(r["reason"])}</div>')
    last = S.index + 1 == len(S.questions)
    st.button("See your results" if last else "Next dive", type="primary", width="stretch", on_click=next_question,
              shortcut="Enter", key=f"next_{S.dive_id}_{S.index}")

    st.markdown(f"**{q['prompt']}**: you could have said")
    ranked = sorted(q["answers"].items(), key=lambda kv: kv[1]["depth"])
    n = len(ranked)
    sample = [ranked[i] for i in sorted({0, n // 4, n // 2, 3 * n // 4, n - 2, n - 1}) if i >= 0]
    mult = eng.LEVELS[S.level][1]
    rows((k, f"{round(v['depth'] * mult):,} m") for k, v in sample)
    with st.expander(f"All {n} accepted answers"):
        st.write(", ".join(k.replace("*", "\\*").replace("#", "\\#") for k, _ in ranked))


def end():
    total = total_depth()
    paint(total, max_depth(), gauge=True)
    title, emoji, message = eng.rank_for(total, eng.LEVELS[S.level][1])
    st.html(f"""<div class="center">{escape(S.player)}, you reached</div><div class="big">{total:,} m</div>
    <div class="center"><b>{emoji} {title}</b><br>{message}</div>""")
    rows((f"{eng.square(r['base'])} {q['prompt']}: {r['answer'] or '(no answer)'}", f"{r['depth']:,} m")
         for q, r in zip(S.questions, S.results))
    label = f"Daily {S.dive_date}" if S.mode == "Daily" else f"Free dive ({S.level})"
    st.caption("Copy this to challenge a friend:")
    st.code(f"Karmarkarillionaire 🤿 {label}\n{grid()} {total:,} m\n{emoji} {title}", language=None)
    st.button("Back to the surface", type="primary", width="stretch", on_click=go_home)


{"home": home, "play": play, "reveal": reveal, "end": end}[S.screen]()
