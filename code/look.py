"""How the game looks: the living ocean behind every screen, and the small animations."""
import math
import random
from html import escape
from urllib.parse import quote

import streamlit as st

# Streamlit drops a whole <style> that has a "<" followed by a letter in it, so that one is written as \\3c here.
ANGLER = quote("""<svg xmlns="http://www.w3.org/2000/svg" width="150" height="100" viewBox="0 0 150 100">
<path d="M52 34 Q38 2 16 22" fill="none" stroke="#6d7f93" stroke-width="3"/>
<path d="M22 60 Q46 22 92 34 L128 18 L121 54 L131 88 L94 77 Q50 98 24 78 L52 70Z" fill="#3d556e"/>
<path d="M24 61 L52 70 L25 77" fill="#0a1420"/><path d="M29 62l3 7 4-5 3 7 4-5M30 76l4-6 4 4 4-5" fill="none" stroke="#fff" stroke-width="2"/>
<circle cx="60" cy="49" r="6" fill="#ffe082"/><circle cx="58" cy="49" r="2.6" fill="#000"/></svg>""")
STYLE = """<style>
@property --f { syntax: '\\3c number>'; inherits: true; initial-value: 0; }
.stApp { isolation: isolate; transition: --f 2.2s cubic-bezier(.3, 0, .2, 1);
    background: linear-gradient(hsl(calc(195 + 45 * var(--f)) calc(78% - 18% * var(--f)) calc(32% - 24% * var(--f))),
                                hsl(calc(222 + 28 * var(--f)) 65% calc(13% - 10% * var(--f)))); }
[data-testid="stHeader"], [data-testid="InputInstructions"] { display: none; }
.stApp { --pt: 2rem; --pl: 1rem; }
.block-container { position: relative; max-width: 45rem; padding: var(--pt) var(--pl) 3rem; }
.stElementContainer:has(> * .sea), .stElementContainer:has(> * .gauge) { position: absolute; }  /* scenery takes no room */

/* ---- one scale for every screen: all sizes are in rem, so this makes the whole game grow together.
   Phones and small laptop windows keep 16px; it grows only where there is height for it too. */
html { font-size: 16px !important; }
@media (min-width: 900px) and (min-height: 740px) { html { font-size: 18px !important; } }
@media (min-width: 1100px) and (min-height: 850px) { html { font-size: 20px !important; } }
@media (min-width: 1500px) and (min-height: 920px) { html { font-size: 23px !important; } }
@media (min-width: 2200px) and (min-height: 1200px) { html { font-size: 29px !important; } }
/* big touch screens, such as in a car or a tablet on its side: read and tapped from further away */
@media (pointer: coarse) and (min-width: 1000px) and (min-height: 640px) and (max-height: 849px) { html { font-size: 19px !important; } }

/* ---- Home, at the top left of every page; what stands beside it makes room */
.stApp { --nav: 7.2rem; }
.st-key-nav_home { position: absolute !important; top: var(--pt); left: var(--pl); width: auto !important; z-index: 5; }
.stApp .st-key-nav_home button { min-height: 2.75rem; min-width: 2.75rem; padding: 0 .8rem; background: #0a2a40; border: 1px solid #ffffff33; }
.top, .beside { margin-left: var(--nav); }
.top { min-height: 2.75rem; align-items: center; }

[data-testid="stMain"] { overflow-x: hidden; }  /* flying shells must not widen the page */

/* ---- the ocean: --f is how deep we are, from 0 to 1 */
.sea { position: fixed; inset: 0; z-index: -1; overflow: hidden; pointer-events: none; }
.sea > * { position: absolute; }
.ray { top: -20vh; width: 16vw; height: 105vh; transform-origin: top; opacity: calc(.5 - 1.3 * var(--f));
    background: linear-gradient(#d8f6ff55, #d8f6ff00 85%); clip-path: polygon(38% 0, 62% 0, 100% 100%, 0 100%);
    animation: ray 9s ease-in-out infinite alternate; }
@keyframes ray { from { transform: rotate(-9deg) scaleX(.8); } to { transform: rotate(10deg) scaleX(1.3); } }
.bub { bottom: -6vh; border-radius: 50%; border: 1px solid #ffffff66; background: radial-gradient(circle at 32% 30%, #ffffffaa, #ffffff14 45%);
    animation: rise linear infinite; }
@keyframes rise { 25% { margin-left: 16px; } 50% { margin-left: -10px; } 75% { margin-left: 14px; }
    to { transform: translateY(-115vh) scale(1.5); } }
.swim { left: 0; animation: swim linear infinite; }
.swim.back { animation-direction: reverse; }
.swim > * { display: block; animation: bob 3.2s ease-in-out infinite alternate; }
.swim:not(.back) > * > span { display: inline-block; transform: scaleX(-1); }
@keyframes swim { from { transform: translateX(-20vw); } to { transform: translateX(115vw); } }
@keyframes bob { from { transform: translateY(-14px) rotate(-4deg); } to { transform: translateY(14px) rotate(4deg); } }
.sun { opacity: calc(.85 - 3 * var(--f)); }
.dusk { opacity: min(calc(5 * var(--f) - .35), calc(3.4 - 4.6 * var(--f))); }
.night { opacity: calc(4 * var(--f) - 1.9); }
.jelly { animation: jelly 7s ease-in-out infinite alternate; filter: drop-shadow(0 0 14px #c9a7ff); }
@keyframes jelly { 0% { transform: translateY(0) scale(1, .92); } 50% { transform: translate(18px, -9vh) scale(.9, 1.1); }
    100% { transform: translate(-12px, -17vh) scale(1, .95); } }
.snow { inset: -100vh 0 0; opacity: calc(1.4 * var(--f) - .15); animation: snow 38s linear infinite;
    background-image: radial-gradient(#ffffffaa 1px, transparent 1.6px), radial-gradient(#bfe9ff77 1px, transparent 2px);
    background-size: 130px 100px, 210px 200px; background-position: 0 0, 60px 40px; }
@keyframes snow { to { transform: translateY(100vh); } }
.glow { width: 7px; height: 7px; border-radius: 50%; background: #7dffe0; box-shadow: 0 0 14px 5px #35ffd088;
    animation: glow 4s ease-in-out infinite; }
@keyframes glow { 0%, 100% { transform: scale(.3); } 50% { transform: scale(1.1) translate(20px, -26px); } }
.angler { position: relative; width: 150px; height: 100px; background: url("data:image/svg+xml,ANGLER"); }
.lure { position: absolute; left: 7px; top: 18px; width: 14px; height: 14px; border-radius: 50%; background: #fff59d; animation: lure 1.9s ease-in-out infinite alternate; filter: drop-shadow(0 0 9px #fff59d); }
@keyframes lure { from { opacity: .45; } }

/* ---- texts and small parts */
.title { font-size: clamp(1.7rem, 8.5vw, 4rem); font-weight: 800; line-height: 1.1; text-align: center; color: #ffd166; }
.title span { display: inline-block; animation: wave 3.4s ease-in-out infinite; animation-delay: calc(var(--i) * 90ms); }
@keyframes wave { 0%, 40%, 100% { transform: none; } 20% { transform: translateY(-.13em) rotate(-2deg); } }
.top { display: flex; justify-content: space-between; gap: 1rem; font-weight: 600; }
.prompt { font-size: clamp(1.5rem, 5vw, 2.2rem); font-weight: 700; line-height: 1.2; margin: 1.2rem 0 .4rem; text-wrap: balance;
    animation: surface .7s cubic-bezier(.2, 1.3, .4, 1) backwards; }
@keyframes surface { from { transform: translateY(46px) scale(.94); opacity: 0; } }
.hint { color: #b9dcea; }
.hint summary { display: inline-block; list-style: none; cursor: pointer; padding: .2rem .6rem .2rem 0; font-size: 1.3rem; }
.hint summary::-webkit-details-marker { display: none; }
.asked { font-weight: 700; margin-top: .6rem; }
.bar { height: 12px; border-radius: 6px; background: #ffffff22; overflow: hidden; }
.bar i { display: block; height: 100%; background: #ffd166; transform-origin: left; animation: air linear forwards; }
@keyframes air { from { transform: scaleX(1); } 75% { background: #ffd166; } to { transform: scaleX(0); background: #ff5d5d; } }
.clock { font-size: 1.1rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.clock.low { color: #ff9d9d; }
.danger { position: fixed; inset: 0; pointer-events: none; box-shadow: inset 0 0 110px 25px #ff3b3b; animation: danger 1s ease-in-out infinite; }
@keyframes danger { 0%, 100% { opacity: .12; } 50% { opacity: .6; } }
.drop { position: relative; height: 5.5rem; text-align: center; font-size: 3rem; }
.drop > b { display: inline-block; animation: dive 1s cubic-bezier(.3, 0, .3, 1) backwards; }
@keyframes dive { from { transform: translateY(-38vh) rotate(-150deg); opacity: 0; } 70% { transform: translateY(16px) rotate(12deg); } }
.drop i { position: absolute; left: 50%; top: 50%; width: 80px; height: 80px; margin: -40px; border: 3px solid #7be7ff; border-radius: 50%;
    opacity: 0; animation: sonar 2.4s ease-out .8s 3; }
.drop i + i { animation-delay: 1.4s; }
@keyframes sonar { from { transform: scale(.3); opacity: .9; } to { transform: scale(5); opacity: 0; } }
.burst { position: relative; height: 0; text-align: center; font-size: 1.7rem; z-index: 2; }
.burst span { position: absolute; left: 50%; top: 20px; opacity: 0; animation: burst 1.9s cubic-bezier(.1, .7, .4, 1) .7s; }
@keyframes burst { from { transform: none; opacity: 1; } 70% { opacity: 1; } to { transform: translate(var(--x), var(--y)) rotate(var(--r)); opacity: 0; } }
.cheer { position: fixed; inset: 0; z-index: 99; pointer-events: none; overflow: hidden; text-align: center; }
.cheer > b { position: absolute; inset: 9% 0 auto; font-size: clamp(2.6rem, 13vw, 5.5rem); line-height: 1.1; color: #fff; text-shadow: 0 0 22px #ffb703, 0 4px 0 #b8481d;
    opacity: 0; animation: cheer 2s ease-out; }
@keyframes cheer { 0% { transform: scale(.2) rotate(-14deg); opacity: 0; } 16% { transform: scale(1.18) rotate(4deg); opacity: 1; } 28%, 72% { transform: none; opacity: 1; }
    to { transform: translateY(-50px); opacity: 0; } }
.cheer div { position: absolute; inset: calc(9% + clamp(3.2rem, 15vw, 6.5rem)) 0 auto; display: flex; gap: .5rem; justify-content: center; flex-wrap: wrap; }
.cheer div span { background: #ffd166; color: #10242e; font-size: 1.15rem; font-weight: 800; padding: .35rem .9rem; border-radius: 2rem; box-shadow: 0 0 18px #ffd16699;
    opacity: 0; animation: badge 2.5s ease-out .3s; }
.cheer div span + span { animation-delay: .55s; }
@keyframes badge { 0% { transform: scale(0) rotate(-20deg); opacity: 0; } 14% { transform: scale(1.2); opacity: 1; } 24%, 82% { transform: none; opacity: 1; } to { transform: scale(.7); opacity: 0; } }
.cheer p { position: absolute; inset: auto 0 0; margin: 0; display: flex; justify-content: space-evenly; font-size: 2.6rem; }
.cheer p span { transform: translateY(130%); animation: fan .3s ease-out calc(var(--i) * 70ms) 6 alternate; }
@keyframes fan { to { transform: translateY(-25%) rotate(8deg); } }
.big { font-size: clamp(3rem, 14vw, 5rem); font-weight: 800; line-height: 1; text-align: center; color: #ffd166;
    font-variant-numeric: tabular-nums; animation: surface .6s ease-out; }
.miss { color: #ff9d9d; animation: shake .6s; }
@keyframes shake { 15%, 55% { transform: translateX(-11px) rotate(-1deg); } 35%, 75% { transform: translateX(11px) rotate(1deg); } }
@keyframes shake2 { 15%, 55% { transform: translateX(-11px) rotate(-1deg); } 35%, 75% { transform: translateX(11px) rotate(1deg); } }
.wrong { background: #ff5d5d33; border-left: 4px solid #ff7b7b; border-radius: .5rem; padding: .6rem .9rem; }
.center { text-align: center; font-size: 1.2rem; }
.clue { text-align: center; font-size: 1.25rem; font-weight: 700; line-height: 1.25; }
.clue small { display: block; font-size: .95rem; font-weight: 400; opacity: .85; }
.found { font-size: 2.4rem; font-weight: 800; letter-spacing: .18em; }
.row { display: flex; justify-content: space-between; gap: 1rem; padding: .3rem 0; border-bottom: 1px solid #ffffff1f;
    animation: surface .5s ease-out backwards; animation-delay: calc(var(--i) * 70ms); }
.row b { font-variant-numeric: tabular-nums; white-space: nowrap; }
.gauge { position: fixed; left: max(24px, calc(50vw - 22.5rem - 110px)); top: 14vh; height: 72vh; width: 6px; border-radius: 3px;
    background: linear-gradient(#ffd166, #7be7ff) no-repeat 0 0 / 100% calc(var(--f) * 100%) #ffffff22; }
.gauge span { position: absolute; left: -17px; font-size: 2rem; top: calc(var(--f) * 100% - 20px); }
.gauge span b { display: block; animation: bob 2s ease-in-out infinite alternate; }
.gauge em { position: absolute; left: 20px; font-style: normal; font-size: .85rem; color: #b9dcea; white-space: nowrap; }
@media (max-width: 1099px) { .gauge { display: none; } }

/* ---- Connections */
.group { position: relative; color: #10242e; border-radius: .8rem; padding: .7rem; text-align: center; margin-bottom: .4rem;
    animation: pop .7s cubic-bezier(.2, 1.6, .4, 1); }
.group.answer { font-size: clamp(1.45rem, 6vw, 1.9rem); font-weight: 600; line-height: 1.25; padding: .9rem .8rem; margin-bottom: .6rem; overflow-wrap: anywhere; }
.answers { display: grid; gap: .8rem; } .answers .group { margin: 0; align-content: center; }
@media (min-width: 1000px), (min-width: 640px) and (max-height: 500px) {
    .answers { grid-template-columns: 1fr 1fr; } .block-container:has(.answers) { max-width: 62rem; } }
.group.answer span { display: inline-block; } .group.answer b { font-size: .8em; font-weight: 800; }
@keyframes pop { from { transform: scale(.4, .2); opacity: 0; } 60% { transform: scale(1.04, 1.1); } }
/* ---- phones: fingers need bigger buttons, Safari zooms in on text boxes under 16px, and fewer animals keep it smooth */
.stApp button { touch-action: manipulation; }
@media (pointer: coarse) {
    .stApp button { min-height: max(44px, 2.75rem); }
    .stApp input { font-size: 16px !important; } }
@media (max-width: 640px) {
    .stApp { --nav: 3.4rem; --pt: calc(.8rem + env(safe-area-inset-top)); --pl: max(1rem, env(safe-area-inset-left)); }
    .stApp .st-key-nav_home button { padding: 0; width: 2.75rem; }
    .st-key-nav_home button p { font-size: 0 !important; }  /* only the little house; the word is still read aloud */
    .top { font-size: .95rem; gap: .5rem; }
    .block-container { padding: var(--pt) max(1rem, env(safe-area-inset-right)) calc(.5rem + env(safe-area-inset-bottom)) var(--pl); }
    .title { margin: 0 0 -.4rem; }
    .bub:nth-last-child(-n+7) { display: none; }
    .swim { zoom: .75; }
    .danger { box-shadow: inset 0 0 60px 12px #ff3b3b; } }
/* ---- the smallest phones */
@media (max-width: 640px) and (max-height: 600px) {
    .stApp { --pt: .4rem; }
    .stApp [data-testid="stVerticalBlock"] { gap: .55rem; }
    .clue { font-size: 1.05rem; line-height: 1.15; } .clue small { font-size: .85rem; } }
/* ---- a phone on its side: little height, so less empty space */
@media (max-height: 500px) {
    .stApp { --pt: .6rem; --pl: max(1rem, env(safe-area-inset-left)); }
    .block-container { padding: var(--pt) max(1rem, env(safe-area-inset-right)) .5rem var(--pl); max-width: 56rem; }
    .stApp [data-testid="stVerticalBlock"] { gap: .5rem; }
    .title { font-size: 1.7rem; margin: 0; }
    .prompt { font-size: 1.4rem; margin: .2rem 0; }
    .big { font-size: 2.6rem; } .drop { height: 3.6rem; font-size: 2rem; } }
@media (prefers-reduced-motion: reduce) {
    .sea *, .title span, .prompt, .big, .miss, .row, .group, .drop *, .burst *, .danger, .wrong, .gauge b { animation: none !important; }
    .cheer > b, .cheer div span { animation-name: calm !important; }
    .cheer p { display: none; }
    .stApp { transition: none; } }
@keyframes calm { 15%, 80% { opacity: 1; } }
</style>""".replace("ANGLER", ANGLER)

