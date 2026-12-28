"""Connections: find three hidden groups of four in a 4x3 grid of words."""
import json
import random
from functools import lru_cache
from html import escape

import streamlit as st

from engine import DATA

MISTAKES = 4
COLORS = ["#ffd166", "#7bdcb5", "#c9a7ff"]


@lru_cache(maxsize=1)
def puzzles():
    return json.loads((DATA / "connections.json").read_text(encoding="utf-8"))


def new_puzzle():
    S = st.session_state
    queue = S.get("c_queue") or random.sample(range(len(puzzles())), len(puzzles()))
    groups = puzzles()[queue.pop()]
    words = [w for g in groups for w in g["words"]]
    random.shuffle(words)
    S.update(c_queue=queue, c_groups=groups, c_words=words, c_picked=[], c_solved=[], c_left=MISTAKES,
             c_tried=[], c_note="")


def toggle(word):
    S = st.session_state
    if word in S.c_picked:
        S.c_picked.remove(word)
    elif len(S.c_picked) < 4:
        S.c_picked.append(word)
    S.c_note = ""


def clear():
    st.session_state.c_picked = []


def shuffle():
    random.shuffle(st.session_state.c_words)


def submit():
    S = st.session_state
    guess = set(S.c_picked)
    if len(guess) != 4:
        return
    if guess in S.c_tried:
        S.c_note = "You already tried that group."
        return
    S.c_tried.append(guess)
    match = [len(guess & set(g["words"])) for g in S.c_groups]
    if max(match) == 4:
        S.c_solved.append(match.index(4))
        S.c_words = [w for w in S.c_words if w not in guess]
        S.c_picked, S.c_note = [], ""
    else:
        S.c_left -= 1
        S.c_note = "So close: one word away!" if max(match) == 3 else "Not a group. Try again."


@st.fragment
def render():
    S = st.session_state
    if "c_groups" not in S:
        new_puzzle()
    won, lost = len(S.c_solved) == 3, S.c_left <= 0
    over = won or lost

    st.html("""<style>
    .st-key-c_grid { display: grid !important; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .5rem; }
    .st-key-c_grid > div, .st-key-c_grid .stButton, .st-key-c_grid button { width: 100% !important; }
    .st-key-c_grid button { min-height: 4.6rem; padding: .25rem; }
    .st-key-c_grid button p { font-weight: 700; font-size: clamp(.68rem, 2.7vw, 1.05rem); }
    .group { color: #10242e; border-radius: .8rem; padding: .7rem; text-align: center; margin-bottom: .4rem; }
    </style>""")
    st.markdown("**Find three hidden groups of four related words.** Watch out for words that seem to fit twice.")

    shown = S.c_solved + ([i for i in range(3) if i not in S.c_solved] if over else [])
    for i in shown:
        g = S.c_groups[i]
        st.html(f'<div class="group" style="background:{COLORS[i]}"><b>{escape(g["theme"])}</b><br>'
                f'{escape(", ".join(g["words"]))}</div>')

    if over:
        slips = MISTAKES - S.c_left
        if won:
            st.success("Perfect! Not a single mistake." if not slips else f"Solved with {slips} mistake{'s' * (slips > 1)}!")
        else:
            st.error("Out of guesses. The groups are shown above.")
        st.button("New puzzle", type="primary", width="stretch", on_click=new_puzzle, key="c_new")
        return

    with st.container(key="c_grid"):
        for w in S.c_words:
            st.button(w, key=f"c_{w}", on_click=toggle, args=(w,), type="primary" if w in S.c_picked else "secondary")
    st.markdown(f"Guesses left: {'❤️' * S.c_left}" + (f" &nbsp; **{S.c_note}**" if S.c_note else ""))
    with st.container(horizontal=True):
        st.button("Submit group", type="primary", disabled=len(S.c_picked) != 4, on_click=submit)
        st.button("Clear", disabled=not S.c_picked, on_click=clear)
        st.button("Shuffle", on_click=shuffle)
        st.button("New puzzle", type="tertiary", on_click=new_puzzle, key="c_skip")
