"""Wordfish: a question of the chosen topics, whose answer is a five-letter word. Typing and colouring happen in the player's browser, so every tap answers at once;
the server only hears how it ended. When the time is up you may go on, without the time bonus."""
import base64
import random
import time
from html import escape

import streamlit as st

import engine as eng
import look

S = st.session_state

CSS = """
:host { display: block; font-family: inherit; color: inherit; }
.fish { --rows: 6; --t: clamp(30px, calc((100svh - 28.5rem) / var(--rows)), 3.9rem); max-width: 34rem; margin: 0 auto; }
.grid { display: grid; gap: 5px; justify-content: center; }
.row { display: grid; grid-template-columns: repeat(5, var(--t)); gap: 5px; }
.row b { display: grid; place-items: center; height: var(--t); font-size: calc(var(--t) * .6); font-weight: 800; text-transform: uppercase;
    border: 2px solid #ffffff44; border-radius: 9px; background: #0a2a4099; color: #f2fbff; box-sizing: border-box; }
.row b.in { border-color: #ffffffaa; }
.hit { background: #4fd18b !important; border-color: #4fd18b !important; color: #06210f !important; }
.near { background: #ffd166 !important; border-color: #ffd166 !important; color: #2b1d00 !important; }
.miss { background: #1a2733 !important; border-color: #1a2733 !important; color: #8fa3b3 !important; }
.row.new b { animation: turn .42s ease-out backwards; animation-delay: calc(var(--i) * 110ms); }
@keyframes turn { from { transform: rotateX(90deg); } }
.row.short { animation: shake .4s; }
@keyframes shake { 25%, 75% { transform: translateX(-8px); } 50% { transform: translateX(8px); } }
.keys { margin-top: 12px; display: grid; gap: 6px; }
.line { display: flex; gap: 5px; justify-content: center; }
.keys button { flex: 1; max-width: 3rem; min-width: 0; height: clamp(2.6rem, 8svh, 3.25rem); padding: 0; margin: 0; border: 0; border-radius: 8px; font: inherit; font-size: 1.25rem; font-weight: 700;
    text-transform: uppercase; color: #f2fbff; background: #37556b; cursor: pointer; touch-action: manipulation;
    user-select: none; -webkit-user-select: none; -webkit-tap-highlight-color: transparent; }
.keys button.wide { flex: 1.6; max-width: 4.75rem; font-size: 1.4rem; }
.keys button:active { transform: scale(.9); filter: brightness(1.4); }
.quit { display: block; margin: 8px auto 0; min-height: 2.5rem; padding: 0 1rem; border: 0; background: none; color: inherit; font: inherit; opacity: .8; cursor: pointer; }
/* a phone on its side: letters left, keys right */
@media (max-height: 500px) and (min-width: 560px) { .fish { --t: clamp(24px, calc((100svh - 9.5rem) / var(--rows) - 5px), 3rem); max-width: none; display: grid; grid-template-columns: auto minmax(0, 1fr); column-gap: 1.2rem; align-items: center; }
    .keys { margin-top: 0; } .quit { grid-column: 2; margin-top: 0; } }
@media (prefers-reduced-motion: reduce) { .row.new b, .row.short { animation: none; } }
"""

