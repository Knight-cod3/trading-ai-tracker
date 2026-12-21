"""Deliberately naive, loop-based reference implementation written from the pre-registration text."""
import math

def ref_trade(a, i0, direction, T, S, H, pip, markup, slip=0.2, target_extra=0.0):
    n = len(a["bid_o"]); half = markup * pip / 2
    if i0 < 0: return ("no_entry_bar", None)
    if i0 + H - 1 >= n: return ("range", None)
    def isnan(x): return x != x
    if isnan(a["bid_o"][i0]) or isnan(a["ask_o"][i0]): return ("no_entry_bar", None)
    entry_ask = a["ask_o"][i0] + half; entry_bid = a["bid_o"][i0] - half
    hit = None; last_close = None; stop_fill = None; ambiguous = False
    for j in range(i0, i0 + H):
        if isnan(a["bid_c"][j]) or isnan(a["ask_c"][j]): continue
        bo, bh, bl, bc = (a["bid_" + k][j] - half for k in "ohlc")
        ao, ah, al, ac = (a["ask_" + k][j] + half for k in "ohlc")
        if direction == "long":
            fav = round((bh - entry_ask) / pip, 6); adv = round((bl - entry_ask) / pip, 6)
            opn = round((bo - entry_ask) / pip, 6); cls = round((bc - entry_ask) / pip, 6)
        else:
            fav = round((entry_bid - al) / pip, 6); adv = round((entry_bid - ah) / pip, 6)
            opn = round((entry_bid - ao) / pip, 6); cls = round((entry_bid - ac) / pip, 6)
        last_close = cls
        t_hit = fav >= T + target_extra; s_hit = adv <= -S
        if t_hit or s_hit:
            sf = min(-S, opn)
            if t_hit and s_hit: hit = "A"; stop_fill = sf
            elif t_hit: hit = "T"
            else: hit = "S"; stop_fill = sf
            break
    def net(gross, exit_slip): return (gross - slip - exit_slip * slip) / S
    if hit == "T": return ("T", {"primary": net(T, 0), "ambig_win": net(T, 0), "ambig_split": net(T, 0)})
    if hit == "S": v = net(stop_fill, 1); return ("S", {"primary": v, "ambig_win": v, "ambig_split": v})
    if hit == "A": return ("A", {"primary": net(stop_fill, 1), "ambig_win": net(T, 0),
                                  "ambig_split": 0.5 * (net(stop_fill, 1) + net(T, 0))})
    v = net(last_close, 1)
    return ("TO", {"primary": v, "ambig_win": v, "ambig_split": v})
