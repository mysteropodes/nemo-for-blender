"""La console, comme FX Console dans After : ce que « Rechercher une commande » (finder.py) ouvre dans une compo. Taper quelques lettres, Entrée. Effets, calques, préréglages, outils, commandes et calques de la compo au même endroit, dessinés sur la vue.
Les commandes viennent de cherche.py, que finder.py remplit ; le tri, de console_tri.py. Ce qui sert souvent remonte, et s'affiche avant qu'on ait rien tapé."""
import json
import traceback
import bpy
from . import console_tri, fichiers, finder
from .cherche import CMDS
from .gfx import Pen, fit, text, width
from .machine import CMD
from .reperes import T, in_comp, voisine
from .rulers import rgb                                 # les formes ; les textes, eux, se passent de conversion (encre)
from .style import ACCENT, BARS, BG, DIM, FAINT, PANEL3, TEXT, VIOLET, rgb as encre

FICHIER = "console.json"
GENRES = [("TOUT", "Tout", ACCENT), ("EFFET", "Effets", VIOLET), ("NOUVEAU", "Nouveau", BARS["CURVE"]), ("PRET", "Préréglages", BARS["FONT"]), ("OUTIL", "Outils", BARS["CAMERA"]), ("CALQUE", "Calques", BARS["EMPTY"]), ("CMD", "Commandes", "9FB4F5")]
TEINTE = {k: c for k, _n, c in GENRES}
NOM = {k: n for k, n, _c in GENRES}
PAR_OP = {"nemo_kit.fx_add": "EFFET", "nemo_kit.add_layer": "NOUVEAU", "nemo_kit.camera": "NOUVEAU", "nemo_kit.comp_new": "NOUVEAU", "nemo_kit.preset_apply": "PRET", "nemo_kit.animate_text": "PRET", "nemo_kit.expression": "PRET", "nemo_kit.tool": "OUTIL"}
DEPART = [("nemo_kit.add_layer", "TEXT"), ("nemo_kit.add_layer", "SOLID"), ("nemo_kit.add_layer", "NULL"), ("nemo_kit.add_layer", "ADJUST"), ("nemo_kit.fx_add", "blur"), ("nemo_kit.fx_add", "glow"), ("nemo_kit.camera", None)]
AVANCE = {"NOUVEAU": 25, "EFFET": 10}                    # à nom aussi proche, ajouter un calque ou un effet passe devant le reste
LIGNES = 9
_ouverte, _poignee, _dit = {}, None, set()


def cle(op, args):
    return op + " " + json.dumps(args, sort_keys=True)


def entrees(scene):
    """[(clé, nom, genre, autres noms, commande ou nom de calque)]"""
    out, vus = [], set()
    for c in CMDS:
        nom, _autres, op, args, _tl = c
        k = cle(op, args)
        if k in vus:
            continue
        vus.add(k)
        if op == "nemo_kit.fx_add" and args.get("kind") in finder.FX:
            nom = finder.FX[args["kind"]][0]
        out.append((k, nom, PAR_OP.get(op, "CMD"), finder.autres(c), c))
    t = T()
    for o in t.layers(bpy.context) if t else ():
        out.append(("calque " + o.name, o.name, "CALQUE", [], o.name))
    return out


def raccourcis():
    """{clé: touche}, d'après les touches vraiment inscrites"""
    out, kc = {}, bpy.context.window_manager.keyconfigs.addon
    for km in kc.keymaps if kc else ():
        for i in km.keymap_items:
            if not i.active or not i.idname.startswith(("nemo_kit.", "object.", "wm.")) or i.map_type != "KEYBOARD" or i.value != "PRESS":
                continue
            op, args = i.idname, {}
            if op in {"nemo_kit.key", "nemo_kit.resolve", "nemo_kit.in_view"}:
                op = i.properties.op
                try:
                    args = json.loads(i.properties.args or "{}")
                except ValueError:
                    continue
            elif op.startswith("nemo_kit."):
                args = {k: v for k, v in i.properties.items()} if hasattr(i.properties, "items") else {}
                args = {k: getattr(i.properties, k, v) for k, v in args.items()}
            try:
                out.setdefault(cle(op, args), i.to_string())
            except TypeError:                           # un réglage qui ne s'écrit pas : pas de touche affichée
                pass
    return out


