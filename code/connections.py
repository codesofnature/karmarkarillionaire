"""Connections: find the hidden groups of four related words. When the air is gone you may go on, without the air bonus."""
import random
import time
from html import escape

import streamlit as st

import cards
import engine as eng
import look

COLORS = ["#ffd166", "#7bdcb5", "#c9a7ff", "#ff9e80"]
S = st.session_state


def chosen():
    """The puzzles of the chosen topics."""
    return [p for p in eng.puzzles() if set(p["cats"]) & set(S.cats)]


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
    S.update(screen="puzzle", c_id=p["id"], c_level=level, c_groups=groups, c_words=words, c_solved=[], c_tried=[],
             c_slips=0, c_hinted=[], c_note="", c_bad=False, c_turn=0, c_end="", c_left=0.0,
             c_deadline=time.time() + rules["c_seconds"])


def again(level):
    """Next puzzle. A second quick tap must not skip one."""
    if S.c_end:
        start(level)


def finish(how):
    """how: won, lost or quit."""
    S.update(c_end=how, c_left=max(0.0, S.c_deadline - time.time()))


def depth():
    """Metres: up to 600 for the groups and, once all are found, 250 for the air left and 150 for few mistakes."""
    rules = eng.LEVELS[S.c_level]
    m = 600 * len(S.c_solved) / len(S.c_groups)
    if S.c_end == "won":
        m += 250 * S.c_left / rules["c_seconds"] + 150 * (1 - S.c_slips / rules["c_mistakes"])
    return round(m * rules["mult"])


def hint():
    left = [i for i in range(len(S.c_groups)) if i not in S.c_solved + S.c_hinted]
    if left and len(S.c_hinted) < eng.LEVELS[S.c_level]["c_hints"]:
        S.c_hinted.append(random.choice(left))


def act():
    """The browser sent something: four cards, a wish for a hint, or giving up."""
    sent = S.cards.act or {}
    if S.c_end or sent.get("id") != S.c_id or sent.get("turn") != S.c_turn:  # the same tap can come twice
        return
    S.update(c_turn=S.c_turn + 1, c_note="", c_bad=False)
    if sent.get("do") == "guess":
        submit(set(sent.get("words", [])))
    elif sent.get("do") == "hint":
        hint()
    elif sent.get("do") == "quit":
        finish("quit")


def submit(guess):
    if len(guess) != 4 or not guess <= set(S.c_words):
        return
    if guess in S.c_tried:
        S.c_note = "Already tried"
        return
    S.c_tried.append(guess)
    match = [len(guess & set(g["words"])) for g in S.c_groups]
    rules = eng.LEVELS[S.c_level]
    if max(match) == 4:
        S.c_solved.append(match.index(4))
        S.c_words = [w for w in S.c_words if w not in guess]
        if len(S.c_solved) == len(S.c_groups):
            finish("won")
    else:
        S.c_slips += 1
        S.c_bad = True
        S.c_note = "One away!" if max(match) == 3 and rules["c_close"] else "Not a group"
        if S.c_slips >= rules["c_mistakes"]:
            finish("lost")


# ---------------------------------------------------------------- the puzzle screen
@st.fragment(run_every=1.0)
def clock():
    if S.screen != "puzzle":
        return
    if S.c_end:
        st.rerun()  # the end came in the same moment as this tick: then only this part runs, and must show the answers
    rules = eng.LEVELS[S.c_level]
    look.clock_face(S.c_deadline - time.time(), rules["c_seconds"], rules["c_mistakes"] - S.c_slips, beside=True)


def screen(go_home):
    rules = eng.LEVELS[S.c_level]
    if S.c_end:
        return result(go_home)
    look.air(rules["c_seconds"], S.c_deadline, time.time(), beside=True)
    clock()
    board()


def solved(order, big=False):
    """The groups with their themes. big: the answers at the end, in large letters."""
    out = []
    for i in order:
        g = S.c_groups[i]
        words = ", ".join(f"<span>{escape(w)}</span>" for w in g["words"])
        out.append(f'<div class="group{" answer" if big else ""}" style="background:{COLORS[i]}"><b>{escape(g["theme"])}</b><br>{words}</div>')
    if big:
        st.html(f'<div class="answers">{"".join(out)}</div>')
    else:
        for one in out:
            st.html(one)


@st.fragment
def board():
    if S.c_end:
        st.rerun()  # the whole screen, to stop the clock
    rules = eng.LEVELS[S.c_level]
    with st.container():  # always there, so that the cards keep their place when a group is solved
        if S.c_solved:
            look.cheer(f"{S.c_id}{len(S.c_solved)}")
        solved(S.c_solved)
    for i in S.c_hinted:
        if i not in S.c_solved:
            st.markdown(f"💡 **{S.c_groups[i]['theme']}**")
    hints = max(0, rules["c_hints"] - len(S.c_hinted)) if rules["c_hints"] else None
    peeks = {w: h for g in S.c_groups for w, h in zip(g["words"], g.get("hints", ())) if w in S.c_words}
    cards.show(act, id=S.c_id, words=S.c_words, peeks=peeks, turn=S.c_turn, note=S.c_note, bad=S.c_bad, hints=hints)


def result(go_home):
    metres, slips = depth(), S.c_slips
    won = S.c_end == "won"
    if won:
        found = [] if slips else ["🧠 No mistakes"]
        if S.c_left > eng.LEVELS[S.c_level]["c_seconds"] / 2:
            found.append("⚡ Lightning")
        look.cheer(f"{S.c_id}won", found)
        look.burst("💎🐚⭐🫧" if not slips else "🫧🐚")
        look.drop("🤿")
    if metres:
        look.big(metres, f"c{S.c_id}")
    else:
        st.html('<div class="big miss">0 m</div>')
    st.html(f'<div class="center">{"Perfect!" if won and not slips else ""}</div>')
    solved(S.c_solved + [i for i in range(len(S.c_groups)) if i not in S.c_solved], big=True)
    if fresh():
        st.button("Next puzzle", type="primary", width="stretch", on_click=again, args=(S.c_level,))
    st.button("Home", width="stretch", on_click=go_home)
