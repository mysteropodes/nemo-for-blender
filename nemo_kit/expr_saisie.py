"""Le champ d'expression de la timeline : ce qui est écrit, ce qui est déplié, la place du champ à l'écran, et l'expression en train de s'écrire. Dessin : expr_dessin.py ; souris et touches : expr_field.py"""
import json
import os
import re
import time
import traceback
import blf
import bpy
from . import comp_layer, donnees, expr, expr_commandes, expr_complete, expr_notes, expr_valeurs, exprs, fx, fx_pile, js, liens_lus, links, reperes
from .machine import CMD
from .reperes import T
from .text_field import Field

EX = "\x00EX:"                                         # ligne de la timeline : EX + propriété
VU = "ak_expr_vu"                                      # sur le calque : {propriété: [lignes montrées ou 0, graphe du résultat]} des expressions dépliées
MOST = 8                                                # lignes montrées sans tirer le bord
live = None                                            # le champ où l'on écrit (Edit), ou rien
_scroll, _font = {}, [None]


def clip_get():
    return bpy.context.window_manager.clipboard


def clip_set(s):
    bpy.context.window_manager.clipboard = s


# ---------------------------------------------------------------- ce qui est écrit, ce qui est déplié
def has(o, p):
    return bool(expr_notes.rec(o, p) or liens_lus.drivers(o, p) or expr.has(o, p))


def path_in(o, p):
    """La propriété écrite comme dans After, vue de son propre calque"""
    r = exprs.ref(o, p)
    return r.partition(").")[2] if r and r.startswith("thisComp.layer(") else r


def source(o, p):
    """Le texte de l'expression, en JavaScript ; un lien du pickwhip ou un tremblement posé par un menu s'y écrit aussi"""
    r = expr_notes.rec(o, p)
    if r:
        return r["t"]
    n = liens_lus.notes(o).get(p)
    if not n or not liens_lus.drivers(o, p):
        return links.shown(o, p)
    if n.get("autres"):                                 # un lien par axe
        D = expr_valeurs.shape(o, p) or []
        L = {q.get("ci"): _link(o, p, q) for q in links.tous(n)}
        cut = {ci: links.split(t) for ci, t in L.items()}
        return "[" + ", ".join((cut[d] or cut.get(None) or {k: f"value[{k}]"})[k].strip() if d in cut or None in cut else f"value[{k}]" for k, d in enumerate(D)) + "]"
    return _link(o, p, n)


def _link(o, p, n):
    src = links.source(o, p, n.get("ci"))
    s = re.sub(r"\bvalue\b", "valeur", n["text"].strip().rstrip(";"))
    s = re.sub(r"(?<![\w.])(sin|cos|tan|abs|min|max|pow|sqrt|floor|ceil|round|exp|log|atan2)\(", r"Math.\1(", s)
    S, D, ci, r = expr_valeurs.shape(src or o, n["src"] if src else p) or [], expr_valeurs.shape(o, p) or [], n.get("ci"), "value"
    if src:
        r = path_in(src, n["src"])
        r = f"thisComp.layer({json.dumps(src.name, ensure_ascii=False)})." + r if r else "value"
        if n.get("sci") in S:
            r, S = f"{r}[{S.index(n['sci'])}]", []
    if s == "valeur" and ci is None and len(S) >= len(D) > 1:
        return r                                        # un lien tout simple : les deux propriétés entières

    def one(e, k):
        """Une composante : l'ancien langage calcule chaque axe à part"""
        return re.sub(r"\bvaleur\b(?!\s*\[)", lambda _m: r + (f"[{min(k, len(S) - 1)}]" if S else ""), e).replace("valeur", r)
    if len(D) < 2:
        return one(s, 0)
    each = links.split(s)
    return "[" + ", ".join(one(each[k].strip(), k) if each and k < len(each) else one(s, k) if not each and ci in (None, d) else f"value[{k}]" for k, d in enumerate(D)) + "]"


def start_text(o, p):
    return path_in(o, p) or "value"


def folds(o):
    try:
        return json.loads(o.get(VU, "{}"))
    except (TypeError, ValueError):
        return {}


def fold(o, p, on=True, lines=None, post=None):
    d = folds(o)
    if on:
        q = d.get(p, [0, 0])
        d[p] = [q[0] if lines is None else lines, q[1] if post is None else int(post)]
    else:
        d.pop(p, None)
    if d:
        o[VU] = json.dumps(d)
    elif VU in o:
        del o[VU]


