"""Le volet Assets du mode Edit : transitions, titres, habillages et mes modèles, à glisser sur un montage. La vue montre le résultat avant que la souris lâche"""
import math
import time
import bpy
from . import docking, edit_apercu as A, edit_catalogue as K, edit_depot, edit_faire as F, edit_mode as M, edit_range as er, edit_sous as S, modeles, vitrine
from .edit_plan import TRANS
from .gfx import Pen, text, width
from .reperes import in_comp
from .style import TEXT, rgb

RAYONS = [("T", "Transitions", lambda: [f"t:{k}" for k in TRANS if k != "coupe"], "Sur une coupe, ou sur le rond d'une flèche"),
          ("I", "Titres animés", lambda: [f"a:{k}" for k in K.TITRES], "Sur un montage : il se met au-dessus des images"),
          ("H", "Habillage", lambda: [f"a:{k}" for k in (*K.BANDEAUX, *K.FONDS, *K.AMBIANCES)], "Sur un montage : tout s'y règle ensuite"),
          ("M", "Mes modèles", lambda: [f"m:{d['id']}" for d in modeles.tous()], "Les compos gardées dans le volet Modèles")]
CLAIR, SOMBRE = "7E9BEF", "E7A15C"


def _rayon():
    return next(q for q in RAYONS if q[0] == bpy.context.window_manager.ak_edit_rayon)


# ---------------------------------------------------------------- les vignettes qu'on dessine

def _transition(p, k, b, t, u):
    """Un plan bleu laisse la place à un plan orange"""
    x0, y0, x1, y1 = b
    w, h, cx, cy, A_, B_ = x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2, rgb(CLAIR), rgb(SOMBRE)
    p.rect(*b, A_, 4 * u)
    if k == "fondu":
        p.rect(*b, rgb(SOMBRE, t), 4 * u)
    elif k == "volet":
        p.rect(x0, y0, x0 + w * t, y1, B_, 4 * u)
    elif k == "iris":
        r = t * math.hypot(w, h) / 2
        r = min(r, h / 2 - 1)
        p.dot(cx, cy, max(r, 1), B_)
    elif k == "lames":
        for i in range(6):
            p.rect(x0 + w * i / 6, y0, x0 + w * (i + t) / 6, y1, B_)
    elif k == "eventail":
        n = max(1, int(24 * t))
        P = [(cx + math.sin(i * math.pi / 12) * h * .48, cy + math.cos(i * math.pi / 12) * h * .48) for i in range(n + 1)]
        for a, c in zip(P, P[1:]):
            p.tri((cx, cy), a, c, B_)
    elif k == "paves":
        for i in range(8):
            for j in range(4):
                if (i * 7 + j * 5) % 11 / 11 < t:
                    p.rect(x0 + w * i / 8, y0 + h * j / 4, x0 + w * (i + 1) / 8, y0 + h * (j + 1) / 4, B_)
    else:
        p.rect(x0 + w * (1 - t), y0, x1, y1, B_, 4 * u)


def _titre(p, mots, k, b, t, u):
    x0, y0, x1, y1 = b
    w, h, d = x1 - x0, y1 - y0, {**K.TITRES, **K.BANDEAUX}[k]
    p.rect(*b, rgb("2A2F45"), 4 * u)
    s = max(8 * u, min(15 * u, h * d[4] * 1.9))
    n = d[1][:max(1, int(len(d[1]) * min(1, t * 1.6)))] if d[2] == "TYPE" else d[1]
    while width(n, s) > w - 10 * u and s > 5 * u:
        s -= u
    l = width(n, s)
    x = x0 + w * .12 if d[6] else (x0 + x1 - l) / 2
    y = max(y0 + 5 * u, min(y1 - s - 3 * u, (y0 + y1) / 2 + d[5][1] * h - s * .36)) + (0 if d[2] not in {"UP", "WAVE"} else (min(1, t * 2) - 1) * 8 * u)
    if d[3]:
        if d[3] in {"barre", "viseur"}:
            p.rect(x - 5 * u, y - 2 * u, x - 3 * u, y + s * .85, rgb(SOMBRE))
        else:
            p.rect(x - 5 * u, y - 3 * u, x + l + 5 * u, y + s * .95, rgb(SOMBRE if d[3] != "soustitre" else "101014"), 2 * u)
    mots.append((x, y, n, s, rgb("FFFFFF", min(1, .3 + t * 2))))


def _fond(p, k, b, u):
    p.rect(*b, rgb("28407F" if k in K.FONDS else CLAIR), 4 * u)
    x0, y0, x1, y1 = b
    if k == "degrade":
        for i in range(8):
            p.rect(x0, y0 + (y1 - y0) * i / 8, x1, y0 + (y1 - y0) * (i + 1) / 8, rgb("0A1024", .8 * (1 - i / 7)))
    elif k == "vignette":
        for i in range(5):
            p.rect(x0, y0, x1, y1, (0, 0, 0, 0), 4 * u, rgb("000000", .2), (i + 1) * 3 * u)
    elif k == "grain":
        for i in range(90):
            x, y = x0 + (i * 37 % 97) / 97 * (x1 - x0 - 2 * u), y0 + (i * 53 % 89) / 89 * (y1 - y0 - 2 * u)
            p.rect(x, y, x + 1.6 * u, y + 1.6 * u, rgb("FFFFFF" if i % 2 else "000000", .35))


