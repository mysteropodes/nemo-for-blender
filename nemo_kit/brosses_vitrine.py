"""Le volet « Brosses » : toutes les brosses avec un vrai trait de chacune, dans leurs dossiers. Un clic prend la brosse, un clic sur celle qu'on tient ouvre l'atelier"""
import bpy
from bpy.props import EnumProperty, StringProperty
from . import brosse_trait as bt, brosses, brosses_atelier as at, brosses_encre as encre, brosses_ops, brosses_rayon as rayon, docking, vitrine
from .reperes import in_comp
from .style import TEXT, rgb
from .vitrine import ASPECT, ROOT, redraw

_on = {"key": ""}                                       # ce que montre le menu
LOOKS = [q for q in ASPECT if q[0] != "ANIM"]


def shown(wm):
    """[(titre, [brosses])]"""
    q, d = wm.ak_brosse_mot.strip().lower(), brosses.choix.all()
    if q:
        return [("", rayon.found(q))]
    if d["vue"] in {"FAV", "REC"}:
        return [("", [n for n in d[d["vue"].lower()] if rayon.exists(n)])]
    only = d["vue"][2:] if d["vue"][:2] == "D:" and d["vue"][2:] in {*rayon.dirs(), *rayon.families()} else None
    mine = [(ROOT, rayon.inside(""))] if rayon.inside("") or not rayon.dirs() and brosses.store() else []
    L = [*mine, *((k, rayon.inside(k)) for k in rayon.dirs()), *((k, q[1]) for k, q in rayon.families().items())]
    return [(k, [] if k in d["plies"] and k != only else list(K)) for k, K in L if only in (None, k)]


class Shelf(vitrine.Vitrine):
    panel, sizes = "AK_PT_brosses_volet", {"tile": 78, "ratio": 1.9, "row": 40, "wide": 3}

    def choice(self):
        return brosses.choix.all()

    def layers(self):
        return []

    def name(self, key):
        return key

    def current(self, key):
        return brosses.held().nom == key

    def hint(self, key):
        return "modifiée" if self.current(key) and brosses.changed() else ""

    def home(self, key):
        return "" if key in rayon.dirs() else rayon.home(key)

    def movable(self, key):
        return brosses.mine(key)

    def image(self, key, move):
        return vitrine.OWN

    def paint_own(self, L, u):
        every = {brosses.PLAIN: bt.DE_BASE, **brosses.every(), **({brosses.held().nom: brosses.values()} if brosses.changed() else {})}
        for key, (x0, y0, x1, y1), _ok, _on in L:
            encre.draw(encre.sample(every[key], x1 - x0, y1 - y0, (y1 - y0) * .13, rgb(TEXT)), x0, y0)

    def title(self, key):
        d = brosses.choix.all()["plies"]
        if key[:1] == rayon.HERE:
            name, K = rayon.families()[key]
            return name, key not in d, len(K)
        return ("Mes brosses" if key == ROOT else key), key not in d, len(rayon.inside("" if key == ROOT else key))

    def empty(self):
        wm = bpy.context.window_manager
        return "Aucune brosse de ce nom" if wm.ak_brosse_mot.strip() else "Les dernières brosses prises viendront ici" if self.choice()["vue"] == "REC" else "L'étoile d'une brosse la range ici"

    def tap(self, _op, _context, key, is_dir):
        if is_dir:
            brosses.choix.turn("plies", key)
        elif self.current(key) and key != brosses.PLAIN:
            bpy.ops.nemo_kit.brosse_range(do="EDIT", name=key)
        else:
            brosses_ops.use(key)

    def drop(self, _op, key, _is_dir, to):
        rayon.move(key, to)

    def click(self, _op, _context, what, key, menu):
        if menu:
            _on["key"] = key
            kit = key == ROOT or key[:1] == rayon.HERE
            bpy.ops.wm.call_menu(name="AK_MT_brosse" if what != "TITLE" else "AK_MT_brosses" if kit else "AK_MT_brosses_dir")
        elif what == "STAR":
            brosses.choix.turn("fav", key)
            redraw()
        else:
            self.hold(key, what == "TITLE")
        return {"CANCELLED"}


shelf = Shelf()


# ---------------------------------------------------------------- le volet
class AK_PT_brosses_volet(bpy.types.Panel):
    bl_label = "Brosses"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Brosses"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        l, wm, k = self.layout, context.window_manager, context.region.as_pointer()
        l.use_property_decorate = False
        if at.ici["edit"] and brosses.held().nom != brosses.PLAIN:
            shelf.need.pop(k, None)
            at.atelier.draw(l, context)
            return
        at.atelier.need.pop(k, None)
        d, brush = brosses.choix.all(), brosses._brush()
        r = l.row(align=True)
        r.operator("nemo_kit.brosse_range", text="Nouvelle brosse", icon="ADD").do = "NEW"
        r.menu("AK_MT_brosses", text="", icon="THREE_DOTS")
        if brush:
            r = l.row(align=True)
            r.prop(brosses.held(), "taille", text="Taille", slider=True)
            r.prop(brosses.held(), "force", slider=True)
        shelf.head = 103 if brush else 78
        r = l.row(align=True)
        r.prop(wm, "ak_brosse_mot", text="", icon="VIEWZOOM", placeholder="Rechercher une brosse")
        r.menu("AK_MT_brosses_aspect", text="", icon=next(q[3] for q in LOOKS if q[0] == d["aspect"]))
        r = l.row(align=True)
        r.active, v = not wm.ak_brosse_mot.strip(), d["vue"]
        for n, text, icon in (("FAV", "", "SOLO_ON"), ("REC", "", "RECOVER_LAST"), ("ALL", "Toutes", "NONE")):
            _do(r, "VIEW", n, text, icon, depress=v == n)
        here = v[:2] == "D:" and v[2:] in {*rayon.dirs(), *rayon.families()}
        r.menu("AK_MT_brosses_vue", text=shelf.title(v[2:])[0] if here else "Dossiers", translate=not here or v[2:3] == rayon.HERE)
        shelf.reserve(l, context, shown(wm))