def _scene():
    """The same HTML every time, so the browser lets everything swim on when the screen changes."""
    rng = random.Random(7)
    out = [f'<div class="ray" style="left:{x}vw;animation-delay:-{d}s"></div>' for x, d in ((4, 0), (26, 4), (50, 7), (76, 2))]
    out.append('<div class="snow"></div>')
    #        zone    creature, size rem, height %, seconds, swims to the left
    swimmers = [("sun", "🐠", 2.2, 22, 26, 1), ("sun", "🐟", 1.7, 38, 34, 0), ("sun", "🐢", 3.0, 62, 52, 1), ("sun", "🐡", 2.1, 78, 40, 0),
                ("sun", "🐟 🐟<br>&nbsp;🐟 🐟", 1.2, 50, 30, 1), ("dusk", "🐬", 3.4, 24, 24, 1), ("dusk", "🦈", 4.2, 46, 38, 1),
                ("dusk", "🐋", 7.5, 66, 70, 1), ("dusk", "🐙", 3.0, 82, 60, 0), ("night", "🦑", 3.8, 30, 44, 0)]
    for zone, who, size, y, secs, back in swimmers:
        out.append(f'<div class="swim {"back " if back else ""}{zone}" style="top:{y}%;font-size:{size}rem;animation-duration:{secs}s;'
                   f'animation-delay:-{rng.uniform(0, secs):.0f}s"><div><span>{who}</span></div></div>')
    out.append('<div class="swim back night" style="top:56%;animation-duration:48s;animation-delay:-14s"><div class="angler"><div class="lure"></div></div></div>')
    out += [f'<div class="night" style="left:{x}vw;top:{y}%"><div class="jelly" style="font-size:{s}rem;animation-delay:-{d}s">🪼</div></div>'
            for x, y, s, d in ((8, 72, 4, 0), (84, 48, 3, 3), (70, 88, 2.4, 5))]
    out += [f'<div class="night" style="left:{rng.uniform(2, 96):.0f}vw;top:{rng.uniform(8, 94):.0f}%"><div class="glow" '
            f'style="animation-delay:-{rng.uniform(0, 4):.1f}s"></div></div>' for _ in range(12)]
    for _ in range(16):
        size = rng.uniform(5, 20)
        out.append(f'<div class="bub" style="left:{rng.uniform(1, 98):.0f}vw;width:{size:.0f}px;height:{size:.0f}px;'
                   f'animation-duration:{rng.uniform(9, 22):.0f}s;animation-delay:-{rng.uniform(0, 22):.0f}s"></div>')
    return '<div class="sea" aria-hidden="true">' + "".join(out) + "</div>"


