"""The Connections cards. They live in the player's browser, so picking and unpicking a card needs no trip to the server.
Only Submit, a hint and giving up are sent there. The groups never reach the browser before they are solved.
Holding a card for five seconds turns it over: its three-word hint shows for five seconds, then it turns back."""
import streamlit as st

CSS = """
:host, .board { display: block; font-family: inherit; color: inherit; }
.grid { --n: 4; --gap: 8px; --cell: calc((100cqw - (var(--n) - 1) * var(--gap)) / var(--n) - 14px);
    display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: var(--gap); perspective: 900px; }
.board { container-type: inline-size; }
button { font: inherit; font-weight: 700; color: #f2fbff; background: #0a2a40; border: 1px solid #ffffff33; border-radius: 14px; margin: 0;
    cursor: pointer; touch-action: manipulation; user-select: none; -webkit-user-select: none; -webkit-tap-highlight-color: transparent; }
button:active { transform: scale(.94); }
button:focus-visible { outline: 3px solid #7be7ff; outline-offset: 2px; }
.card { min-height: 80px; padding: 3px; line-height: 1.12; font-size: min(24px, calc(var(--cell) / (var(--len) * .62))); }
.card.on { background: #ff7a45; border-color: #ffd166; color: #10242e; box-shadow: 0 0 16px 2px #ffd16677; transform: translateY(-3px); }
.card.on:active { transform: scale(.94); }
.card { position: relative; overflow: hidden; -webkit-touch-callout: none; }
.card.holding::after { content: ""; position: absolute; inset: auto 0 0; height: 7px; background: #ffd166; transform-origin: left; animation: fill 4.75s linear .25s backwards; }
@keyframes fill { from { transform: scaleX(0); } }
.card.turn { animation: turn .3s ease-out; }
@keyframes turn { from { transform: rotateY(90deg); } }
.card.peek { background: #ffd166; border-color: #fff; color: #10242e; font-size: min(18px, calc(var(--cell) / (var(--len) * .62))); }
.card.peek.on { border-color: #ff7a45; box-shadow: 0 0 0 3px #ff7a45; }
.card.deal { animation: flip .3s ease-out var(--wait, 0ms) backwards; }
@keyframes flip { from { transform: rotateY(95deg) scale(.7); opacity: 0; } }
.grid.shake { animation: shake .55s; }
@keyframes shake { 15%, 55% { transform: translateX(-11px) rotate(-1deg); } 35%, 75% { transform: translateX(11px) rotate(1deg); } }
.note { min-height: 1.5em; margin: 6px 0; text-align: center; font-weight: 700; }
.bar { display: flex; gap: 8px; }
.bar button { min-height: 46px; padding: 0 14px; font-size: 17px; }
.bar .go { flex: 1; background: #ff7a45; border-color: #ff7a45; color: #10242e; }
.bar button:disabled { opacity: .4; cursor: default; }
.bar .quit { background: none; border-color: transparent; }
@container (max-width: 560px) { .grid { --n: 2; --gap: 6px; } .card { min-height: 50px; } }
@media (prefers-reduced-motion: reduce) { .card.deal, .card.turn, .grid.shake { animation: none; } }
"""