class Etat:
    """Ce que montre la console : le texte, la liste, la ligne choisie"""

    def __init__(self, scene):
        d = fichiers.store(FICHIER, {})[1]
        self.usages = {k: n for k, n in d.get("usages", {}).items() if isinstance(n, (int, float))} if isinstance(d, dict) else {}
        self.L, self.touches = entrees(scene), raccourcis()
        self.N = [(e[0], console_tri.nu(e[1]), [console_tri.nu(w) for w in (*e[3], *map(console_tri.initiales, (e[1], *e[3]))) if w], AVANCE.get(e[2], 0)) for e in self.L]
        self.tape, self.genre, self.k, self.haut, self.dit = "", 0, 0, 0, ""
        self.cherche()

    def cherche(self):
        g = GENRES[self.genre][0]
        I = [i for i, e in enumerate(self.L) if g in ("TOUT", e[2])]
        N = [self.N[i] for i in I]
        R = [I[i] for i in console_tri.tri(self.tape, N, self.usages)]
        if not self.tape.strip() and len(R) < LIGNES:   # rien tapé, peu d'habitudes : de quoi commencer
            par = {(e[4][2], e[4][3].get("kind")): i for i, e in enumerate(self.L) if e[2] != "CALQUE"}
            suite = [par[q] for q in DEPART if q in par] if g == "TOUT" else I
            R += [i for i in suite if i not in R][:60 - len(R)]
        self.R, self.k, self.haut = R, 0, 0

    def bouge(self, d):
        if self.R:
            self.k = (self.k + d) % len(self.R)
            self.haut = min(max(self.haut, self.k - LIGNES + 1), self.k)

    def note(self, k):
        """Une commande qui vient de servir compte double, et les vieilles habitudes s'effacent"""
        U = {q: n * .97 for q, n in self.usages.items() if n > .3}
        U[k] = U.get(k, 0) + 2
        self.usages = U
        try:
            fichiers.keep(FICHIER, {"usages": U})
        except OSError:                                 # dossier protégé : la console marche, sans mémoire
            pass