JS = """
export default function ({ data, parentElement, setTriggerValue }) {
  let box = parentElement.querySelector(".fish");
  if (!box) {
    box = document.createElement("div");
    box.className = "fish";
    box.addEventListener("touchstart", () => {}, { passive: true });  // lets Safari show a pressed key
    box.innerHTML = '<div class="grid" role="status"></div><div class="keys"></div><button type="button" class="quit">Give up</button>';
    parentElement.appendChild(box);
  }
  const [grid, keys, quit] = box.children, word = atob(data.word);
  let my = window.karmaFish;
  if (!my || my.id !== data.id) my = window.karmaFish = { id: data.id, tried: [], now: "", over: false };

  // Letters in their place first, then the others, each only as often as it is in the word.
  const judge = guess => {
    const left = [...word], out = Array(5).fill("miss");
    [...guess].forEach((c, i) => { if (word[i] === c) { out[i] = "hit"; left[i] = ""; } });
    [...guess].forEach((c, i) => { if (out[i] !== "hit" && left.includes(c)) { out[i] = "near"; left[left.indexOf(c)] = ""; } });
    return out;
  };
  const draw = turned => {
    box.style.setProperty("--rows", data.tries);
    const best = {};
    grid.replaceChildren(...Array.from({ length: data.tries }, (_, r) => {
      const row = document.createElement("div"), done = r < my.tried.length;
      const text = done ? my.tried[r] : r === my.tried.length ? my.now : "", how = done ? judge(text) : [];
      row.className = "row" + (done && turned && r === my.tried.length - 1 ? " new" : "");
      for (let i = 0; i < 5; i++) {
        const b = document.createElement("b");
        b.textContent = text[i] || ""; b.style.setProperty("--i", i);
        b.className = done ? how[i] : text[i] ? "in" : "";
        if (done) {
          b.setAttribute("aria-label", text[i] + { hit: " right", near: " elsewhere", miss: " no" }[how[i]]);
          if (best[text[i]] !== "hit" && !(best[text[i]] === "near" && how[i] === "miss")) best[text[i]] = how[i];
        }
        row.append(b);
      }
      return row;
    }));
    for (const k of keys.querySelectorAll("[data-k]")) if (k.dataset.k.length === 1) k.className = best[k.dataset.k] || "";
  };
  const end = (won, wait) => {
    my.over = true;
    const say = () => window.karmaFish === my && setTriggerValue("end", { id: data.id, won, tries: my.tried.length, at: Date.now() });
    setTimeout(say, wait);
    my.again = setInterval(() => { if (window.karmaFish === my && box.isConnected) say(); else clearInterval(my.again); }, 2000);
  };
  const press = k => {
    if (my.over) return;
    if (k === "Backspace") my.now = my.now.slice(0, -1);
    else if (k === "Enter") {
      if (my.now.length < 5) {
        const row = grid.children[my.tried.length];
        row.classList.remove("short"); void row.offsetWidth; row.classList.add("short");
        return;
      }
      const guess = my.now;
      my.tried.push(guess); my.now = "";
      draw(true);
      if (guess === word) end(true, 1300); else if (my.tried.length >= data.tries) end(false, 1300);
      return;
    } else if (my.now.length < 5) my.now += k;
    draw(false);
  };
  if (!keys.children.length) {
    keys.append(...["qwertyuiop", "asdfghjkl", "+zxcvbnm-"].map(line => {
      const row = document.createElement("div");
      row.className = "line";
      row.append(...[...line].map(c => {
        const b = document.createElement("button"), k = { "+": "Enter", "-": "Backspace" }[c] || c;
        b.type = "button"; b.dataset.k = k; b.textContent = { "+": "⏎", "-": "⌫" }[c] || c;
        if (k !== c) { b.className = "wide"; b.setAttribute("aria-label", k); }
        return b;
      }));
      return row;
    }));
  }
  for (const b of keys.querySelectorAll("[data-k]")) b.onclick = () => { b.blur(); press(b.dataset.k); };
  quit.onclick = () => { if (!my.over) end(false, 0); };
  // A real keyboard works too.
  if (window.karmaTyping) window.removeEventListener("keydown", window.karmaTyping, true);
  window.karmaTyping = e => {
    if (!box.isConnected || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (k === "Enter" || k === "Backspace" || /^[a-z]$/.test(k)) { e.preventDefault(); e.stopPropagation(); press(k); }  // Streamlit has shortcuts on R and C
  };
  window.addEventListener("keydown", window.karmaTyping, true);
  draw(false);
}
"""


def chosen():
    """The words of the chosen topics. Each knows, per topic, its question, how hard it is there (1 to 5) and the full answer."""
    return [w for w in eng.words() if set(w.get("in", ())) & set(S.cats)]


def fresh():
    """The chosen words that this browser has not had yet."""
    return [w for w in chosen() if w["id"] not in S.seen_words]


