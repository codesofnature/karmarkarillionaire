"""Remembers, in this browser, which questions, puzzles and words were already shown, so none comes back.

The cookie `seen` holds "round.questions.puzzles.words"; the last three are hexadecimal numbers in which bit n stands
for entry n of the data file. So new ones must be added at the END of those files. Cookies from before the words have only the first three parts."""
import re
import uuid

import streamlit as st

import engine as eng

S = st.session_state


# Runs in the player's browser. Streamlit's cloud keeps a site's own cookies to itself, so the browser reads them
# here and sends "who.round.questions.puzzles.words" whenever it remembers something that the game does not know yet.
KEEPER = """
export default function ({ data, setStateValue }) {
  const keep = "; path=/; max-age=31536000; SameSite=Lax", big = h => BigInt("0x" + h);
  const read = r => (document.cookie.match(r) || [])[1];
  const who = read(/(?:^|; )diver=([0-9a-f]{32})(?:;|$)/) || data.who;
  const old = (read(/(?:^|; )seen=(\\d{1,6}(?:\\.[0-9a-f]{1,1200}){2,3})(?:;|$)/) || "0.0.0").split(".");
  let round = data.round, q = big(data.q), p = big(data.p), w = big(data.w);
  old[3] ||= "0";
  if (+old[0] > round) { round = +old[0]; q = big(old[1]); p = big(old[2]); w = big(old[3]); }
  else if (+old[0] === round) { q |= big(old[1]); p |= big(old[2]); w |= big(old[3]); }
  const seen = [round, q.toString(16), p.toString(16), w.toString(16)].join(".");
  document.cookie = "diver=" + who + keep;
  document.cookie = "seen=" + seen + keep;
  const all = who + "." + seen;
  if (all !== [data.who, data.round, data.q, data.p, data.w].join(".") && window.karmaSent !== all) {
    window.karmaSent = all;
    setStateValue("kept", all);
  }
}
"""


def load():
    """Once per visit. Until the browser has answered, this is a new player."""
    if "who" not in S:
        # A random number kept in the browser, so two visitors with the same name don't share a daily dive.
        S.update(who=uuid.uuid4().hex, seen_round=0, seen=set(), seen_puzzles=set(), seen_words=set(), kept="")


def absorb(kept):
    """What the browser remembers from earlier visits, or from another tab."""
    m = re.fullmatch(r"([0-9a-f]{32})\.(\d{1,6})\.([0-9a-f]{1,1200})\.([0-9a-f]{1,1200})\.([0-9a-f]{1,1200})", kept or "")
    if not m or kept == S.kept:
        return
    S.kept, S.who, n = kept, m[1], int(m[2])
    questions, puzzles, words = (_ids(int(bits, 16), items) for bits, items in zip(m.group(3, 4, 5), (eng.questions(), eng.puzzles(), eng.words())))
    if n > S.seen_round:
        S.update(seen_round=n, seen=questions, seen_puzzles=puzzles, seen_words=words)
    elif n == S.seen_round:
        S.update(seen=S.seen | questions, seen_puzzles=S.seen_puzzles | puzzles, seen_words=S.seen_words | words)


def _ids(bits, items):
    return {x["id"] for n, x in enumerate(items) if bits >> n & 1}


def _hex(ids, items):
    return f"{sum(1 << n for n, x in enumerate(items) if x['id'] in ids):x}"


def forget(kind, ids):
    """All were played, and the player starts over: these may be shown again. kind: seen, seen_puzzles or seen_words."""
    S[kind] = S[kind] - set(ids)
    S.seen_round += 1


def sync():
    """On every screen: tells the browser what was shown, and learns what it remembers."""
    data = {"who": S.who, "round": S.seen_round, "q": _hex(S.seen, eng.questions()), "p": _hex(S.seen_puzzles, eng.puzzles()),
            "w": _hex(S.seen_words, eng.words())}
    keeper = st.components.v2.component("karmarkarillionaire_memory", js=KEEPER)
    absorb(keeper(key="memory", data=data, on_kept_change=lambda: None).kept)
