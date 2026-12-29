"""Remembers, in this browser, which questions and puzzles were already shown, so none comes back.

The cookie `seen` holds "round.questions.puzzles"; the last two are hexadecimal numbers in which bit n stands
for entry n of the data file. So new questions and puzzles must be added at the END of those files."""
import re
import uuid

import streamlit as st

import engine as eng

S = st.session_state


def load():
    """Once per visit: who this browser is and what it has already seen."""
    if "who" in S:
        return
    # A random number kept in this browser, so two visitors with the same name don't share a daily dive.
    kept = st.context.cookies.get("diver", "")
    S.who = kept if re.fullmatch(r"[0-9a-f]{32}", kept) else uuid.uuid4().hex
    m = re.fullmatch(r"(\d{1,6})\.([0-9a-f]{1,600})\.([0-9a-f]{1,600})", st.context.cookies.get("seen", ""))
    S.seen_round = int(m[1]) if m else 0
    S.seen = _ids(int(m[2], 16), eng.questions()) if m else set()
    S.seen_puzzles = _ids(int(m[3], 16), eng.puzzles()) if m else set()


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


def save():
    """Writes the cookies. Another tab may have shown other questions meanwhile, so what it saved is kept too."""
    q, p = _hex(S.seen, eng.questions()), _hex(S.seen_puzzles, eng.puzzles())
    st.html(f"""<script>(() => {{
    const keep = "; path=/; max-age=31536000; SameSite=Lax", big = h => BigInt("0x" + h);
    document.cookie = "diver={S.who}" + keep;
    const old = document.cookie.match(/(?:^|; )seen=(\\d+)\\.([0-9a-f]+)\\.([0-9a-f]+)/);
    let q = big("{q}"), p = big("{p}");
    if (old && +old[1] > {S.seen_round}) return;
    if (old && +old[1] === {S.seen_round}) {{ q |= big(old[2]); p |= big(old[3]); }}
    document.cookie = "seen={S.seen_round}." + q.toString(16) + "." + p.toString(16) + keep;
    }})()</script>""", unsafe_allow_javascript=True)
