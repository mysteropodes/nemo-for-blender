"""Un deuxième écran, quand il y en a un : une fenêtre détachée y va, la disposition l'y retient, on la reprend de là-bas ; et deux fenêtres l'une sur l'autre, c'est celle du dessus qui reçoit"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *
import bpy
fin = [calme(), *att]
E_ = OS_.ecrans()
def lieu(k): w = F.floating(k); return OS_.lieu(w, F.titre(w))
def met(k, r): return lambda: OS_.pose(F.floating(k), r() if callable(r) else r, F.titre(F.floating(k)))
def proche(a, b): return all(abs(p - q) < 3 for p, q in zip(a, b))
def reprend(k, vers):
    def f():
        w, m = F.floating(k), W(); a = Zo(k, w); r = next(r for r in a.regions if r.type == "HEADER"); x, y = r.x + 3, r.y + r.height / 2; X, Y = vers(); j, l = F.echelle(w), F.echelle(m)
        X, Y = ((X / l + m.x) - w.x) * j, ((Y / l + m.y) - w.y) * j
        e = lambda x, y, t="MOUSEMOVE", q="NOTHING": simule(w, type=t, value=q, x=int(x), y=int(y))
        return [lambda: (e(x + 30, y), e(x, y)), rien, lambda: e(x, y, "LEFTMOUSE", "PRESS"), *[lambda q=q: e(x + (X - x) * q / 4, y + (Y - y) * q / 4) for q in range(1, 5)], rien, lambda: R.update(t=DG.vise.get("texte"), e=(j, l)), lambda: e(X, Y, "LEFTMOUSE", "RELEASE"), rien]
    return geste(f)
print("ECRANS", E_, flush=True)
Q = [calme(), esc, lambda: [D.supprime(n) for n in list(D._saved)], fais("layout", do="LOAD", name="@standard"), *fin, fais("layout", do="RESET"), *fin]
if len(E_) > 1:
    P2 = [E_[1][0] + 60, E_[1][1] + 60, min(1000, E_[1][2] - 120), min(600, E_[1][3] - 120)]
    Q += [fais("pane", pane="VIEW", do="FLOAT"), *fin, met("VIEW", P2), *att, *att, *fin, v("la compo sur le deuxième écran", lambda: (proche(lieu("VIEW"), P2), (lieu("VIEW"), P2))), lambda: D.enregistre("Deux écrans"), *fin,
          fais("layout", do="LOAD", name="@animation"), *fin, *att, v("une autre disposition : plus de fenêtre", lambda: (not F.nos(),)), fais("layout", do="LOAD", name="Deux écrans"), *fin, *att, *att, v("« Deux écrans » : elle y retourne", lambda: (F.floating("VIEW") is not None and proche(lieu("VIEW"), P2), (lieu("VIEW"), P2))),
          reprend("VIEW", lambda: dans("TIME", .5, .9)), *fin, *att, v("reprise de là-bas, posée au-dessus de la timeline", lambda: (Zo("VIEW") is not None and Zo("VIEW").y > Zo("TIME").y and not F.nos(), (R["t"], R["e"], forme()))), lambda: D.supprime("Deux écrans"), *fin]
else: Q += [v("un seul écran ici : rien à essayer", lambda: (True, E_))]
# deux fenêtres superposées : Propriétés, et Kease ou, sans lui, la compo
K2 = "KEASE" if kease.there() else "VIEW"
def dessous(): r = lieu("R"); return [r[0] + 30, r[1] - 30, r[2], r[3]]
if OS_.systeme() is None: Q += [v("Linux : le système ne dit pas laquelle est dessus", lambda: (OS_.dessus() == [],))]
else: Q += [fais("layout", do="LOAD", name="@standard"), *fin, fais("layout", do="RESET"), *fin, fais("pane", pane="R", do="FLOAT"), *fin, fais("pane", pane=K2, do="FLOAT"), *fin, met(K2, dessous), *att, *att,
      v("deux fenêtres l'une sur l'autre : la souris vise celle du dessus", lambda: (lambda T_, q: (q is not None and F.titre(q) == next(t for t in T_ if t in {F.titre(w) for w in F.nos().values()}), (T_, q and F.titre(q))))(OS_.dessus(), F.sous(F.floating(K2), 300, 300)[0])),
      fais("layout", do="RESET"), *fin, v("tout est rentré", lambda: (not F.nos() and pareil(), forme()))]
deroule(Q, .08)
