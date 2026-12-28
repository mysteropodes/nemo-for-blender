"""L'atelier de brosse : le volet « Brosses » quand on en modifie une. Une feuille pour essayer, des pages de réglages, et des dessins dont on tire les poignées.
Ce qu'on a tracé sur la feuille se refait à chaque réglage : on voit tout de suite ce qu'il change."""
import math
import random
import time
import bpy
import numpy as np
from bpy.props import StringProperty
from . import anim2d, brosse_trait as bt, brosses, brosses_encre as encre, brosses_images, couleurs_dessin, peek, vitrine
from .gfx import Pen, arc, clip, text
from .project import room
from .style import ACCENT, DIM, FAINT, PANEL3, TEXT, rgb

PAGES = (("TRAIT", "Type", "Une ligne, des poils, des points ou un aplat", "GREASEPENCIL"), ("BOUTS", "Bouts", "Comment le trait commence et finit", "SHARPCURVE"), ("PLUME", "Bec", "Une plume ronde ou plate, et son angle", "CON_ROTLIKE"),
         ("GESTE", "Pression", "Ce que font le stylet et la vitesse de la main", "STYLUS_PRESSURE"), ("MATIERE", "Texture", "Une image sur le trait, et ses irrégularités", "RNDCURVE"), ("COULEUR", "Couleur", "La couleur, et ses variations d'un trait à l'autre", "COLOR"))
KEYS = {"BOUTS": ("debut", "fin"), "PLUME": ("plat", "angle"), "GESTE": ("pression", "reponse", "voile", "vitesse"), "MATIERE": ("taille_var", "opacite_var", "ecart", "grain"), "COULEUR": ("teinte", "valeur")}
MORE = {"HAIRS": ("poils", "seche"), "DOTS": ("espace", "disperse")}
PAD, GRAPH, LAST = 132, 96, 14                          # hauteur de la feuille et du dessin à poignées, en points ; essais gardés sur la feuille
ici = {"edit": False, "traits": [], "cours": None}      # un essai : (points, pression, heures, tirage), en points d'interface depuis le haut à gauche


def page():
    return bpy.context.window_manager.ak_brosse_page


def ink():
    """La couleur du pinceau, et celle du papier : clair si elle est foncée"""
    b = brosses._brush()
    c = couleurs_dessin.read(bpy.context, "FILL") if brosses.held().sorte == "FILL" else tuple(b.color)[:3] if b else (.92, .91, .9)
    return c, rgb("ECE9E3" if .3 * c[0] + .59 * c[1] + .11 * c[2] < .34 else "131215")


