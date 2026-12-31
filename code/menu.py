"""The start screen: difficulty, topics and the three games as big cards, sized to fit a phone without scrolling.
Picking happens in the player's browser at once; only the choice of a game is sent to the server."""
import streamlit as st

CSS = """
:host { display: block; font-family: inherit; color: inherit; }
.menu { container-type: inline-size; --h: clamp(30px, 5.4svh, 3.2rem); }
.levels, .topics, .games { display: grid; gap: 7px; }
.levels { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.topics { grid-template-columns: repeat(2, minmax(0, 1fr)); margin: 11px 0; }
.games { grid-template-columns: repeat(3, minmax(0, 1fr)); }
button { font: inherit; font-weight: 700; color: #f2fbff; background: #0a2a40; border: 2px solid #ffffff33; border-radius: 13px; margin: 0; padding: 0 4px;
    cursor: pointer; touch-action: manipulation; user-select: none; -webkit-user-select: none; -webkit-tap-highlight-color: transparent; }
button:active { transform: scale(.95); }
button:focus-visible { outline: 3px solid #7be7ff; outline-offset: 2px; }
button[aria-pressed=true] { background: #ffd166; border-color: #ffd166; color: #10242e; box-shadow: 0 0 14px 1px #ffd16666; }
.levels button { min-height: calc(var(--h) * 1.75); font-size: 1rem; line-height: 1.05; }
.levels i, .games i { display: block; font-style: normal; font-size: 1.56rem; line-height: 1.15; }
.topics button { height: var(--h); font-size: 1.12rem; white-space: nowrap; overflow: hidden; }
.topics i { font-style: normal; margin-right: 6px; }
.games button { min-height: calc(var(--h) * 2); font-size: min(1.19rem, 4.75cqw); background: #ff7a45; border-color: #ff7a45; color: #10242e; box-shadow: 0 5px 0 #b8481d; }
.games button:active { transform: translateY(4px); box-shadow: 0 1px 0 #b8481d; }
.games button:disabled { opacity: .4; cursor: default; }
.day { display: block; margin: 9px auto 0; min-height: 2.4rem; padding: 0 1.1rem; border: 0; background: none; font-size: 1.06rem; text-decoration: underline; text-underline-offset: 4px; }
@container (min-width: 600px) { .topics { grid-template-columns: repeat(4, minmax(0, 1fr)); } .levels button { font-size: 1.12rem; } .games button { font-size: 1.44rem; } }
@media (max-width: 640px) and (max-height: 600px) { .menu { --h: 28px; } .levels, .topics, .games { gap: 5px; } .topics { margin: 7px 0; } .day { margin-top: 5px; min-height: 2rem; } }
@media (max-height: 500px) and (min-width: 600px) { .topics { grid-template-columns: repeat(6, minmax(0, 1fr)); margin: 7px 0; } .topics button { font-size: .82rem; height: 34px; } .topics i { margin-right: 3px; }
    .levels button { min-height: 44px; } .levels i, .games i { display: inline; font-size: 1.1rem; margin-right: 5px; } .games button { min-height: 46px; font-size: 1.1rem; } .day { margin-top: 4px; } }
"""

JS = """
export default function ({ data, parentElement, setTriggerValue }) {
  let box = parentElement.querySelector(".menu");
  if (!box) {
    box = document.createElement("div");
    box.className = "menu";
    box.addEventListener("touchstart", () => {}, { passive: true });  // lets Safari show a pressed button
    box.innerHTML = '<div class="levels" role="group" aria-label="Difficulty"></div><div class="topics" role="group" aria-label="Topics"></div>'
      + '<div class="games"></div><button type="button" class="day">Today\\'s dive</button>';
    parentElement.appendChild(box);
  }
  const [levels, topics, games, day] = box.children;
  // Kept outside the page parts, so that a redraw cannot lose what is picked.
  let my = window.karmaMenu;
  if (!my || my.id !== data.id) my = window.karmaMenu = { id: data.id, level: data.level, cats: new Set(data.cats) };
  let waiting = false;
  const card = (icon, text, run) => {
    const b = document.createElement("button"), i = document.createElement("i");
    i.textContent = icon; b.type = "button"; b.append(i, text); b.onclick = run;
    return b;
  };
  const go = game => {
    if (waiting) return;
    waiting = true;
    // A tap can get lost while the page is being redrawn: send it again until the game opens.
    let left = 4;
    const send = () => {
      if (!box.isConnected || window.karmaMenu !== my) return;
      if (!left--) { waiting = false; return; }
      setTriggerValue("go", { game, level: my.level, cats: [...my.cats], at: Date.now() });
      setTimeout(send, 2000);
    };
    send();
  };
  const refresh = () => {
    data.levels.forEach(([, name], n) => levels.children[n].setAttribute("aria-pressed", name === my.level));
    data.topics.forEach(([, , name], n) => topics.children[n].setAttribute("aria-pressed", my.cats.has(name)));
    const left = data.topics.reduce((n, t) => n + (my.cats.has(t[2]) ? t[3] : 0), 0);
    for (const g of games.children) g.disabled = !my.cats.size;
    games.children[0].firstChild.textContent = my.cats.size && left < data.rounds ? "🔄" : "🤿";  // used up: starts over
  };
  levels.replaceChildren(...data.levels.map(([icon, name]) => card(icon, name, () => { my.level = name; refresh(); })));
  topics.replaceChildren(...data.topics.map(([icon, text, name]) => {
    const b = card(icon, text, () => { my.cats.has(name) ? my.cats.delete(name) : my.cats.add(name); refresh(); });
    b.setAttribute("aria-label", name);
    return b;
  }));
  games.replaceChildren(card("🤿", "Trivia", () => go("trivia")), card("🔗", "Connections", () => go("connections")), card("🐡", "Wordfish", () => go("wordfish")));
  day.hidden = !data.daily; day.style.display = data.daily ? "" : "none"; day.onclick = () => go("daily");
  refresh();
}
"""


def show(on_go, **data):
    menu = st.components.v2.component("karmarkarillionaire_menu", css=CSS, js=JS)
    menu(key="menu", data=data, on_go_change=on_go)