# ---------------------------------------------------------------- les menus
def _do(l, do, name, text, icon, depress=False, **more):
    q = l.operator("nemo_kit.brosse_range", text=text, icon=icon, depress=depress)
    q.do, q.name = do, name
    for k, v in more.items():
        setattr(q, k, v)


def _share(l, do, name, text, icon):
    q = l.operator("nemo_kit.brosse_share", text=text, icon=icon)
    q.do, q.name = do, name


class AK_MT_brosses(bpy.types.Menu):
    bl_label = "Mes brosses"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        _do(l, "NEW", "", "Nouvelle brosse", "ADD")
        _do(l, "NEW_DIR", "", "Nouveau dossier…", "NEWFOLDER")
        l.separator()
        _share(l, "IN", "", "Importer…", "IMPORT")
        _share(l, "OUT", "", "Exporter mes brosses…", "EXPORT")


class AK_MT_brosse(bpy.types.Menu):
    bl_label = "Brosse"

    def draw(self, _context):
        l, k = self.layout, brosses.held().nom if at.ici["edit"] else _on["key"]
        l.operator_context = "INVOKE_DEFAULT"
        if not at.ici["edit"] and k != brosses.PLAIN:
            _do(l, "EDIT", k, "Modifier…", "OPTIONS")
        _do(l, "COPY", k, "Dupliquer", "DUPLICATE")
        _do(l, "STAR", k, "Enlever des favoris" if k in brosses.choix.all()["fav"] else "Ajouter aux favoris", "SOLO_ON")
        if k != brosses.PLAIN:
            _share(l, "OUT", k, "Exporter…", "EXPORT")
        if brosses.mine(k):
            l.separator()
            _do(l, "RENAME", k, "Renommer…", "GREASEPENCIL")
            l.menu("AK_MT_brosse_move", icon="FILE_FOLDER")
            _do(l, "DROP", k, "Supprimer…", "TRASH")


class AK_MT_brosses_dir(bpy.types.Menu):
    bl_label = "Dossier"

    def draw(self, _context):
        l, k = self.layout, _on["key"]
        l.operator_context = "INVOKE_DEFAULT"
        _do(l, "VIEW", "D:" + k, "Ne montrer que ce dossier", "HIDE_OFF")
        _do(l, "NAME_DIR", k, "Renommer…", "GREASEPENCIL")
        _share(l, "OUT", k, "Exporter…", "EXPORT")
        l.separator()
        _do(l, "DROP_DIR", k, "Supprimer le dossier", "TRASH")


class AK_MT_brosse_move(bpy.types.Menu):
    bl_label = "Ranger dans"

    def draw(self, _context):
        k = brosses.held().nom if at.ici["edit"] else _on["key"]
        for h in ("", *rayon.dirs()):
            r = self.layout.row()
            r.enabled = h != rayon.home(k)
            _do(r, "MOVE", k, h or "Mes brosses", "FILE_FOLDER" if h else "BOOKMARKS", to=h)


class AK_MT_brosses_vue(bpy.types.Menu):
    bl_label = "Dossiers"

    def draw(self, _context):
        l = self.layout
        for h in rayon.dirs():
            _do(l, "VIEW", "D:" + h, h, "FILE_FOLDER")
        if rayon.dirs():
            l.separator()
        for k, (name, _L) in rayon.families().items():
            _do(l, "VIEW", "D:" + k, name, "BRUSH_DATA")


class AK_MT_brosses_aspect(bpy.types.Menu):
    bl_label = "Afficher les brosses"

    def draw(self, context):
        self.layout.props_enum(context.window_manager, "ak_brosse_aspect")


classes = (*at.classes, AK_PT_brosses_volet, AK_MT_brosses_aspect, AK_MT_brosses, AK_MT_brosse, AK_MT_brosses_dir, AK_MT_brosse_move, AK_MT_brosses_vue)


def register():
    W = bpy.types.WindowManager
    W.ak_brosse_mot = StringProperty(name="Rechercher une brosse", options={"TEXTEDIT_UPDATE"}, update=lambda _w, _c: redraw())
    W.ak_brosse_aspect = EnumProperty(name="Afficher les brosses", items=[(k, n, {"VIGN": "Un trait de chacune, son nom dessous"}.get(k, "Une par ligne, son trait et son nom entier"), i, e) for e, (k, n, _d, i) in enumerate(LOOKS)],
                                      get=lambda _w: [q[0] for q in LOOKS].index(brosses.choix.all()["aspect"]), set=lambda _w, v: (brosses.choix.put("aspect", LOOKS[v][0]), redraw()) and None)
    W.ak_brosse_page = EnumProperty(name="Réglages", items=[(k, n, d, i, e) for e, (k, n, d, i) in enumerate(at.PAGES)], update=lambda _w, _c: redraw())
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    at.ici.update(edit=False, traits=[], cours=None)
    encre.forget()
    brosses.choix.forget()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("mot", "aspect", "page"):
        delattr(bpy.types.WindowManager, "ak_brosse_" + n)
