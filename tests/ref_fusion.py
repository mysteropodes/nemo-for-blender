"""Référence indépendante : les modes de fusion écrits au pas à pas du texte du W3C, et des définitions publiques d'Adobe pour les autres. Valeurs d'écran, de 0 à 1."""
def dodge(b, s): return 0 if b == 0 else 1 if s >= 1 else min(1, b / (1 - s))
def burn(b, s): return 1 if b >= 1 else 0 if s <= 0 else 1 - min(1, (1 - b) / s)
def hard(b, s): return b * 2 * s if s <= .5 else b + (2 * s - 1) - b * (2 * s - 1)
def soft(b, s):
    if s <= .5: return b - (1 - 2 * s) * b * (1 - b)
    return b + (2 * s - 1) * ((((16 * b - 12) * b + 4) * b if b <= .25 else b ** .5) - b)
def clamp(x): return max(0, min(1, x))
UN = {"NORMAL": lambda b, s: s, "DARKEN": min, "MULTIPLY": lambda b, s: b * s, "COLOR_BURN": burn, "LINEAR_BURN": lambda b, s: clamp(b + s - 1), "ADD": lambda b, s: clamp(b + s), "LINEAR_DODGE": lambda b, s: clamp(b + s),
      "LIGHTEN": max, "SCREEN": lambda b, s: 1 - (1 - b) * (1 - s), "COLOR_DODGE": dodge, "OVERLAY": lambda b, s: hard(s, b), "SOFT_LIGHT": soft, "HARD_LIGHT": hard, "LINEAR_LIGHT": lambda b, s: clamp(b + 2 * s - 1),
      "VIVID_LIGHT": lambda b, s: burn(b, 2 * s) if s <= .5 else dodge(b, 2 * s - 1), "PIN_LIGHT": lambda b, s: min(b, 2 * s) if s <= .5 else max(b, 2 * s - 1), "HARD_MIX": lambda b, s: 1 if b + s >= 1 - 1e-6 else 0,
      "DIFFERENCE": lambda b, s: abs(b - s), "EXCLUSION": lambda b, s: b + s - 2 * b * s, "SUBTRACT": lambda b, s: clamp(b - s), "DIVIDE": lambda b, s: 1 if s <= 0 and b > 0 else 0 if s <= 0 else clamp(b / s)}
def lum(c): return .3 * c[0] + .59 * c[1] + .11 * c[2]
def clip(c):
    l, n, x = lum(c), min(c), max(c)
    if n < 0: c = [l + (v - l) * l / (l - n) for v in c]
    if x > 1: c = [l + (v - l) * (1 - l) / (x - l) for v in c]
    return c
def setlum(c, l): d = l - lum(c); return clip([v + d for v in c])
def sat(c): return max(c) - min(c)
def setsat(c, s):
    i = sorted(range(3), key=lambda k: c[k]); o = [0, 0, 0]
    if c[i[2]] > c[i[0]]: o[i[1]] = (c[i[1]] - c[i[0]]) * s / (c[i[2]] - c[i[0]]); o[i[2]] = s
    return o
TROIS = {"HUE": lambda b, s: setlum(setsat(s, sat(b)), lum(b)), "SATURATION": lambda b, s: setlum(setsat(b, sat(s)), lum(b)), "COLOR": lambda b, s: setlum(s, lum(b)), "LUMINOSITY": lambda b, s: setlum(b, lum(s)),
         "DARKER_COLOR": lambda b, s: b if lum(b) <= lum(s) else s, "LIGHTER_COLOR": lambda b, s: s if lum(b) <= lum(s) else b}
def fondre(mode, b, s): return [float(v) for v in (TROIS[mode](b, s) if mode in TROIS else [UN[mode](x, y) for x, y in zip(b, s)])]
def pile(mode, b, ab, s, a):
    """Couleurs d'écran et opacités → (couleur d'écran, opacité), formule générale du W3C"""
    o = ab + a - ab * a; f = fondre(mode, b, s)
    return [((1 - ab) * a * y + ab * a * m + (1 - a) * ab * x) / o if o else 0 for x, y, m in zip(b, s, f)], o