class AK_OT_console(bpy.types.Operator):
    "Taper quelques lettres pour ajouter un effet, un calque, un préréglage, ou lancer une commande"
    bl_idname = "nemo_kit.console"
    bl_label = "Console"
    bl_options = {"INTERNAL"}                           # on l'ouvre par nemo_kit.find

    @classmethod
    def poll(cls, context):
        """Il faut une compo assez grande à l'écran, dans la fenêtre d'où l'on part : c'est à elle que va le clavier"""
        if context.window is None or not in_comp(context.scene) or context.mode == "EDIT_TEXT" or _ouverte:
            return False
        vue = voisine(context, "VIEW_3D")
        return vue is not None and vue["window"] == context.window and vue["region"].width >= T().px(280)

    def invoke(self, context, event):
        vue = voisine(context, "VIEW_3D")
        self.e, self.vue = Etat(context.scene), vue
        self.tenue = event.type == "SPACE"              # la barre d'espace qui l'ouvre ne doit rien écrire
        _ouverte.update(e=self.e, region=vue["region"].as_pointer(), souris=None, cases=[])
        context.window_manager.modal_handler_add(self)
        vue["area"].tag_redraw()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        try:
            r = self.suit(context, event)
        except Exception:
            self.ferme()
            raise
        if r != {"RUNNING_MODAL"}:
            self.ferme()
        else:
            self.vue["area"].tag_redraw()
        return r

    def suit(self, context, event):
        e, k, v = self.e, event.type, event.value
        R = self.vue["region"]
        x, y = event.mouse_x - R.x, event.mouse_y - R.y
        if k == "SPACE" and self.tenue:
            self.tenue = v != "RELEASE"
            return {"RUNNING_MODAL"}
        if k == "MOUSEMOVE":
            i = self.sous(x, y)
            if isinstance(i, int) and (x, y) != _ouverte["souris"]:
                e.k = i
            _ouverte["souris"] = x, y
            return {"RUNNING_MODAL"}
        if k in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN"}:
            d = {"WHEELUPMOUSE": -1, "WHEELDOWNMOUSE": 1}.get(k) or (1 if event.mouse_y > event.mouse_prev_y else -1 if event.mouse_y < event.mouse_prev_y else 0)
            e.haut = min(max(0, e.haut + d), max(0, len(e.R) - LIGNES))
            e.k = min(max(e.k, e.haut), max(e.haut, min(len(e.R), e.haut + LIGNES) - 1))
            return {"RUNNING_MODAL"}
        if v != "PRESS":
            return {"RUNNING_MODAL"}
        cmd = event.oskey if CMD == "oskey" else event.ctrl
        if k == "ESC":
            if e.tape:                                  # une fois pour effacer, une fois pour fermer
                e.tape = ""
                e.cherche()
                return {"RUNNING_MODAL"}
            return {"CANCELLED"}
        if k in {"LEFTMOUSE", "RIGHTMOUSE"}:
            i = self.sous(x, y)
            if i is None:
                return {"CANCELLED"}
            if isinstance(i, str) and i.startswith("genre"):
                e.genre = int(i[5:])
                e.cherche()
            elif isinstance(i, int):
                e.k = i
                return self.joue(context, event.shift)
        elif k in {"RET", "NUMPAD_ENTER"}:
            return self.joue(context, event.shift)
        elif k in {"DOWN_ARROW", "UP_ARROW"}:
            e.bouge(1 if k == "DOWN_ARROW" else -1)
        elif k in {"PAGE_DOWN", "PAGE_UP"}:
            e.k = min(max(0, e.k + (LIGNES if k == "PAGE_DOWN" else -LIGNES)), max(0, len(e.R) - 1))
            e.bouge(0)
        elif k == "TAB":
            e.genre = (e.genre + (-1 if event.shift else 1)) % len(GENRES)
            e.cherche()
        elif k == "BACK_SPACE":
            e.tape = "" if cmd else e.tape.rstrip().rpartition(" ")[0] if event.alt else e.tape[:-1]
            e.cherche()
        elif k == "V" and cmd:
            e.tape = (e.tape + " ".join(context.window_manager.clipboard.split()))[:80]
            e.cherche()
        elif event.unicode and event.unicode.isprintable() and not cmd and len(e.tape) < 80:
            e.tape += event.unicode
            e.cherche()
        return {"RUNNING_MODAL"}

    @staticmethod
    def sous(x, y):
        """Ce qui est sous la souris : numéro de ligne, « genre3 », « fond », ou None hors de la console"""
        return next((q for q, x0, y0, x1, y1 in reversed(_ouverte.get("cases", ())) if x0 <= x < x1 and y0 <= y < y1), None)

    def joue(self, context, reste):
        """Lance la ligne choisie. Maj : la console reste ouverte, pour enchaîner"""
        e = self.e
        if not e.R:
            return {"RUNNING_MODAL"}
        k, nom, genre, _autres, c = e.L[e.R[e.k]]
        if genre == "CALQUE":
            o = context.scene.objects.get(c)
            if o:
                T().pick(context, [o])
                T().redraw()
        else:
            if genre == "EFFET" and not context.selected_objects:
                e.dit = "Choisir d'abord un calque : l'effet se pose dessus"
                return {"RUNNING_MODAL"}
            finder.run(context, c)
            e.note(k)
        if reste:
            e.dit, e.tape = nom, ""
            e.cherche()
            return {"RUNNING_MODAL"}
        return {"FINISHED"}

    def ferme(self):
        _ouverte.clear()
        try:
            self.vue["area"].tag_redraw()
        except ReferenceError:                          # la zone s'est fermée entre-temps
            pass

    def cancel(self, context):
        self.ferme()