def editing(o, p):
    return live is not None and live.path == p and live.name == o.name


def is_open(o, p):
    return editing(o, p) or VU in o and p in folds(o) and has(o, p)


def fault(o, p):
    """(ligne, message) de l'expression qui ne marche pas, ou None"""
    if editing(o, p):
        return live.err
    r = expr_notes.rec(o, p)
    return (r.get("line", 0), r["err"]) if r and r.get("err") and r["on"] else None


def height(o, p):
    """Hauteur de la ligne « Expression » sous cette propriété, 0 si elle est repliée"""
    if not is_open(o, p):
        return 0
    u = T().px
    t, n = live.f.text if editing(o, p) else source(o, p), folds(o).get(p, [0])[0]
    return int(max(u(36), (n or min(MOST, t.count("\n") + 1)) * line_h() + u(14)) + (u(17) if fault(o, p) else 0))


def line_h():
    return int(T().px(16))


def size():
    return T().px(12)


def font():
    if _font[0] is None:
        try:
            _font[0] = blf.load(os.path.join(bpy.utils.system_resource("DATAFILES", path="fonts"), "DejaVuSansMono.woff2"))
        except Exception:
            _font[0] = -1
        if _font[0] < 0:
            _font[0] = 1
    return _font[0]


def cell_w():
    """Largeur d'une case"""
    f = font()
    blf.size(f, size())
    return (blf.dimensions(f, "0" * 21)[0] - blf.dimensions(f, "0")[0]) / 20


def mono(x, y, s, color):
    f = font()
    blf.size(f, size())
    blf.color(f, *color)
    blf.position(f, round(x), round(y), 0)
    blf.draw(f, s)


