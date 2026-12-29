"""Connections: find the hidden groups of four related words. When the air is gone you may go on, without the air bonus."""
import random
import time
from html import escape

import streamlit as st

import engine as eng
import look
import memory

COLORS = ["#ffd166", "#7bdcb5", "#c9a7ff", "#ff9e80"]
S = st.session_state


MYTH = "Indian Mythology"


def chosen():
    """Mythology puzzles only when that topic is picked, and nothing else when it is the only one. The rest mix all topics."""
    return [p for p in eng.puzzles() if (MYTH in S.cats if p.get("myth") else set(S.cats) != {MYTH})]


def fresh():
    """The chosen puzzles that this browser has not had yet."""
    return [p for p in chosen() if p["id"] not in S.seen_puzzles]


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
             c_slips=0, c_hinted=[], c_note="", c_bad=False, c_deal=S.get("c_deal", 0) + 1, c_end="", c_left=0.0,
             c_deadline=time.time() + rules["c_seconds"])


def finish(how):
    """how: won, lost or quit."""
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
    S.c_bad = False
    if guess in S.c_tried:
        S.c_note = "Already tried"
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
        S.c_note = "One away!" if max(match) == 3 and rules["c_close"] else "Not a group"
        if S.c_slips >= rules["c_mistakes"]:
            finish("lost")


# ---------------------------------------------------------------- the button on the home screen
def home(level):
    if fresh() or not S.cats:
        st.button("🔗 Connections", type="primary", width="stretch", disabled=not S.cats, on_click=start, args=(level,))
    else:
        st.button("🔗 All puzzles played. Start over", width="stretch", on_click=memory.forget, args=([p["id"] for p in chosen()], True))


# ---------------------------------------------------------------- the puzzle screen
@st.fragment(run_every=1.0)
def clock():
    if S.screen != "puzzle" or S.c_end:
        return
    rules = eng.LEVELS[S.c_level]
    look.clock_face(S.c_deadline - time.time(), rules["c_seconds"], rules["c_mistakes"] - S.c_slips)


def screen(go_home):
    rules = eng.LEVELS[S.c_level]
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
    sizes = "".join(f'[class*="st-key-c_grid"] > div:nth-child({n + 1}) {{ --len: {max(5, *map(len, w.split()))}; }}' for n, w in enumerate(S.c_words))
    st.html(f"""<style>{sizes} [class*="st-key-c_grid"] button[data-testid="stBaseButton-secondary"] {{ animation: {flip} .5s ease-out backwards; }}
    {delays} [class*="st-key-c_grid"] button[data-testid="stBaseButton-primary"] {{ animation-delay: 0s; }} {jolt}</style>""")
    with st.container(key="c_grid"):
        for w in S.c_words:
            st.button(w, key=f"c_{S.c_id}_{w}", on_click=toggle, args=(w,), type="primary" if w in S.c_picked else "secondary")
    if S.c_note:
        st.markdown(f"**{S.c_note}**")
    for i in S.c_hinted:
        if i not in S.c_solved:
            st.markdown(f"💡 **{S.c_groups[i]['theme']}**")
    with st.container(horizontal=True):
        st.button("Submit", type="primary", disabled=len(S.c_picked) != 4, on_click=submit)
        st.button("Shuffle", on_click=shuffle)
        if rules["c_hints"]:
            left = rules["c_hints"] - len(S.c_hinted)
            st.button(f"💡 {left}", help="Hint", disabled=not left, on_click=hint)
        st.button("Give up", type="tertiary", on_click=finish, args=("quit",))


def result(go_home):
    metres, slips = depth(), S.c_slips
    won = S.c_end == "won"
    if won:
        look.burst("💎🐚⭐🫧" if not slips else "🫧🐚")
        look.drop("🤿")
    if metres:
        look.big(metres, f"c{S.c_id}")
    else:
        st.html('<div class="big miss">0 m</div>')
    st.html(f'<div class="center">{"Perfect!" if won and not slips else ""}</div>')
    solved(S.c_solved + [i for i in range(len(S.c_groups)) if i not in S.c_solved])
    if fresh():
        st.button("Next puzzle", type="primary", width="stretch", on_click=start, args=(S.c_level,))
    st.button("Home", width="stretch", on_click=go_home)
