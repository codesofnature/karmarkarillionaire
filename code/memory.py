"""Remembers, in this browser, which questions and puzzles were already shown, so none comes back.

The cookie `seen` holds "round.questions.puzzles"; the last two are hexadecimal numbers in which bit n stands
for entry n of the data file. So new questions and puzzles must be added at the END of those files."""
import re
import uuid

import streamlit as st

import engine as eng

S = st.session_state


# Runs in the player's browser. Streamlit's cloud keeps a site's own cookies to itself, so the browser reads them
# here and sends "who.round.questions.puzzles" whenever it remembers something that the game does not know yet.
KEEPER = """
export default function ({ data, setStateValue }) {
  const keep = "; path=/; max-age=31536000; SameSite=Lax", big = h => BigInt("0x" + h);
  const read = r => (document.cookie.match(r) || [])[1];
  const who = read(/(?:^|; )diver=([0-9a-f]{32})(?:;|$)/) || data.who;
  const old = (read(/(?:^|; )seen=(\\d{1,6}\\.[0-9a-f]{1,600}\\.[0-9a-f]{1,600})(?:;|$)/) || "0.0.0").split(".");
  let round = data.round, q = big(data.q), p = big(data.p);
  if (+old[0] > round) { round = +old[0]; q = big(old[1]); p = big(old[2]); }
  else if (+old[0] === round) { q |= big(old[1]); p |= big(old[2]); }
  const seen = [round, q.toString(16), p.toString(16)].join(".");
  document.cookie = "diver=" + who + keep;
  document.cookie = "seen=" + seen + keep;
  const all = who + "." + seen;
  if (all !== [data.who, data.round, data.q, data.p].join(".") && window.karmaSent !== all) {
    window.karmaSent = all;
    setStateValue("kept", all);
  }
}
"""


def load():
    """Once per visit. Until the browser has answered, this is a new player."""
    if "who" not in S:
        # A random number kept in the browser, so two visitors with the same name don't share a daily dive.
        S.update(who=uuid.uuid4().hex, seen_round=0, seen=set(), seen_puzzles=set(), kept="")


def absorb(kept):
    """What the browser remembers from earlier visits, or from another tab."""
    m = re.fullmatch(r"([0-9a-f]{32})\.(\d{1,6})\.([0-9a-f]{1,600})\.([0-9a-f]{1,600})", kept or "")
    if not m or kept == S.kept:
        return
    S.kept, S.who, n = kept, m[1], int(m[2])
    questions, puzzles = _ids(int(m[3], 16), eng.questions()), _ids(int(m[4], 16), eng.puzzles())
    if n > S.seen_round:
        S.update(seen_round=n, seen=questions, seen_puzzles=puzzles)
    elif n == S.seen_round:
        S.update(seen=S.seen | questions, seen_puzzles=S.seen_puzzles | puzzles)


def _ids(bits, items):
    return {x["id"] for n, x in enumerate(items) if bits >> n & 1}


def _hex(ids, items):
    return f"{sum(1 << n for n, x in enumerate(items) if x['id'] in ids):x}"


def forget(ids, puzzles=False):
    """The player asked to start over: these may be shown again."""
    if puzzles:
        S.seen_puzzles = S.seen_puzzles - set(ids)
    else:
        S.seen = S.seen - set(ids)
    S.seen_round += 1


def sync():
    """On every screen: tells the browser what was shown, and learns what it remembers."""
    data = {"who": S.who, "round": S.seen_round, "q": _hex(S.seen, eng.questions()), "p": _hex(S.seen_puzzles, eng.puzzles())}
    keeper = st.components.v2.component("karmarkarillionaire_memory", js=KEEPER)
    absorb(keeper(key="memory", data=data, on_kept_change=lambda: None).kept)
