"""Connections: find the hidden groups of four related words before the air runs out."""
import random
import time
from datetime import date
from html import escape

import streamlit as st

import engine as eng
import look
import memory

COLORS = ["#ffd166", "#7bdcb5", "#c9a7ff", "#ff9e80"]
SQUARES = "🟨🟩🟪🟧"
S = st.session_state


def fresh():
    """The puzzles this browser has not had yet. Mythology ones only when switched on."""
    return [p for p in eng.puzzles() if p["id"] not in S.seen_puzzles and (S.get("c_myth") or not p.get("myth"))]


def start(level):
    left = fresh()
    if not left:
        S.screen = "home"
        return
    rules = eng.LEVELS[level]
    p = eng.by_level(left, rules["hard"], key="level")[0]
    groups = p["groups"][:rules["c_groups"]]
    words = [w for g in groups for w in g["words"]]
    random.shuffle(words)
    S.seen_puzzles = S.seen_puzzles | {p["id"]}
    S.update(screen="puzzle", c_id=p["id"], c_level=level, c_groups=groups, c_words=words, c_picked=[], c_solved=[], c_tried=[],
             c_slips=0, c_hinted=[], c_note="", c_bad=False, c_deal=S.get("c_deal", 0) + 1, c_end="", c_left=0.0, c_saved=False,
             c_deadline=time.time() + rules["c_seconds"], c_player=S.name.strip()[:16] or "Diver")


def finish(how):
    """how: won, lost, time or quit."""
    S.update(c_end=how, c_left=max(0.0, S.c_deadline - time.time()), c_picked=[])


def depth():
    """Metres: up to 600 for the groups and, once all are found, 250 for the air left and 150 for few mistakes."""
    rules = eng.LEVELS[S.c_level]
    m = 600 * len(S.c_solved) / len(S.c_groups)
    if S.c_end == "won":
        m += 250 * S.c_left / rules["c_seconds"] + 150 * (1 - S.c_slips / rules["c_mistakes"])
    return round(m * rules["mult"])


def toggle(word):
    if word in S.c_picked:
        S.c_picked.remove(word)
    elif len(S.c_picked) < 4 and word in S.c_words:
        S.c_picked.append(word)
    S.c_note = ""


def clear():
    S.c_picked = []


def shuffle():
    random.shuffle(S.c_words)
    S.c_deal += 1


def hint():
    left = [i for i in range(len(S.c_groups)) if i not in S.c_solved + S.c_hinted]
    if left and len(S.c_hinted) < eng.LEVELS[S.c_level]["c_hints"]:
        S.c_hinted.append(random.choice(left))


def submit():
    guess = set(S.c_picked)
    if len(guess) != 4 or S.c_end:
        return
    if time.time() > S.c_deadline + 1:
        return finish("time")
    S.c_bad = False
    if guess in S.c_tried:
        S.c_note = "You already tried that group."
        return
    S.c_tried.append(guess)
    match = [len(guess & set(g["words"])) for g in S.c_groups]
    rules = eng.LEVELS[S.c_level]
    if max(match) == 4:
        S.c_solved.append(match.index(4))
        S.c_words = [w for w in S.c_words if w not in guess]
        S.c_picked, S.c_note = [], ""
        if len(S.c_solved) == len(S.c_groups):
            finish("won")
    else:
        S.c_slips += 1
        S.c_bad = True
        S.c_note = "So close: one word away!" if max(match) == 3 and rules["c_close"] else "Not a group. Try again."
        if S.c_slips >= rules["c_mistakes"]:
            finish("lost")


# ---------------------------------------------------------------- the tab on the home screen
def home(level):
    r = eng.LEVELS[level]
    st.html(f"""<div class="sub">Find {r['c_groups']} hidden groups of four related words.<br>
    Watch out for words that seem to fit <b>twice</b>.</div>""")
    text = (f"**{r['icon']} {level}:** {r['c_groups'] * 4} words, **{r['c_seconds'] // 60}:{r['c_seconds'] % 60:02} minutes** of air, "
            f"{r['c_mistakes']} mistakes allowed, depth x{r['mult']:g}.")
    if r["c_hints"]:
        text += f" {r['c_hints']} free hint{'s' * (r['c_hints'] > 1)}."
    if not r["c_close"]:
        text += " You won't be told when you are one word away."
    st.markdown(text)
    if "w_myth" not in S:
        S.w_myth = S.get("c_myth", False)
    S.c_myth = st.toggle("🪷 Include Indian mythology puzzles", key="w_myth")
    left = len(fresh())
    st.button("🔗 Start a puzzle", type="primary", width="stretch", disabled=not left, on_click=start, args=(level,))
    if left:
        st.caption(f"{left} puzzles you haven't had yet. No puzzle ever comes back.")
    else:
        st.warning("You have played every puzzle!")
        st.button("Start the puzzles over", on_click=memory.forget, args=([p["id"] for p in eng.puzzles()], True))
    with st.expander("Best puzzles"):
        board = sorted((s for s in eng.load_scores() if s["mode"] == "Connections"), key=lambda s: -s["depth"])[:10]
        if board:
            look.rows((f"{i}. {s['name']}  {s['grid']}  {s['level']}", f"{s['depth']:,} m") for i, s in enumerate(board, 1))
        else:
            st.caption("No puzzles yet. Be the first!")