SCENE = _scene()


def paint(total=0, limit=7000, gauge=False):
    """Call first on every screen: the deeper the dive, the darker the water and the stranger its animals."""
    st.html(STYLE)
    st.html(SCENE)
    st.html(f"<style>.stApp {{ --f: {min(1.0, max(0.0, total / limit)):.3f}; }}</style>")
    if gauge:
        st.html(f"""<div class="gauge" aria-hidden="true"><em style="top:-10px">0 m</em>
        <em style="top:calc(50% - 10px)">{limit // 2:,} m</em><em style="bottom:-10px">{limit:,} m</em><span><b>🤿</b></span></div>""")


def title(text):
    letters = "".join(f'<span style="--i:{i}">{escape(c)}</span>' for i, c in enumerate(text))
    st.html(f'<div class="title" role="heading" aria-level="1" aria-label="{escape(text)}">{letters}</div>')


def rows(items):
    st.html("".join(f'<div class="row" style="--i:{i}"><span>{escape(str(a))}</span><b>{escape(str(b))}</b></div>'
                    for i, (a, b) in enumerate(items)))


def big(metres, stamp, start=0):
    """The metres, counting up. stamp makes each one new, so that it counts again."""
    st.html(f"""<div class="big" id="n{stamp}">{metres:,} m</div><script>(() => {{
    const el = document.getElementById("n{stamp}"), to = {metres}, from = {start};
    if (!el || matchMedia("(prefers-reduced-motion: reduce)").matches || document.hidden) return;
    el.textContent = from.toLocaleString("en-US") + " m";
    let t0; const step = t => {{ t0 ??= t; const k = Math.min(1, (t - t0) / 1100), e = 1 - (1 - k) ** 3;
      el.textContent = Math.round(from + (to - from) * e).toLocaleString("en-US") + " m"; if (k < 1) requestAnimationFrame(step); }};
    requestAnimationFrame(step);
    setTimeout(() => {{ el.textContent = to.toLocaleString("en-US") + " m"; }}, 1500); }})()</script>""", unsafe_allow_javascript=True)


