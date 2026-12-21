import json, os, hashlib
class ChainLog:
    """Append-only jsonl with a hash chain (tamper-evident, not tamper-proof)."""
    def __init__(self, path): self.path = path
    def rows(self): return [json.loads(x) for x in open(self.path).read().splitlines() if x.strip()] if os.path.exists(self.path) else []
    def head(self): r = self.rows(); return r[-1]["chain"] if r else "GENESIS"
    def append(self, rec):
        prev = self.head(); body = json.dumps(rec, sort_keys=True, default=str); rec = dict(rec, prev=prev, chain=hashlib.sha256((prev + body).encode()).hexdigest())
        with open(self.path, "a") as f: f.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        return rec
    def verify(self):
        prev = "GENESIS"; probs = []
        for k, r in enumerate(self.rows()):
            core = {a: b for a, b in r.items() if a not in ("prev", "chain")}
            if r["prev"] != prev or r["chain"] != hashlib.sha256((prev + json.dumps(core, sort_keys=True, default=str)).encode()).hexdigest(): probs.append(f"{os.path.basename(self.path)} row {k}: chain broken")
            prev = r["chain"]
        return probs