def start(level):
    left = fresh()
    if not left:
        S.screen = "home"
        return
    rules = eng.LEVELS[level]
    topic = random.choice([c for c in S.cats if any(c in w["in"] for w in left)])
    found = eng.by_level([{"id": w["id"], "level": w["in"][topic][1], "in": w["in"][topic]} for w in left if topic in w["in"]], rules["hard"], key="level")[0]
    word, (question, _, name) = found["id"], found["in"]
    S.seen_words = S.seen_words | {word}
    S.update(w_topic=topic, w_name=name, w_clue=next(q["prompt"] for q in eng.questions() if q["id"] == question))
    S.update(screen="fish", w_word=word, w_level=level, w_id=time.time_ns() // 1000, w_end="", w_used=0, w_left=0.0,
             w_deadline=time.time() + rules["w_seconds"])


def again(level):
    """Next word. A second quick tap must not skip one."""
    if S.w_end:
        start(level)


def depth():
    """Metres for a found word: 600, plus up to 250 for the time left and 150 for few guesses."""
    if S.w_end != "won":
        return 0
    rules = eng.LEVELS[S.w_level]
    return round((600 + 250 * S.w_left / rules["w_seconds"] + 150 * (1 - (S.w_used - 1) / rules["w_tries"])) * rules["mult"])


def ended():
    """The browser says that the word was found, that the guesses are used up, or that the player gave up."""
    sent = S.fish.end or {}
    if S.w_end or sent.get("id") != S.w_id:
        return
    tries = sent.get("tries")
    S.update(w_end="won" if sent.get("won") is True else "lost", w_left=max(0.0, S.w_deadline - time.time()),
             w_used=min(max(tries, 1), eng.LEVELS[S.w_level]["w_tries"]) if isinstance(tries, int) else 1)


@st.fragment(run_every=1.0)
def clock():
    if S.screen == "fish" and S.w_end:
        st.rerun()  # the end came in the same moment as this tick
    if S.screen == "fish":
        look.clock_face(S.w_deadline - time.time(), eng.LEVELS[S.w_level]["w_seconds"], 0, beside=True)


def clue():
    part = "" if len(S.w_name.split()) == 1 else "<small>One word of the answer</small>"
    st.html(f'<div class="clue">{eng.CATEGORIES[S.w_topic]} {escape(S.w_clue)}{part}</div>')


def screen(go_home):
    rules = eng.LEVELS[S.w_level]
    if S.w_end:
        return result(go_home)
    look.air(rules["w_seconds"], S.w_deadline, time.time(), beside=True)
    clock()
    clue()
    board = st.components.v2.component("karmarkarillionaire_wordfish", css=CSS, js=JS)
    board(key="fish", data={"id": S.w_id, "word": base64.b64encode(S.w_word.encode()).decode(), "tries": rules["w_tries"]}, on_end_change=ended)


def result(go_home):
    metres = depth()
    if metres:
        rules, found = eng.LEVELS[S.w_level], []
        if S.w_used <= 3:
            found.append("🧠 Genius")
        elif S.w_used == rules["w_tries"]:
            found.append("😅 Last try")
        if S.w_left > rules["w_seconds"] / 2:
            found.append("⚡ Lightning")
        look.cheer(f"w{S.w_id}", found)
        look.burst("💎🐚⭐🫧" if S.w_used <= 3 else "🫧🐚")
        look.drop("🐡")
        look.big(metres, f"w{S.w_id}")
    else:
        st.html('<div class="big miss">0 m</div>')
    st.html(f'<div class="center found">{S.w_word.upper()}</div>')
    if len(S.w_name.split()) > 1:
        st.html(f'<div class="center"><b>{escape(S.w_name)}</b></div>')
    st.html(f'<div class="asked">{escape(S.w_clue)}</div>')
    if fresh():
        st.button("Next word", type="primary", width="stretch", on_click=again, args=(S.w_level,))
    st.button("Home", width="stretch", on_click=go_home)