def drop(icon="🤿"):
    st.html(f'<div class="drop" aria-hidden="true"><i></i><i></i><b>{icon}</b></div>')


def burst(things="💎🐚⭐🫧"):
    parts = []
    for i in range(16):
        a = 2 * math.pi * i / 16
        parts.append(f'<span style="--x:{math.cos(a) * (150 + 40 * (i % 3)):.0f}px;--y:{math.sin(a) * (120 + 30 * (i % 3)):.0f}px;'
                     f'--r:{(i * 97) % 360 - 180}deg">{things[i % len(things)]}</span>')
    st.html('<div class="burst" aria-hidden="true">' + "".join(parts) + "</div>")


CHEERS = ("Woohoo!", "Bravo!", "Yesss!", "Brilliant!", "Superb!", "Nailed it!", "Whale done!", "Fin-tastic!", "Splash!", "Boom!", "Amazing!", "Shabash!")
DESI = ("Shabash!", "Zabardast!", "Wah wah!", "Kya baat hai!", "Ekdum sahi!", "Balle balle!")


def cheer(stamp, badges=(), words=CHEERS):
    """A quick cheer over the page with up to two badges; it fades by itself and never blocks a tap. Another stamp cheers again."""
    luck = random.Random(str(stamp))
    fans = "".join(f'<span style="--i:{i}">{f}</span>' for i, f in enumerate(luck.sample("🐬🐙🐠🐢🦀🐳🦭🐧", 5)))
    st.html(f'<div class="cheer" id="ch{stamp}" aria-hidden="true"><b>{luck.choice(words)}</b>'
            f'<div>{"".join(f"<span>{b}</span>" for b in list(badges)[:2])}</div><p>{fans}</p></div>')


def home_button(go_home):
    """On every page but the start screen itself, always in the same place."""
    st.button("Home", key="nav_home", icon="🏠", on_click=go_home)


def air(seconds, deadline, now, beside=False):
    """The air bar. A negative delay keeps it in step with the real clock when the page is drawn again."""
    st.html(f'<div class="bar{" beside" if beside else ""}"><i style="animation-duration:{seconds}s;animation-delay:-{seconds - (deadline - now):.2f}s"></i></div>')


def clock_face(left, seconds, hearts, beside=False):
    """Below zero it counts the time over, calmly."""
    over, s = left < 0, math.ceil(abs(left))
    low = not over and left <= max(4, seconds * .15)
    shown = f"{s // 60}:{s % 60:02}" if seconds > 60 else f"{s}s"
    st.html(f'<div class="clock{" low" if low else ""}{" beside" if beside else ""}">{"⏱️ +" if over else "🫧 "}{shown} &nbsp; {"❤️" * hearts}</div>'
            + ('<div class="danger" aria-hidden="true"></div>' if low else ""))