# ---------------------------------------------------------------- à l'écran
def _dessine(c, r):
    e, px = _ouverte["e"], T().px
    w = min(px(620), r.width - px(24))
    tete, onglets, ligne, pied, m = px(54), px(34), px(33), px(30), px(12)
    n = min(LIGNES, max(2, (r.height - tete - onglets - pied - px(40)) // ligne))
    h = tete + onglets + ligne * n + pied
    x0, y1 = (r.width - w) // 2, min(r.height - px(12), r.height // 2 + h // 2 + px(20))
    x1, y0 = x0 + w, y1 - h
    p, cases = Pen(), [("fond", x0, y0, x1, y1)]
    for i in range(6, 0, -1):                           # l'ombre
        p.rect(x0 - px(i * 2), y0 - px(i * 2 + 5), x1 + px(i * 2), y1 + px(i * 2 - 5), (0, 0, 0, .06), px(14 + i * 2))
    p.rect(x0, y0, x1, y1, rgb(BG), px(12), rgb("FFFFFF", .11), 1)
    ym = y1 - tete / 2
    p.line([(x0 + px(28) + px(4), ym - px(3)), (x0 + px(28) + px(9), ym - px(8))], rgb(DIM), px(1.6) or 1)       # la loupe
    p.dot(x0 + px(26), ym + px(2), px(6.5), rgb(BG, 0), rgb(DIM), max(1, px(1.6)))
    p.rect(x0, y1 - tete, x1, y1 - tete + 1, rgb("FFFFFF", .07))
    p.rect(x0, y0 + pied, x1, y0 + pied + 1, rgb("FFFFFF", .07))
    mots = []                                           # (x, y, texte, taille, couleur, à droite) : écrits après les formes
    x = x0 + m
    for i, (_k, nom, teinte) in enumerate(GENRES):
        lw = width(nom, px(11)) + px(18)
        yb = y1 - tete - onglets
        if x + lw > x1 - m:
            break
        if i == e.genre:
            p.rect(x, yb + px(6), x + lw, yb + onglets - px(6), rgb(teinte, .22), px(11))
        mots.append((x + px(9), yb + px(13), nom, px(11), encre(TEXT if i == e.genre else DIM), False))
        cases.append((f"genre{i}", x, yb, x + lw, yb + onglets))
        x += lw + px(2)
    e.haut = max(min(e.haut, e.k), e.k - n + 1)
    for j, i in enumerate(e.R[e.haut:e.haut + n]):
        cle_, nom, genre, _autres, _c = e.L[i]
        yh = y1 - tete - onglets - ligne * j
        yb, ici = yh - ligne, e.haut + j == e.k
        if ici:
            p.rect(x0 + px(6), yb + 1, x1 - px(6), yh - 1, rgb(ACCENT, .92), px(7))
        p.rect(x0 + px(18), yb + ligne / 2 - px(4), x0 + px(26), yb + ligne / 2 + px(4), rgb("FFFFFF") if ici else rgb(TEINTE[genre]), px(2.5))
        droite = NOM[genre]
        mots.append((x1 - px(18), yb + px(11), droite, px(10.5), encre("FFFFFF", .75) if ici else encre(FAINT), True))
        lib = x1 - px(18) - width(droite, px(10.5)) - px(12)
        touche = e.touches.get(cle_)
        if touche:
            lt = width(touche, px(10)) + px(12)
            p.rect(lib - lt, yb + px(8), lib, yh - px(8), rgb("FFFFFF", .18) if ici else rgb(PANEL3), px(4))
            mots.append((lib - px(6), yb + px(12), touche, px(10), encre(TEXT if ici else DIM), True))
            lib -= lt + px(10)
        mots.append((x0 + px(38), yb + px(11), fit(nom, px(13), lib - x0 - px(44)), px(13), encre("FFFFFF") if ici else encre(TEXT), False))
        cases.append((e.haut + j, x0, yb, x1, yh))
    if len(e.R) > n:                                    # où l'on est dans la liste
        haut, bas = y1 - tete - onglets, y0 + pied
        g = (haut - bas) * n / len(e.R)
        t = haut - (haut - bas - g) * e.haut / max(1, len(e.R) - n)
        p.rect(x1 - px(4), t - g, x1 - px(2), t, rgb("FFFFFF", .25), px(1))
    vu = fit(e.tape[::-1], px(17), w - px(220))[::-1] if width(e.tape, px(17)) > w - px(220) else e.tape          # trop long : on voit la fin, là où l'on écrit
    xt = x0 + px(48)
    xc = xt + width(vu, px(17)) + (px(2) if vu else 0)
    p.rect(xc, ym - px(10), xc + max(1, px(1.5)), ym + px(11), rgb(ACCENT))
    p.flush()
    text(*((xt, ym - px(6), vu, px(17), encre(TEXT)) if vu else (xt + px(6), ym - px(6), "Effet, calque, commande…", px(17), encre(FAINT))))
    o = c.view_layer.objects.active
    if o and o.select_get():
        text(x1 - px(18), ym - px(4), "sur " + fit(o.name, px(11), px(130)), px(11), encre(DIM), right=True)
    for x, y, t, taille, col, d in mots:
        text(x, y, t, taille, col, right=d)
    if not e.R:
        text((x0 + x1) / 2, (y0 + y1) / 2 - px(24), "Rien à ce nom", px(13), encre(DIM), center=True)
    text(x0 + px(18), y0 + px(10), fit(e.dit or "Entrée : lancer   ·   Maj+Entrée : enchaîner   ·   Tab : catégorie", px(10.5), w - px(120)), px(10.5), encre(TEXT if e.dit else FAINT))
    text(x1 - px(18), y0 + px(10), str(len(e.R)), px(10.5), encre(FAINT), right=True)
    _ouverte["cases"] = cases


def _draw():
    c = bpy.context
    if not _ouverte or c.region.as_pointer() != _ouverte["region"]:
        return
    try:
        _dessine(c, c.region)
    except Exception:                                   # une erreur de dessin se dit une fois, et ne casse pas la vue
        t = traceback.format_exc()
        if t not in _dit:
            _dit.add(t)
            print(t)


def register():
    global _poignee
    bpy.utils.register_class(AK_OT_console)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _ouverte.clear()
    bpy.utils.unregister_class(AK_OT_console)