class Atelier(vitrine.Vitrine):
    panel, head = "AK_PT_brosses_volet", 28

    # ------------------------------------------------------------ le volet
    def draw(self, l, context):
        b, wm, u, k = brosses.held(), context.window_manager, context.preferences.system.ui_scale, context.region.as_pointer()
        r = l.row(align=True)
        q = r.operator("nemo_kit.brosse_range", text="", icon="BACK")
        q.do = "CLOSE"
        mine = brosses.mine(b.nom)
        if mine:
            q = r.operator("nemo_kit.brosse_range", text=b.nom, translate=False)
            q.do, q.name = "RENAME", b.nom
        else:
            c = r.row()
            c.alignment = "CENTER"
            c.label(text=b.nom)
        r.menu("AK_MT_brosse", text="", icon="THREE_DOTS")
        room(l, PAD * u)
        brush = brosses._brush()
        r = l.row(align=True)
        if brush:
            r.prop(b, "taille", text="Taille", slider=True)
            r.prop(b, "force", slider=True)
        else:
            r.label(text="Taille et opacité : choisir un calque de dessin", icon="INFO")
        l.grid_flow(row_major=True, columns=3, even_columns=True, align=True).prop(wm, "ak_brosse_page", expand=True)
        graph = page() in GRAPHS and b.sorte != "FILL"
        self.need[k] = graph
        if graph:
            room(l, GRAPH * u)
        self.settings(l, b, brush)
        l.separator(factor=.5)
        self.foot(l, context, b, mine)

    def settings(self, l, b, brush):
        c = l.column(align=True)
        if page() == "TRAIT":
            c.row(align=True).prop(b, "sorte", expand=True)
            c.separator()
            if b.sorte == "FILL":
                c.label(text="Dessiner le contour : il se remplit au relâcher")
        elif b.sorte == "FILL" and page() != "COULEUR":
            c.label(text="Un aplat n'a pas de trait à régler")
            return
        if page() == "COULEUR" and brush:
            c.prop(*((bpy.context.window_manager, "ak_peint_fond") if b.sorte == "FILL" else (brush, "color")), text="")
            c.separator()
        if page() == "MATIERE":
            brosses_images.reglages(c, b)
        for n in MORE.get(b.sorte, ()) if page() == "TRAIT" else KEYS.get(page(), ()):
            c.prop(b, n, slider=n != "poils")

    def foot(self, l, context, b, mine):
        if brosses.changed():
            r = l.row(align=True)
            if mine:
                r.operator("nemo_kit.brosse_range", text="Enregistrer", icon="CHECKMARK").do = "WRITE"
            else:
                r.operator("nemo_kit.brosse", text="Garder comme nouvelle brosse…", icon="ADD").do = "SAVE"
            r.operator("nemo_kit.brosse", text="", icon="LOOP_BACK").do = "BACK"
        if anim2d.drawn(context.object):
            l.operator("nemo_kit.brosse", text="Donner aux traits choisis").do = "GIVE"

    # ------------------------------------------------------------ le dessin
    def frames(self, r):
        """(la feuille, le dessin à poignées ou None), en pixels du volet"""
        k = r.as_pointer()
        q = peek.panel(r, self.panel) if k in self.need else None
        if q is None or q[6]:
            return None
        u = bpy.context.preferences.system.ui_scale
        x0, x1, top = q[1] + 9 * u, q[3] - 9 * u, q[5] - self.head * u
        low = top - (PAD + 5 + 25 + 45) * u
        return (x0, top - PAD * u, x1, top), (x0, low - GRAPH * u, x1, low) if self.need[k] else None

    def paint(self, r):
        k = r.as_pointer()
        self.zones[k] = []
        F = self.frames(r)
        if F is None:
            return
        u = bpy.context.preferences.system.ui_scale
        self.zones[k].append((*F[0], "PAD", ""))
        self.sheet(k, F[0], u)
        if F[1]:
            self.graph(k, F[1], u)

    def sheet(self, k, box, u):
        x0, y0, x1, y1 = box
        (color, paper), v, p = ink(), brosses.values(), Pen()
        p.rect(*box, paper, 6 * u)
        p.flush()
        r = min(max(brosses.held().taille / 2, 1.5), PAD * .2) if brosses._brush() else 10
        with clip(*box):
            if not ici["traits"] and ici["cours"] is None:
                encre.draw(encre.sample(v, x1 - x0, y1 - y0, r * u, color), x0, y0)
            for n, t in enumerate(ici["traits"]):
                encre.draw(encre.batch(("T", t[3], len(t[0]), tuple(v.values()), round(r, 2), u, color), lambda t=t: worked(t, v, r, u), color, v, t[3]), x0, y1)
            if ici["cours"]:
                encre.draw(encre.batch(None, lambda: worked(ici["cours"], v, r, u), color, v, ici["cours"][3]), x0, y1)
        dim = (*((0, 0, 0) if paper[0] > .5 else (1, 1, 1)), .45)
        if ici["traits"]:
            a, b = x1 - 12 * u, y1 - 12 * u
            p.line([(a - 3.5 * u, b - 3.5 * u), (a + 3.5 * u, b + 3.5 * u)], dim, 1.4 * u)
            p.line([(a - 3.5 * u, b + 3.5 * u), (a + 3.5 * u, b - 3.5 * u)], dim, 1.4 * u)
            p.flush()
            self.zones[k].append((a - 11 * u, b - 11 * u, x1, y1, "CLEAR", ""))
        elif ici["cours"] is None:
            text(x0 + 8 * u, y0 + 7 * u, "Dessiner ici pour essayer", 9.5 * u, dim)

    def graph(self, k, box, u):
        g, p, over = GRAPHS[page()], Pen(), vitrine.over
        p.rect(*box, rgb(PANEL3), 6 * u)
        g.show(p, box, u, brosses.values())
        for name, (x, y) in g.grips(box, u, brosses.values()).items():
            on = (over["region"], over["what"], over["key"]) == (k, "GRIP", name)
            p.dot(x, y, (6 if on else 5) * u, rgb("FFFFFF"), rgb(ACCENT), 1.8 * u)
            self.zones[k].append((x - 11 * u, y - 11 * u, x + 11 * u, y + 11 * u, "GRIP", name))
        p.flush()
        g.words(box, u)

    def click(self, _op, _context, what, key, menu):
        if menu and what == "PAD" or what == "CLEAR":
            ici["traits"].clear()
            vitrine.redraw()
        elif what == "PAD":
            bpy.ops.nemo_kit.brosse_essai("INVOKE_DEFAULT")
        elif what == "GRIP" and not menu:
            bpy.ops.nemo_kit.brosse_poignee("INVOKE_DEFAULT", name=key)
        return {"CANCELLED"}