class Zone:
    """La place d'un champ à l'écran, pour le dessiner et pour viser dedans"""

    def __init__(self, region, o, p, y0, y1):
        u = T().px
        self.o, self.p, self.on, self.err = o, p, editing(o, p), fault(o, p)
        self.f = live.f if self.on else Field(source(o, p))
        self.x0, self.x1, self.bottom = u(5), region.width - u(5), y0
        self.y1, self.y0 = y1 - u(3), y0 + u(4) + (u(17) if self.err else 0)
        self.lh, self.cw = line_h(), cell_w()
        self.gx = self.x0 + int(max(2, len(str(self.f.count))) * self.cw + u(18))        # fin de la colonne des numéros
        self.tx, self.tx1 = self.gx + u(14), self.x1 - u(14)
        self.rows = max(1, int((self.y1 - self.y0 - u(6)) // self.lh))
        self.gap, self.head = self.cw + u(2), T().x_of(region, bpy.context.scene.frame_current)
        self.wide = max(4, int((self.tx1 - self.tx - self.gap) / self.cw))
        self.s = _scroll.setdefault((o.name, p), [0, 0])
        self.s[0] = max(0, min(self.s[0], self.f.count - self.rows))

    @property
    def cut(self):
        """Case où passe la tête de lecture : Blender la dessine par-dessus tout, alors le texte s'écarte d'une lettre pour qu'elle n'en cache aucune"""
        return max(0, int((self.head - self.tx) / self.cw + self.s[1])) if self.tx < self.head < self.tx1 else 1e9

    def chase(self):
        """Fait défiler jusqu'au curseur"""
        k, x = self.f.where(self.f.b)
        s = self.s
        s[0] = min(max(s[0], k - self.rows + 1), k)
        s[1] = 0 if x < self.wide - 1 else min(max(s[1], x - self.wide + 2), max(0, x - 4))

    def base(self, k):
        """Ligne d'écriture de la ligne k"""
        return self.y1 - T().px(4) - (k - self.s[0] + 1) * self.lh + int(self.lh * .28)

    def X(self, x):
        return self.tx + (x - self.s[1]) * self.cw + self.gap * (x >= self.cut)

    def pos(self, mx, my):
        k = self.s[0] + int((self.y1 - T().px(4) - my) // self.lh)
        mx = max(self.tx + (self.cut - self.s[1]) * self.cw, mx - self.gap) if self.tx < self.head < min(mx, self.tx1) else mx
        return self.f.at(max(0, min(self.f.count - 1, k)), max(0, (mx - self.tx) / self.cw + self.s[1]))

    def thumb(self):
        """Ascenseur : (bas, haut), ou None si tout tient"""
        n = self.f.count
        if n <= self.rows:
            return None
        a, b = self.y0 + T().px(3), self.y1 - T().px(3)
        h = max(T().px(12), (b - a) * self.rows / n)
        top = b - (b - a - h) * self.s[0] / (n - self.rows)
        return top - h, top


def zones(context, region):
    t = T()
    return [Zone(region, o, p[len(EX):], y0, y1) for o, p, y0, y1, _c in t.rows(context, region)[1] if p.startswith(EX)]


def hit(region, subs, mx, my):
    """Sur un champ : ("FIELD" ou "FIELD_H" pour son bord du bas, (calque, propriété))"""
    for o, p, y0, y1, _c in subs:
        if p.startswith(EX) and y0 <= my < y1 and not o.hide_select:
            return ("FIELD_H" if my < y0 + T().px(5) else "FIELD"), (o, p[len(EX):])
    return None


# ---------------------------------------------------------------- écrire
class Edit:
    """Une expression en train d'être écrite"""

    def __init__(self, o, p, text=None):
        self.name, self.path, self.was = o.name, p, expr_notes.rec(o, p)
        self.had = source(o, p) if has(o, p) else ""
        self.err = fault(o, p)
        self.f = Field(self.had or start_text(o, p), whole=True)
        self.tried = self.synced = self.f.text
        self.free = js.available() and (bool(self.was) or not self.had)       # un lien ou un tremblement ne se remplace qu'à la validation
        self.shown = False                              # l'essai en cours a changé le calque
        self.pop, self.first, self.box, self.chase, self.cost, self.touch = None, 0, None, True, 0.0, time.monotonic()
        if text is not None:
            self.f.set(text)

    @property
    def o(self):
        return bpy.data.objects.get(self.name)

    def dark(self):
        """Curseur éteint : il clignote quand on s'arrête"""
        return (time.monotonic() - self.touch) % 1.06 > .6

    def names(self, kind, layer=None, effect=None):
        o = bpy.context.scene.objects.get(layer) if layer else self.o
        if kind == "layer":
            return [x.name for x in T().layers(bpy.context)]
        if kind == "comp":
            return [s.name for s in bpy.data.scenes if reperes.in_comp(s)]
        if kind == "file":
            return sorted(map(donnees.nom, donnees.tous()))
        st = [q for q in fx_pile.stack(o) if q[1] in fx.FX] if o else []
        if kind == "effect":
            return [fx_pile.title(o, i, k) for i, k, _on in st]
        n = int(effect) if effect.isdigit() else 0
        i, k = next(((i, k) for c, (i, k, _on) in enumerate(st, 1) if c == n or effect.lower() in {x.lower() for x in fx_pile.names(o, i, k)}), (0, None))
        if kind == "param":
            return [q[1][0] for q in exprs.settings(o, i, k)] if k else []
        if k == "object":                               # « shape » : la sorte de ce que rend l'effet, puis les noms rangés dedans
            v = exprs.data(o.get(fx_pile.prop(i, "objet"), ""))
            return ["object", *(v if isinstance(v, dict) else ())]
        return [{"string": "string", "array": "array", "matrix": "array", "layer": "layer", "menu": "prop", "integer": "prop"}.get(k, "prop array")] if k else []

    def look(self, force=False):
        """Cherche des propositions"""
        self.first = 0
        try:
            at, L = expr_complete.suggest(self.f.text, self.f.b, self.names, force) if self.f.a == self.f.b else (0, [])
        except Exception:
            traceback.print_exc()
            L = []
        self.pop = (at, L, 0) if L else None

    def take(self, k=None):
        at, L, i = self.pop
        expr_complete.accept(self.f, at, L[i if k is None else k])
        self.pop = None
        if self.f.text[self.f.b - 1:self.f.b] in tuple("\"'"):
            self.look()

    # -------------------------------------------------- clavier
    def key(self, kind, char="", shift=False, alt=False, cmd=False, ctrl=False):
        """Une touche. Rend « OK » pour valider, « NO » pour annuler, sinon rien"""
        f, pop, was = self.f, self.pop, self.f.text
        self.touch, self.chase, self.pop = time.monotonic(), True, None
        mac = CMD == "oskey"
        word, end = (alt, cmd) if mac else (cmd, False)
        far = "line" if end else "word" if word else "char"
        if kind == "ESC":
            return None if pop else "NO"
        if kind == "NUMPAD_ENTER" or kind == "RET" and cmd:
            return "OK"
        if kind in ("RET", "TAB") and pop and not shift:
            self.pop = pop
            self.take()
        elif kind == "RET":
            f.newline()
        elif kind == "TAB":
            f.tab(shift)
        elif kind in ("UP_ARROW", "DOWN_ARROW"):
            d = 1 if kind[0] == "D" else -1
            if pop and not (shift or cmd or alt):
                self.pop = pop[0], pop[1], (pop[2] + d) % len(pop[1])
            elif cmd:
                f.move(d, "all", shift)
            else:
                f.rise(d, shift)
        elif kind in ("PAGE_UP", "PAGE_DOWN"):
            f.rise(8 if kind[5] == "D" else -8, shift)
        elif kind in ("LEFT_ARROW", "RIGHT_ARROW"):
            f.move(1 if kind[0] == "R" else -1, far, shift)
        elif kind in ("HOME", "END"):
            f.move(1 if kind == "END" else -1, "all" if cmd else "line", shift)
        elif kind in ("BACK_SPACE", "DEL"):
            f.erase(1 if kind == "DEL" else -1, far)
            if f.text != was and pop:
                self.look()
        elif ctrl and mac and kind in "AE":
            f.move(1 if kind == "E" else -1, "line", shift)
        elif ctrl and kind == "SPACE":
            self.look(True)
        elif cmd and not alt and kind in "ACXVZY" and len(kind) == 1:
            if kind == "A":
                f.every()
                self.chase = False
            elif kind == "V":
                f.insert(clip_get())
            elif kind in "CX":
                if f.picked:
                    clip_set(f.picked)
                    if kind == "X":
                        f.insert("")
            elif kind == "Y" or shift:
                f.redo()
            else:
                f.undo()
        elif char and not cmd and (not ctrl or alt):    # Option + touche : { [ ] } | ~ sur un clavier français
            f.type(char)
            self.look()
        else:
            self.pop, self.chase = pop, False
        return None

    # -------------------------------------------------- calcul
    def tick(self):
        """Quand on s'arrête d'écrire : l'essai à l'écran. Rend vrai s'il faut redessiner"""
        o, now = self.o, self.f.text
        if o is None:
            return False
        r = expr_notes.rec(o, self.path)
        if now == self.tried and self.shown and r and r["t"] != self.synced:          # écrit entre-temps dans le grand éditeur
            self.f.set(r["t"])
            self.tried = self.synced = self.f.text
            return True
        if now == self.tried or self.pop or time.monotonic() - self.touch < max(.35, min(2, self.cost * 4)):
            return False
        return self.attempt()

    def attempt(self):
        self.tried = self.f.text
        if not self.free or not self.tried.strip():
            return False
        t, o = time.monotonic(), self.o
        expr_commandes.put(o, self.path, self.tried, hold=True)
        r = expr_notes.rec(o, self.path)
        self.shown, self.synced, self.cost = True, r["t"], time.monotonic() - t
        self.err = (r.get("line", 0), r["err"]) if r.get("err") else None
        T().redraw()
        return True

    def keep(self):
        """Valide"""
        global live
        live, o, p, t = None, self.o, self.path, self.f.text
        if o is None:
            return
        if t == self.had and not self.shown:            # rien n'a bougé
            fold(o, p)
            return
        if t == self.had and self.was:
            expr_commandes.restore(o, p, self.was)
            return
        if not t.strip():
            liens_lus.remove(o, p)
            fold(o, p, False)
        elif js.available():
            if self.shown and t == self.tried and not self.err:
                expr_notes._held.discard((o.name, p))        # déjà calculée
            else:
                expr_commandes.put(o, p, t)
            fold(o, p)
        else:
            links.put(o, p, None, t)
            fold(o, p)
        comp_layer.fold()
        bpy.ops.ed.undo_push(message="Expression")
        T().redraw()

    def drop(self):
        """Annule : l'expression d'avant revient, ou rien s'il n'y en avait pas"""
        global live
        live, o = None, self.o
        if o is None:
            return
        if self.shown:
            expr_commandes.restore(o, self.path, self.was)
        T().redraw()


def close(ok=True):
    if live:
        live.keep() if ok else live.drop()