class Assets(vitrine.Vitrine):
    panel, head, etoiles = "AK_PT_assets", 53, False

    def __init__(self):
        super().__init__()
        self.regle = {"aspect": "VIGN", "fav": ()}

    def choice(self):
        return self.regle

    def layers(self):
        return []

    def name(self, key):
        g, k = key.split(":", 1)
        return TRANS[k] if g == "t" else K.nom(k) if g == "a" else (modeles.fiche(k) or {"nom": ""})["nom"]

    def image(self, _key, _move):
        return vitrine.OWN

    def paint_own(self, L, u):
        p, mots = Pen(), []
        for key, b, _ok, on in L:
            (g, k), t = key.split(":", 1), (time.monotonic() % 1.6 / 1.2 if on else .55)
            if g == "t":
                _transition(p, k, b, min(1, t), u)
            elif g == "m":
                self.modele(p, mots, k, b, u)
            elif k in K.TITRES or k in K.BANDEAUX:
                _titre(p, mots, k, b, min(1, t) if on else 1, u)
            else:
                _fond(p, k, b, u)
        p.flush()
        for q in mots:
            text(*q)
        if any(q[3] for q in L):
            vitrine.play()

    def modele(self, p, mots, k, b, u):
        p.rect(*b, rgb("2F4FB5"), 4 * u)
        mots.append(((b[0] + b[2]) / 2 - 12 * u, (b[1] + b[3]) / 2 - 4 * u, "compo", 9 * u, rgb(TEXT)))

    def empty(self):
        return "Garde une compo dans le volet Modèles"

    def click(self, op, context, what, key, menu):
        if menu or what == "TITLE":
            return {"PASS_THROUGH"}
        if what == "STAR":
            return {"CANCELLED"}
        bpy.ops.nemo_kit.edit_tient("INVOKE_DEFAULT", key=key)
        return {"CANCELLED"}


shelf = Assets()


# ---------------------------------------------------------------- glisser
class AK_OT_edit_tient(bpy.types.Operator):
    "Glisser sur un montage : la vue montre le résultat avant de lâcher. Clic : le poser à la tête de lecture du montage ouvert"
    bl_idname = "nemo_kit.edit_tient"
    bl_label = "Tenir un asset"
    bl_options = {"INTERNAL"}
    key: bpy.props.StringProperty()

    def invoke(self, context, event):
        g, k = self.key.split(":", 1)
        self.x, self.y, self.bouge, self.genre = event.mouse_x, event.mouse_y, False, k if g == "t" else ""
        self.quoi = None if g == "t" else K.Asset(k) if g == "a" else modeles.apporte(context, k)
        self.g = {"k": "asset", "bouge": True, "nom": shelf.name(self.key), "son": False, "prise": 0, "dessus": k not in K.FONDS, "media": self.quoi if isinstance(self.quoi, bpy.types.Scene) else None,
                  "dur": er.duree(self.quoi) if isinstance(self.quoi, bpy.types.Scene) else K.DUREE, "x": 0, "y": 0}
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def vise(self, context, event):
        """Où tomberait-il ? La vue le montre"""
        q, g = edit_depot.zone(context, event), self.g
        M.E["geste"] = g
        p = er.mesure()
        g["vers"] = v = None if q is None else S.vise_effet(p, *q, True) if self.genre else S.vise(p, *q, g)
        g["pousse"] = event.ctrl or event.oskey
        context.window.cursor_modal_set("CROSSHAIR" if v else "HAND" if q is None else "STOP")
        if v is None:
            A.retire()
        elif self.genre:
            A.transition(v, self.genre)
        else:
            A.media(self.quoi, v)
        M.redessine()
        return v

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            self.bouge = self.bouge or max(abs(event.mouse_x - self.x), abs(event.mouse_y - self.y)) > 4 * M.u()
            if self.bouge:
                self.vise(context, event)
            return {"RUNNING_MODAL"}
        fini = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not fini and not (event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"):
            return {"RUNNING_MODAL"}
        v = self.vise(context, event) if fini and self.bouge else self.ici() if fini else None
        self.cancel(context)
        if v and self.genre:
            F.transition(v, self.genre)
            F.fini("Transition")
        elif v and F.poser(self.quoi, v, self.g.get("pousse")):
            F.fini("Poser un asset")
        return {"FINISHED"}

    def ici(self):
        """Un simple clic : sur la flèche ou le plan choisi, ou à la tête de lecture"""
        q = M.sel[0] if len(M.sel) == 1 else ("",)
        if self.genre:
            if q[0] == "clip":
                return {"m": q[1], "coupe": q[2]}
            if q[0][:1] == "l":
                return {"lien": q[0]}
            F.dis("Choisis une flèche ou un plan, ou glisse la transition dessus.")
            return None
        i = M.vue.ouvert or (q[0] if q[0][:1] == "e" else None)
        t = M.tete(i) if i else None
        if t is None:
            F.dis("Glisse-le sur un montage.")
            return None
        return {"m": i, "rang": 0, "s": t, "d": self.g["dur"], "neuve": True}

    def cancel(self, context):
        A.retire()
        M.E["geste"] = M.E["trait"] = None
        context.window.cursor_modal_restore()
        M.redessine()


# ---------------------------------------------------------------- le volet
class AK_PT_assets(bpy.types.Panel):
    bl_label = "Assets"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Assets"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene) and M.on(context)

    def draw(self, context):
        l, q = self.layout, _rayon()
        g = l.column(align=True)
        for i in (0, 2):                                # à quatre de front, les noms seraient coupés
            r = g.row(align=True)
            for k, _n, _f, _d in RAYONS[i:i + 2]:
                r.prop_enum(context.window_manager, "ak_edit_rayon", k)
        r = l.row()
        r.active = False
        r.label(text=q[3])
        shelf.reserve(l, context, [("", q[2]())])


CLS = (AK_OT_edit_tient, AK_PT_assets)


def register():
    bpy.types.WindowManager.ak_edit_rayon = bpy.props.EnumProperty(items=[(k, n, d) for k, n, _f, d in RAYONS], options={"SKIP_SAVE"})
    for c in CLS:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLS):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_edit_rayon