def worked(t, v, r, u):
    """Un essai avec les réglages du moment → (traits, aplat ?), y vers le haut depuis le haut de la feuille"""
    P, F, T, seed = (np.array(q, float) for q in t)
    if v["sorte"] == "FILL" and len(P) < 3:
        return [], False
    P = bt.calme(P)                                     # comme le vrai trait
    L = bt.habille(P, F, bt.vitesses(P, T, r), r, 1, v, int(seed))
    return [(np.c_[Q[:, 0], -Q[:, 1]] * u, R * u, A) for Q, R, A in L], v["sorte"] == "FILL"


# ---------------------------------------------------------------- les dessins à poignées
class Bouts:
    # la silhouette du trait, d'un bout à l'autre
    def band(self, box, u):
        return box[0] + 14 * u, box[2] - 14 * u, (box[1] + box[3]) / 2, (box[3] - box[1]) * .26

    def grips(self, box, u, v):
        a, b, y, h = self.band(box, u)
        return {"debut": (a + (b - a) * v["debut"] / 100, y + h), "fin": (b - (b - a) * v["fin"] / 100, y + h)}

    def show(self, p, box, u, v):
        a, b, y, h = self.band(box, u)
        d = np.linspace(0, 1, 70)
        R = bt.pointes(d, v["debut"], v["fin"], 1 / bt.POINTE) * h
        P = np.c_[a + (b - a) * d, d * 0 + y]
        p.flush()
        encre.draw(encre.batch(("B", v["debut"], v["fin"], *map(round, box)), lambda: ([(P - P[0], R, d * 0 + 1)], False), rgb(DIM)), *P[0])
        for x, _y in self.grips(box, u, v).values():
            p.line([(x, y - h), (x, y + h)], rgb(ACCENT, .6), 1 * u)

    def words(self, box, u):
        text(box[0] + 8 * u, box[1] + 6 * u, "Début", 9 * u, rgb(FAINT))
        text(box[2] - 8 * u, box[1] + 6 * u, "Fin", 9 * u, rgb(FAINT), right=True)

    def pull(self, name, x, y, box, u, v):
        a, b, _y, _h = self.band(box, u)
        t = min(1, max(0, (x - a) / (b - a)))
        return {name: round(100 * (t if name == "debut" else 1 - t))}


