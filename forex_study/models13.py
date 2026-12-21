"""Family 13 helper: zone-return variants with explicit departure size and speed (extends models11.m1_zone_return without changing it)."""
import numpy as np
def zone_return_variant(o, h, l, c, atr, win_ok, dep=1.5, nb=3, life=96):
    """Like models11.m1_zone_return but the departure must be >= dep*ATR within nb bars after the base bar (nb=1 = 'fast'). Returns (k, pred, depart_atr) where depart_atr is
    the measured departure in ATR units (close[j+nb]-close[j] for demand, mirrored for supply)."""
    out = []; n = len(c)
    for j in range(1, n - nb - 1):
        a = atr[j]
        if not np.isfinite(a): continue
        for kind in (1, -1):
            d = kind * (c[j + nb] - c[j]) / a
            if kind == 1 and not (c[j] < o[j] and d >= dep): continue
            if kind == -1 and not (c[j] > o[j] and d >= dep): continue
            zlo, zhi = (l[j], o[j]) if kind == 1 else (o[j], h[j])
            for k in range(j + nb + 1, min(n, j + nb + 1 + life)):
                touched = (l[k] <= zhi) if kind == 1 else (h[k] >= zlo)
                if touched:
                    if ((c[k] >= zlo) if kind == 1 else (c[k] <= zhi)) and win_ok[k]: out.append((k, kind, float(d)))
                    break
    return out