# ---------------------------------------------------------------- the puzzle screen
@st.fragment(run_every=1.0)
def clock():
    if S.screen != "puzzle" or S.c_end:
        return
    left = S.c_deadline - time.time()
    if left <= 0:
        finish("time")
        st.rerun()
    rules = eng.LEVELS[S.c_level]
    look.clock_face(left, rules["c_seconds"], rules["c_mistakes"] - S.c_slips)


def screen(go_home):
    rules = eng.LEVELS[S.c_level]
    st.html(f"""<div class="top"><span>🔗 Connections</span><span>{rules['icon']} {S.c_level}</span></div>""")
    if S.c_end:
        return result(go_home)
    look.air(rules["c_seconds"], S.c_deadline, time.time())
    clock()
    board()


def solved(order):
    for i in order:
        g = S.c_groups[i]
        st.html(f'<div class="group" style="background:{COLORS[i]}"><b>{escape(g["theme"])}</b><br>{escape(", ".join(g["words"]))}</div>')


@st.fragment
def board():
    if S.c_end:
        st.rerun()  # the whole screen, to stop the clock
    rules = eng.LEVELS[S.c_level]
    solved(S.c_solved)
    # Two names for the same animation: changing the name is what makes the browser play it again.
    flip, shake = ("flip", "flip2")[S.c_deal % 2], ("shake", "shake2")[S.c_slips % 2]
    delays = "".join(f'[class*="st-key-c_grid"] > div:nth-child({n + 1}) button {{ animation-delay: {n * 45}ms; }}' for n in range(16))
    jolt = f'[class*="st-key-c_grid"] {{ animation: {shake} .6s; }}' if S.c_bad else ""
    st.html(f"""<style>[class*="st-key-c_grid"] button[data-testid="stBaseButton-secondary"] {{ animation: {flip} .5s ease-out backwards; }}
    {delays} [class*="st-key-c_grid"] button[data-testid="stBaseButton-primary"] {{ animation-delay: 0s; }} {jolt}</style>""")
    with st.container(key="c_grid"):
        for w in S.c_words:
            st.button(w, key=f"c_{S.c_id}_{w}", on_click=toggle, args=(w,), type="primary" if w in S.c_picked else "secondary")
    if S.c_note:
        st.markdown(f"**{S.c_note}**")
    for i in S.c_hinted:
        if i not in S.c_solved:
            st.markdown(f"💡 One group is: **{S.c_groups[i]['theme']}**")
    with st.container(horizontal=True):
        st.button("Submit group", type="primary", disabled=len(S.c_picked) != 4, on_click=submit)
        st.button("Clear", disabled=not S.c_picked, on_click=clear)
        st.button("Shuffle", on_click=shuffle)
        if rules["c_hints"]:
            left = rules["c_hints"] - len(S.c_hinted)
            st.button(f"Hint ({left})", disabled=not left, on_click=hint)
        st.button("Give up", type="tertiary", on_click=finish, args=("quit",))


def result(go_home):
    metres, slips = depth(), S.c_slips
    marks = "".join(SQUARES[i] for i in S.c_solved) + "⬛" * (len(S.c_groups) - len(S.c_solved))
    if not S.c_saved:
        S.c_saved = True
        if metres:
            eng.save_score({"name": S.c_player, "mode": "Connections", "level": S.c_level, "depth": metres,
                            "date": date.today().isoformat(), "grid": marks, "who": S.who})
    won = S.c_end == "won"
    if won:
        look.burst("💎🐚⭐🫧" if not slips else "🫧🐚")
        look.drop("🤿")
    if metres:
        look.big(metres, f"c{S.c_id}")
    else:
        st.html('<div class="big miss">0 m</div>')
    text = {"won": "Perfect! Not a single mistake." if not slips else f"Solved with {slips} mistake{'s' * (slips > 1)}!",
            "lost": "Out of guesses.", "time": "You ran out of air!", "quit": "You gave this one up."}[S.c_end]
    st.html(f'<div class="center">{text}</div>')
    solved(S.c_solved + [i for i in range(len(S.c_groups)) if i not in S.c_solved])
    st.code(f"Karmarkarillionaire 🔗 Connections ({S.c_level})\n{marks} {metres:,} m", language=None)
    if fresh():
        st.button("Next puzzle", type="primary", width="stretch", on_click=start, args=(S.c_level,))
    st.button("Back to the surface", width="stretch", on_click=go_home)