class Plume:
    # la plume vue de face : tirer le grand bout la tourne, le petit l'aplatit
    def grips(self, box, u, v):
        x, y, r, a = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, (box[3] - box[1]) * .38, math.radians(v["angle"])
        k = r * (1 - v["plat"] / 100)
        return {"angle": (x + r * math.cos(a), y + r * math.sin(a)), "plat": (x - k * math.sin(a), y + k * math.cos(a))}

    def show(self, p, box, u, v):
        x, y, r, a = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, (box[3] - box[1]) * .38, math.radians(v["angle"])
        p.line(arc(x, y, r, 0, 360, 40), rgb(FAINT, .7), 1 * u)
        k = max(r * (1 - v["plat"] / 100), 1.2 * u)
        E = [(x + r * math.cos(t) * math.cos(a) - k * math.sin(t) * math.sin(a), y + r * math.cos(t) * math.sin(a) + k * math.sin(t) * math.cos(a)) for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
        for q, s in zip(E, E[1:] + E[:1]):
            p.tri((x, y), q, s, rgb(DIM, .8))
        p.line(E, rgb(TEXT), 1.2 * u, True)

    def words(self, box, u):
        v = brosses.values()
        text(box[0] + 8 * u, box[1] + 6 * u, f"{v['angle']}°", 9 * u, rgb(FAINT))

    def pull(self, name, x, y, box, u, v):
        dx, dy, r = x - (box[0] + box[2]) / 2, y - (box[1] + box[3]) / 2, (box[3] - box[1]) * .38
        if name == "angle":
            return {"angle": round((math.degrees(math.atan2(dy, dx)) + 90) % 180 - 90)}
        a = math.radians(v["angle"])
        return {"plat": round(min(95, max(0, 100 * (1 - abs(-dx * math.sin(a) + dy * math.cos(a)) / r))))}


class Pression:
    # l'épaisseur selon la pression du stylet
    def rect(self, box, u):
        return box[0] + 14 * u, box[1] + 20 * u, box[2] - 14 * u, box[3] - 18 * u

    def at(self, t, v):
        return 1 - v["pression"] / 100 * (1 - bt.reponse(t, v["reponse"]))

    def grips(self, box, u, v):
        x0, y0, x1, y1 = self.rect(box, u)
        f = lambda t: (x0 + (x1 - x0) * t, y0 + (y1 - y0) * float(self.at(t, v)))
        return {"bas": f(0), **({"milieu": f(.5)} if v["pression"] else {})}

    def show(self, p, box, u, v):
        x0, y0, x1, y1 = self.rect(box, u)
        for t in (0, .5, 1):
            p.line([(x0, y0 + (y1 - y0) * t), (x1, y0 + (y1 - y0) * t)], rgb(FAINT, .35), 1 * u)
        t = np.linspace(0, 1, 40)
        p.line(list(zip(x0 + (x1 - x0) * t, y0 + (y1 - y0) * self.at(t, v))), rgb(TEXT), 1.8 * u)

    def words(self, box, u):
        for s, right in (("Main légère", False), ("Main appuyée", True)):
            text(box[2] - 8 * u if right else box[0] + 8 * u, box[1] + 6 * u, s, 9 * u, rgb(FAINT), right=right)
        text(box[0] + 8 * u, box[3] - 11 * u, "Épaisseur", 9 * u, rgb(FAINT))

    def pull(self, name, x, y, box, u, v):
        _x0, y0, _x1, y1 = self.rect(box, u)
        h = min(1, max(0, (y - y0) / (y1 - y0)))
        if name == "bas":
            return {"pression": round(100 * (1 - h))}
        f = min(.999, max(.001, 1 - (1 - h) * 100 / max(v["pression"], 1)))
        return {"reponse": round(min(100, max(-100, -50 * math.log2(math.log(f) / math.log(.5)))))}


GRAPHS = {"BOUTS": Bouts(), "PLUME": Plume(), "GESTE": Pression()}
atelier = Atelier()


# ---------------------------------------------------------------- les gestes
class AK_OT_brosse_essai(bpy.types.Operator):
    "Dessiner sur la feuille pour essayer la brosse. Clic droit : effacer"
    bl_idname = "nemo_kit.brosse_essai"
    bl_label = "Essayer la brosse"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        F = atelier.frames(context.region)
        if F is None:
            return {"CANCELLED"}
        self.box, self.t0 = F[0], time.perf_counter()
        ici["cours"] = ([], [], [], random.getrandbits(30))
        self.add(context, event)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def add(self, context, event):
        u, (P, F, T, _s) = context.preferences.system.ui_scale, ici["cours"]
        q = ((event.mouse_region_x - self.box[0]) / u, (self.box[3] - event.mouse_region_y) / u)
        if not P or math.dist(P[-1], q) > .8:
            P.append(q)
            F.append(event.pressure if event.is_tablet else 1.0)
            T.append(time.perf_counter() - self.t0)

    def modal(self, context, event):
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            self.add(context, event)
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            ici["traits"] = [*ici["traits"], ici["cours"]][-LAST:]
            self.cancel(context)
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            self.cancel(context)
            return {"CANCELLED"}
        vitrine.redraw()
        return {"RUNNING_MODAL"}

    def cancel(self, _context):
        ici["cours"] = None
        vitrine.redraw()


class AK_OT_brosse_poignee(bpy.types.Operator):
    "Régler la brosse en tirant la poignée"
    bl_idname = "nemo_kit.brosse_poignee"
    bl_label = "Tirer un réglage de brosse"
    bl_options = {"INTERNAL"}
    name: StringProperty()

    def invoke(self, context, event):
        F, g = atelier.frames(context.region), GRAPHS.get(page())
        if F is None or F[1] is None or g is None:
            return {"CANCELLED"}
        self.box, self.g, self.was, u = F[1], g, brosses.values(), context.preferences.system.ui_scale
        x, y = g.grips(self.box, u, self.was)[self.name]
        self.off = x - event.mouse_region_x, y - event.mouse_region_y
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        b = brosses.held()
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            v = self.g.pull(self.name, event.mouse_region_x + self.off[0], event.mouse_region_y + self.off[1], self.box, context.preferences.system.ui_scale, brosses.values())
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            v = self.was
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return {"FINISHED"}
        else:
            return {"RUNNING_MODAL"}
        for k, x in v.items():
            setattr(b, k, x)
        vitrine.redraw()
        return {"RUNNING_MODAL"} if v is not self.was else {"CANCELLED"}


classes = (AK_OT_brosse_essai, AK_OT_brosse_poignee)
