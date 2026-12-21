"""Family 11: six models from the user's own documents, downscaled to M15. Inputs are M15 bar arrays in PIPS (o,h,l,c) plus
a context dict. Every generator returns a list of (k, pred): the signal is known at the CLOSE of M15 bar k (entry = next bar open)."""
import numpy as np
from . import trend_pullback as tp

def er(c, k, n=8):
    """Kaufman efficiency ratio over the last n bars ending at k (close-to-close)."""
    if k - n < 0: return np.nan
    seg = c[k - n:k + 1]; path = np.abs(np.diff(seg)).sum()
    return np.nan if path == 0 else abs(seg[-1] - seg[0]) / path

def m1_zone_return(o, h, l, c, atr, win_ok, dep=1.5, life=96):
    """Supply/demand zone first return. Demand: bearish base bar j, then close[j+3]-close[j] >= dep*ATR; zone [low_j, open_j].
    Supply: bullish base bar j, close[j]-close[j+3] >= dep*ATR; zone [open_j, high_j]. Zone known at close of j+3. First later bar k whose range
    enters the zone (and whose close is not beyond the far edge) gives the event; call = bounce away from the zone. One event per zone."""
    out = []; n = len(c)
    for j in range(1, n - 4):
        a = atr[j]
        if not np.isfinite(a): continue
        for kind in (1, -1):
            if kind == 1 and not (c[j] < o[j] and c[j + 3] - c[j] >= dep * a): continue
            if kind == -1 and not (c[j] > o[j] and c[j] - c[j + 3] >= dep * a): continue
            zlo, zhi = (l[j], o[j]) if kind == 1 else (o[j], h[j])
            for k in range(j + 4, min(n, j + 4 + life)):
                touched = (l[k] <= zhi) if kind == 1 else (h[k] >= zlo)
                if touched:
                    inside_ok = (c[k] >= zlo) if kind == 1 else (c[k] <= zhi)
                    if inside_ok and win_ok[k]: out.append((k, kind))
                    break
    return out

def m2_consolidation_fade(o, h, l, c, win_ok, er_max=0.3, edge=0.10, n=8):
    """Choppy last 2h (ER<=er_max): close in top/bottom `edge` of the n-bar range -> fade. Min spacing n bars between events."""
    out = []; last = -10**9
    for k in range(n, len(c)):
        if k - last < n or not win_ok[k]: continue
        e = er(c, k, n)
        if not np.isfinite(e) or e > er_max: continue
        hi = h[k - n + 1:k + 1].max(); lo = l[k - n + 1:k + 1].min(); rg = hi - lo
        if rg <= 0: continue
        pos = (c[k] - lo) / rg
        if pos >= 1 - edge: out.append((k, -1)); last = k
        elif pos <= edge: out.append((k, 1)); last = k
    return out

def m3_follow_through(o, h, l, c, win_ok, er_min=0.6, n=8):
    """Directional last 2h (ER>=er_min): after a bar closing against the trend (small pullback), call the trend direction. Min spacing n bars."""
    out = []; last = -10**9
    for k in range(n, len(c)):
        if k - last < n or not win_ok[k]: continue
        e = er(c, k - 1, n)
        if not np.isfinite(e) or e < er_min: continue
        d = int(np.sign(c[k - 1] - c[k - 1 - n]))
        if d != 0 and np.sign(c[k] - o[k]) == -d: out.append((k, d)); last = k
    return out

def m4_orb_retest(o, h, l, c, win_start, win_len, win_ok, retest_bars=8):
    """Opening-range break with retest. win_start: list of M15 bar indices where each window begins (bar index of the first bar at/after the window start).
    Range = first 2 bars (30 min). First close beyond the range after that, then a bar whose range returns to the broken edge, then a close back beyond it -> event."""
    out = []
    for s in win_start:
        if s < 0 or s + 2 >= len(c): continue
        hi = h[s:s + 2].max(); lo = l[s:s + 2].min(); end = min(len(c), s + win_len)
        st = None; k = s + 2
        while k < end:
            if st is None:
                if c[k] > hi: st = (1, hi, k)
                elif c[k] < lo: st = (-1, lo, k)
            else:
                d, edge, kb = st
                if k - kb > retest_bars: break
                if k > kb and ((l[k] <= edge) if d == 1 else (h[k] >= edge)):
                    for q in range(k, min(end, kb + retest_bars + 1)):
                        if (c[q] > edge) if d == 1 else (c[q] < edge):
                            if win_ok[q]: out.append((q, d))
                            break
                    break
            k += 1
    return out

def m5_level_retest(o, h, l, c, levels_hi, levels_lo, win_start, win_len, win_ok, retest_bars=8):
    """Break-and-retest of a key level. levels_hi/lo are arrays aligned to windows (value known at window start). Up-break: close above levels_hi, then low back to it,
    then close above again -> call UP (mirror for levels_lo). First event per level per window."""
    out = []
    for w, s in enumerate(win_start):
        if s < 0: continue
        end = min(len(c), s + win_len)
        for lvl, d in ((levels_hi[w], 1), (levels_lo[w], -1)):
            if not np.isfinite(lvl): continue
            kb = None
            for k in range(s, end):
                if kb is None:
                    if (c[k] > lvl and c[s] <= lvl) if d == 1 else (c[k] < lvl and c[s] >= lvl): kb = k
                else:
                    if k - kb > retest_bars: break
                    if k > kb and ((l[k] <= lvl) if d == 1 else (h[k] >= lvl)):
                        for q in range(k, min(end, kb + retest_bars + 1)):
                            if (c[q] > lvl) if d == 1 else (c[q] < lvl):
                                if win_ok[q]: out.append((q, d))
                                break
                        break
    return out

def m6_compression_breakout(o, h, l, c, win_ok, n=8, look=480, ratio=0.6):
    """Compression: n-bar range < ratio * mean n-bar range of the previous `look` bars. First close beyond that n-bar range afterwards (within 8 bars) -> call break side. Spacing n bars."""
    out = []; N = len(c)
    rngs = np.full(N, np.nan)
    for k in range(n - 1, N): rngs[k] = h[k - n + 1:k + 1].max() - l[k - n + 1:k + 1].min()
    last = -10**9
    for k in range(look + n, N - 9):
        if k - last < n: continue
        base = np.nanmean(rngs[k - look:k - n:4])
        if not np.isfinite(base) or rngs[k] >= ratio * base: continue
        hi = h[k - n + 1:k + 1].max(); lo = l[k - n + 1:k + 1].min()
        for q in range(k + 1, k + 9):
            if c[q] > hi or c[q] < lo:
                if win_ok[q]: out.append((q, 1 if c[q] > hi else -1))
                last = k; break
    return out