JS = """
export default function ({ data, parentElement, setTriggerValue }) {
  let box = parentElement.querySelector(".board");
  if (!box) {
    box = document.createElement("div");
    box.className = "board";
    box.addEventListener("touchstart", () => {}, { passive: true });  // lets Safari show a pressed button
    box.innerHTML = '<div class="grid"></div><div class="note" role="status"></div><div class="bar"></div>';
    parentElement.appendChild(box);
    // A long press must not open the phone's own menu, nor scroll the page away under the finger.
    box.firstChild.addEventListener("contextmenu", e => e.preventDefault());
    box.firstChild.addEventListener("touchmove", e => { if (window.karmaCards?.since && Date.now() - window.karmaCards.since > 250 && e.cancelable) e.preventDefault(); }, { passive: false });
  }
  const [grid, note, bar] = box.children;
  // Kept outside the page parts, so that nothing Streamlit redraws can lose what is picked.
  let my = window.karmaCards;
  const fresh = !my || my.id !== data.id;
  if (fresh && my) { clearTimeout(my.timer); clearTimeout(my.back); }
  if (fresh) my = window.karmaCards = { id: data.id, order: [...data.words], picked: new Set(), turn: data.turn, waiting: 0 };
  const answered = my.turn !== data.turn;
  my.turn = data.turn;
  if (fresh || answered) { my.waiting = 0; my.quiet = false; }
  my.order = my.order.filter(w => data.words.includes(w));
  my.picked = new Set([...my.picked].filter(w => data.words.includes(w)));

  const send = act => {
    if (my.waiting) return;
    const ticket = my.waiting = Date.now();
    refresh();
    setTriggerValue("act", { ...act, id: data.id });
    setTimeout(() => { if (my.waiting === ticket) { my.waiting = 0; refresh(); } }, 6000);  // no answer: allow another try
  };
  const button = (text, cls, run) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = text; b.className = cls; b.onclick = run;
    return b;
  };
  const refresh = () => {
    for (const b of grid.children) {
      const on = my.picked.has(b.dataset.w);
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on);
    }
    bar.querySelector(".go").disabled = my.picked.size !== 4 || !!my.waiting;
    note.textContent = (!my.quiet && data.note) || "Hold a card 5 seconds for a hint";
  };
  const tap = w => {
    if (my.waiting) return;
    if (my.picked.has(w)) my.picked.delete(w); else if (my.picked.size < 4) my.picked.add(w);
    my.quiet = true;
    refresh();
  };
  const HOLD = 5000, SHOW = 5000;
  const face = (b, text) => {
    b.textContent = text;
    b.style.setProperty("--len", Math.max(5, ...text.split(" ").map(x => x.length)));
  };
  const turn = (b, hint) => {
    face(b, hint || b.dataset.w);
    b.classList.toggle("peek", !!hint);
    b.classList.remove("turn", "deal"); void b.offsetWidth; b.classList.add("turn");
  };
  const unpeek = () => {
    clearTimeout(my.back);
    if (my.open) turn(my.open);
    my.open = null;
  };
  const press = b => {
    release(b);
    b.swallow = false;
    if (b === my.open || !data.peeks[b.dataset.w]) return;
    my.since = Date.now();
    b.classList.add("holding");
    my.timer = setTimeout(() => {
      b.classList.remove("holding");
      unpeek();
      my.open = b;
      turn(b, data.peeks[b.dataset.w]);
      my.back = setTimeout(unpeek, SHOW);
    }, HOLD);
  };
  // Letting go after a long press is not a tap, so it must not pick the card.
  const release = b => {
    clearTimeout(my.timer);
    b.classList.remove("holding");
    if (my.since && Date.now() - my.since > 600) { b.swallow = true; setTimeout(() => { b.swallow = false; }, 120); }
    my.since = 0;
  };
  const holdable = b => {
    b.onpointerdown = e => { if (e.isPrimary && !e.button) press(b); };
    b.onpointerup = b.onpointerleave = b.onpointercancel = b.onblur = () => release(b);
    b.onkeydown = e => {
      if (e.key !== " " && e.key !== "Enter") return;
      if (e.repeat) e.preventDefault(); else press(b);
    };
    b.onkeyup = () => release(b);
  };
  const deal = flip => { clearTimeout(my.timer); clearTimeout(my.back); my.open = null; my.since = 0; grid.replaceChildren(...my.order.map((w, i) => {
    const b = button(w, flip ? "card deal" : "card", () => { if (!b.swallow) tap(w); });
    b.dataset.w = w;
    face(b, w);
    holdable(b);
    if (flip) b.style.setProperty("--wait", i * 20 + "ms");
    b.onanimationend = () => b.classList.remove("deal", "turn");
    return b;
  })); };
  const shuffle = () => {
    for (let i = my.order.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [my.order[i], my.order[j]] = [my.order[j], my.order[i]];
    }
    deal(true); refresh();
  };
  const parts = [button("Submit", "go", () => my.picked.size === 4 && send({ do: "guess", words: [...my.picked] })), button("Shuffle", "", shuffle)];
  if (data.hints !== null) {
    const h = button("💡 " + data.hints, "", () => send({ do: "hint" }));
    h.disabled = !data.hints; h.setAttribute("aria-label", "Hint, " + data.hints + " left");
    parts.push(h);
  }
  parts.push(button("Give up", "quit", () => send({ do: "quit" })));
  bar.replaceChildren(...parts);
  if (fresh || grid.children.length !== my.order.length) deal(fresh);
  if (answered && data.bad) {
    grid.classList.remove("shake"); void grid.offsetWidth; grid.classList.add("shake");
  }
  refresh();
}
"""


def show(on_act, **data):
    """Draws the cards. on_act is called when the player sends something."""
    cards = st.components.v2.component("karmarkarillionaire_cards", css=CSS, js=JS)
    return cards(key="cards", data=data, on_act_change=on_act).act
