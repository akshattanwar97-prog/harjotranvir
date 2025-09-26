import streamlit as st
import hashlib, json, time
from dataclasses import dataclass
from typing import List, Dict

# ---------- Minimal blockchain for ticketing ----------
def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def header_hash(index: int, ts: int, prev: str, nonce: int, tx: Dict) -> str:
    payload = json.dumps(
        {"index": index, "ts": ts, "prev": prev, "nonce": nonce, "tx": tx},
        sort_keys=True, separators=(",", ":")
    )
    return sha256_hex(payload)

DIFFICULTY_ZEROS = 3  # demo-friendly Proof-of-Work

@dataclass
class Block:
    index: int
    ts: int
    prev: str
    tx: Dict
    nonce: int = 0
    def hash(self) -> str:
        return header_hash(self.index, self.ts, self.prev, self.nonce, self.tx)

def mine(block: Block, zeros: int = DIFFICULTY_ZEROS, max_iters: int = 5_000_000) -> str:
    """Simple PoW with a safety cap; relax difficulty by 1 if needed to complete."""
    target = "0" * zeros
    tries = 0
    block.nonce = 0
    while tries < max_iters:
        h = block.hash()
        if h.startswith(target):
            return h
        block.nonce += 1
        tries += 1
        if block.nonce % 100_000 == 0:
            block.ts = int(time.time())
    # Fallback for slow hardware
    target = "0" * max(zeros - 1, 1)
    while True:
        h = block.hash()
        if h.startswith(target):
            return h
        block.nonce += 1
        if block.nonce % 100_000 == 0:
            block.ts = int(time.time())

def make_genesis() -> Block:
    g = Block(
        index=0, ts=int(time.time()), prev="0"*64,
        tx={"action":"genesis","ticket_id":"GENESIS","event":"chain start","buyer":"system","issued_at":int(time.time())},
        nonce=0
    )
    # Light PoW for genesis
    target = "0"*2
    while True:
        if g.hash().startswith(target):
            return g
        g.nonce += 1

def valid_chain(chain: List[Block], zeros: int = DIFFICULTY_ZEROS) -> bool:
    if not chain:
        return False
    for i, b in enumerate(chain):
        h = b.hash()
        if i == 0:
            if b.prev != "0"*64 or not h.startswith("0"*2):
                return False
        else:
            if b.prev != chain[i-1].hash() or not h.startswith("0"*zeros):
                return False
    return True

def ticket_exists(chain: List[Block], ticket_id: str) -> bool:
    t = ticket_id.strip().lower()
    for b in chain:
        if b.index == 0:
            continue
        tx = b.tx
        if tx.get("action") == "issue" and tx.get("ticket_id","").lower() == t:
            return True
    return False

# ---------- Streamlit UI ----------
st.set_page_config(page_title="Blockchain Ticketing", page_icon="🎟️", layout="centered")

# Per-session chain state
if "chain" not in st.session_state:
    st.session_state.chain = [make_genesis()]

st.title("🎟️ Blockchain-based Event Ticketing")
st.caption("Issue tickets as blockchain transactions, verify by Ticket ID, and prevent duplicates with on-chain uniqueness checks.")

with st.sidebar:
    st.subheader("Settings")
    dz = st.number_input("Difficulty (leading zeros)", min_value=1, max_value=6, value=DIFFICULTY_ZEROS, step=1)  # numeric widget pattern [web:90]
    if st.button("Validate chain"):
        st.success(f"Chain valid: {valid_chain(st.session_state.chain, zeros=dz)}")

# Issue ticket
st.header("Issue Ticket")
c1, c2 = st.columns(2)
with c1:
    ticket_id = st.text_input("Ticket ID", placeholder="e.g., EVNT-2025-0001")  # text input pattern [web:26]
    event = st.text_input("Event", placeholder="e.g., Music Fest 2025")  # text input pattern [web:26]
with c2:
    buyer = st.text_input("Buyer (name/email)", placeholder="e.g., Akshat / a@b.com")  # text input pattern [web:26]
    seat = st.text_input("Seat/Zone (optional)", placeholder="e.g., A12 / VIP")  # text input pattern [web:26]

if st.button("Issue (mine new block)", type="primary"):
    tid = ticket_id.strip()
    ev = event.strip()
    by = buyer.strip()
    if not tid or not ev or not by:
        st.error("Ticket ID, Event, and Buyer are required.")
    elif ticket_exists(st.session_state.chain, tid):
        st.error("Duplicate Ticket ID detected. Choose a unique ID.")
    else:
        prev_hash = st.session_state.chain[-1].hash()
        tx = {"action":"issue","ticket_id":tid,"event":ev,"buyer":by,"seat":seat.strip(),"issued_at":int(time.time())}
        blk = Block(index=len(st.session_state.chain), ts=int(time.time()), prev=prev_hash, tx=tx)
        mine(blk, zeros=dz)
        st.session_state.chain.append(blk)
        st.success(f"Issued ticket {tid} in block #{blk.index}")

st.markdown("---")

# Verify ticket
st.header("Verify Ticket")
lookup = st.text_input("Enter Ticket ID to verify", placeholder="e.g., EVNT-2025-0001")  # text input pattern [web:26]
if lookup:
    q = lookup.strip().lower()
    found = None
    for b in st.session_state.chain:
        if b.index == 0:
            continue
        tx = b.tx
        if tx.get("action") == "issue" and tx.get("ticket_id","").lower() == q:
            found = b
            break
    if found:
        st.success("Valid ticket found on-chain.")
        with st.expander("Ticket details"):
            st.json({
                "block": found.index,
                "hash": found.hash(),
                "prev_hash": found.prev,
                "timestamp": found.ts,
                "ticket": found.tx
            })
    else:
        st.error("Ticket not found (invalid or not issued).")
else:
    st.info("Enter a Ticket ID to verify.")

st.markdown("---")

# All blocks timeline (newest first)
ok = valid_chain(st.session_state.chain, zeros=dz)
st.subheader(f"All Blocks (valid: {'Yes' if ok else 'No'}) — newest first")
for b in reversed(st.session_state.chain):
    st.write(f"Block #{b.index} • hash {b.hash()[:12]}…")
    with st.expander("Details"):
        st.json({
            "index": b.index,
            "timestamp": b.ts,
            "prev_hash": b.prev,
            "hash": b.hash(),
            "nonce": b.nonce,
            "tx": b.tx
        })
