"""Le volet « Préréglages » : les miens dans leurs dossiers, puis ceux qui sont livrés, chacun avec sa petite animation.
Un clic pose le préréglage, glisser le range dans un dossier, le clic droit donne le reste."""
import json
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from . import docking, panes, presets, presets_rayon as rayon, vitrine, vitrine_images as images
from .reperes import in_comp
from .vitrine import ASPECT, ROOT, redraw

_on, _ours, _dates = {"key": ""}, {}, {}                # ce que montre le menu ; l'image au repos des livrés ; la date des vignettes déjà lues


def shown(wm):
    """[(titre, [préréglages])]"""
    q, d = wm.ak_pre_search.strip().lower(), rayon.choix.all()
    if q:
        return [("", rayon.found(q))]
    if d["vue"] in {"FAV", "REC"}:
        return [("", [k for k in d[d["vue"].lower()] if rayon.exists(k)])]
    only = d["vue"][2:] if d["vue"][:2] == "D:" and (d["vue"][2:] in rayon.dirs() or d["vue"][2:] in rayon.ours()) else None
    shut = lambda k: k in d["plies"] and k != only
    out = [] if only else [(ROOT, [] if shut(ROOT) else [k for k in rayon.mine() if "/" not in k])]
    for h in rayon.dirs():
        up = h.split("/")
        if (only is None or h == only or h.startswith(only + "/")) and not any(shut("/".join(up[:n])) for n in range(1, len(up))):
            out.append((h, [] if shut(h) else [k for k in rayon.mine() if rayon.split(k)[0] == h]))
    return out + [(g, [] if shut(g) else list(D)) for g, (_n, D) in rayon.ours().items() if only in (None, g)]


def rest_of(key):
    """L'image à montrer quand rien ne bouge"""
    if key[:1] != rayon.HERE:
        return rayon.meta(key).get("repos", 0)
    if not _ours:
        try:
            with open(os.path.join(images.HERE, "prereglages.json"), encoding="utf-8") as f:
                _ours.update(json.load(f))
        except (OSError, ValueError):
            _ours[""] = 0
    return _ours.get(key)


class Shelf(vitrine.Vitrine):
    panel, head = "AK_PT_prereglages", 78

    def choice(self):
        return rayon.choix.all()

    def layers(self):
        return [o for o in bpy.context.selected_objects if o.get("ak_calque")]

    def name(self, key):
        return rayon.title(key)

    def hint(self, key):
        return "" if key[:1] == rayon.HERE else rayon.KINDS.get(rayon.meta(key).get("genre"), "")

    def able(self, key, objs):
        return not objs or not key.startswith(rayon.TEXT) or any(o.type == "FONT" for o in objs)

    def image(self, key, move):
        n = rest_of(key)
        if n is None:
            return None
        p = f"prereglages/{key[1:].replace('/', '_')}.webp" if key[:1] == rayon.HERE else presets.path(key, ".webp")
        if key[:1] != rayon.HERE:
            try:
                at = os.stat(p).st_mtime_ns
            except OSError:
                return None
            if _dates.setdefault(p, at) != at:          # refaite depuis, ou un autre préréglage du même nom
                _dates[p] = at
                images.lost(p)
        tex = images.moving(p)
        return (tex, images.place(key, images.frame(key, True) if move else n)) if tex else None

    def blank(self, p, words, key, x, y, u, c):
        """À la place d'une image : une clé pour une animation, des feuilles pour des calques, un cadre pour une compo"""
        kind = rayon.meta(key).get("genre", "ANIM") if key[:1] != rayon.HERE else "ANIM"
        if kind == "CALQUES":
            for d in (-5, 0, 5):
                p.line([(x - 12 * u, y + d * u), (x, y + (d + 5) * u), (x + 12 * u, y + d * u), (x, y + (d - 5) * u)], c, 1.2 * u, True)
        elif kind == "COMPO":
            p.rect(x - 14 * u, y - 8 * u, x + 14 * u, y + 8 * u, (0, 0, 0, 0), 2 * u, c, 1.4 * u)
        else:
            for d in (-11, 11):
                p.line([(x + d * u - 5 * u, y), (x + d * u, y + 5 * u), (x + d * u + 5 * u, y), (x + d * u, y - 5 * u)], c, 1.4 * u, True)
            p.line([(x - 6 * u, y), (x + 6 * u, y)], c, 1.4 * u)

    def title(self, key):
        d = rayon.choix.all()["plies"]
        if key[:1] == rayon.HERE:
            return rayon.ours()[key][0], key not in d, len(rayon.ours()[key][1])
        L = [k for k in rayon.mine() if "/" not in k] if key == ROOT else [k for k in rayon.mine() if k.startswith(key + "/")]
        return ("Mes préréglages" if key == ROOT else key.replace("/", " / ")), key not in d, len(L)

    def empty(self):
        wm = bpy.context.window_manager
        return "Aucun préréglage de ce nom" if wm.ak_pre_search.strip() else "Les derniers préréglages posés viendront ici" if self.choice()["vue"] == "REC" else "L'étoile d'une vignette la range ici"

    def home(self, key):
        return rayon.split(key)[0]

    def movable(self, key):
        return key[:1] != rayon.HERE

    def posable(self, _key, is_dir):
        return not is_dir

    def partout(self, key):
        return key[:1] != rayon.HERE and rayon.meta(key).get("genre") in {"CALQUES", "COMPO"}

    def tap(self, op, context, key, is_dir):
        if is_dir:
            rayon.choix.turn("plies", key)
        else:
            bpy.ops.nemo_kit.preset_apply("EXEC_DEFAULT", True, name=key)

    def drop(self, op, key, is_dir, to):
        try:
            if not is_dir:
                rayon.move(key, to)
            elif not rayon.move_dir(key, (to + "/" if to else "") + rayon.split(key)[1]):
                op.report({"INFO"}, "Ce dossier ne peut pas aller là")
        except OSError as e:
            op.report({"ERROR"}, e.strerror or str(e))

    def click(self, op, context, what, key, menu):
        """Son propre annuler : un clic qui range ou qui déplie n'en laisse pas"""
        ours = key[:1] == rayon.HERE
        if menu:
            _on["key"] = "" if key == ROOT else key
            bpy.ops.wm.call_menu(name="AK_MT_presets" if key == ROOT or ours and what == "TITLE" else "AK_MT_preset_dir" if what == "TITLE" else "AK_MT_preset_item")
        elif what == "STAR":
            rayon.choix.turn("fav", key)
            redraw()
        elif what == "TITLE" and (ours or key == ROOT):
            rayon.choix.turn("plies", key)
            redraw()
        else:
            self.hold(key, what == "TITLE")
        return {"CANCELLED"}


shelf = Shelf()


# ---------------------------------------------------------------- le volet
class AK_PT_prereglages(bpy.types.Panel):
    bl_label = "Préréglages"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Préréglages"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        l, wm, d = self.layout, context.window_manager, rayon.choix.all()
        r = l.row(align=True)
        r.operator("nemo_kit.preset_save", text="Enregistrer la sélection…", icon="ADD")
        r.menu("AK_MT_presets", text="", icon="THREE_DOTS")
        r = l.row(align=True)
        r.prop(wm, "ak_pre_search", text="", icon="VIEWZOOM", placeholder="Rechercher un préréglage")
        r.menu("AK_MT_preset_aspect", text="", icon=next(i for k, _n, _d, i in ASPECT if k == d["aspect"]))
        r = l.row(align=True)
        r.active, v = not wm.ak_pre_search.strip(), d["vue"]
        for k, text, icon in (("FAV", "", "SOLO_ON"), ("REC", "", "RECOVER_LAST"), ("ALL", "Tous", "NONE")):
            q = r.operator("nemo_kit.preset_do", text=text, icon=icon, depress=v == k)
            q.do, q.name = "VIEW", k
        r.menu("AK_MT_preset_dirs", text=shelf.title(v[2:])[0] if v[:2] == "D:" and v[2:] in {*rayon.dirs(), *rayon.ours()} else "Dossiers", translate=False)
        shelf.reserve(l, context, shown(wm))
        l.prop(wm, "ak_pre_step")


class AK_OT_preset_find(bpy.types.Operator):
    "Chercher ce mot dans les préréglages"
    bl_idname = "nemo_kit.preset_find"
    bl_label = "Chercher dans les préréglages"
    bl_options = {"INTERNAL"}
    word: StringProperty()

    def execute(self, context):
        context.window_manager.ak_pre_search = self.word
        panes.show(context, "Préréglages", "R")
        return {"FINISHED"}


# ---------------------------------------------------------------- les menus
def _do(l, do, name, text, icon, **more):
    q = l.operator("nemo_kit.preset_do", text=text, icon=icon)
    q.do, q.name = do, name
    for k, v in more.items():
        setattr(q, k, v)


def _share(l, do, name, text, icon):
    q = l.operator("nemo_kit.preset_share", text=text, icon=icon)
    q.do, q.name = do, name


class AK_MT_presets(bpy.types.Menu):
    bl_label = "Mes préréglages"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.preset_save", text="Enregistrer la sélection…", icon="ADD")
        _do(l, "NEW_DIR", "", "Nouveau dossier…", "NEWFOLDER")
        l.separator()
        _share(l, "IN", "", "Importer…", "IMPORT")
        _share(l, "OUT", "", "Tout exporter…", "EXPORT")
        _do(l, "FOLDER", "", "Ouvrir le dossier", "FILE_FOLDER")


class AK_MT_preset_item(bpy.types.Menu):
    bl_label = "Préréglage"

    def draw(self, _context):
        l, k = self.layout, _on["key"]
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.preset_apply", icon="PLAY", text="Appliquer").name = k
        _do(l, "STAR", k, "Enlever des favoris" if k in rayon.choix.all()["fav"] else "Ajouter aux favoris", "SOLO_ON")
        if k[:1] == rayon.HERE:
            return
        l.separator()
        _do(l, "RENAME", k, "Renommer…", "GREASEPENCIL")
        l.menu("AK_MT_preset_move", icon="FILE_FOLDER")
        _share(l, "OUT", k, "Exporter…", "EXPORT")
        _do(l, "FOLDER", k, "Ouvrir le dossier", "FILEBROWSER")
        l.separator()
        _do(l, "DELETE", k, "Supprimer…", "TRASH")


class AK_MT_preset_dir(bpy.types.Menu):
    bl_label = "Dossier"

    def draw(self, _context):
        l, k = self.layout, _on["key"]
        l.operator_context = "INVOKE_DEFAULT"
        _do(l, "VIEW", "D:" + k, "Ne montrer que ce dossier", "HIDE_OFF")
        _do(l, "NEW_DIR", k, "Nouveau dossier dedans…", "NEWFOLDER")
        _do(l, "NAME_DIR", k, "Renommer…", "GREASEPENCIL")
        _share(l, "OUT", k, "Exporter…", "EXPORT")
        _do(l, "FOLDER", k + "/x", "Ouvrir le dossier", "FILEBROWSER")
        l.separator()
        _do(l, "DROP_DIR", k, "Supprimer…", "TRASH")


class AK_MT_preset_move(bpy.types.Menu):
    bl_label = "Ranger dans"

    def draw(self, _context):
        here = rayon.split(_on["key"])[0]
        for h in ["", *rayon.dirs()]:
            r = self.layout.row()
            r.enabled = h != here
            _do(r, "MOVE", _on["key"], h.replace("/", " / ") or "Mes préréglages", "FILE_FOLDER" if h else "BOOKMARKS", to=h)


class AK_MT_preset_dirs(bpy.types.Menu):
    bl_label = "Dossiers"

    def draw(self, _context):
        l = self.layout
        for h in rayon.dirs():
            _do(l, "VIEW", "D:" + h, h.replace("/", " / "), "FILE_FOLDER")
        if rayon.dirs():
            l.separator()
        for g, (name, _D) in rayon.ours().items():
            _do(l, "VIEW", "D:" + g, name, "PRESET")
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        _do(l, "NEW_DIR", "", "Nouveau dossier…", "NEWFOLDER")


class AK_MT_preset_aspect(bpy.types.Menu):
    bl_label = "Afficher les préréglages"

    def draw(self, context):
        self.layout.props_enum(context.window_manager, "ak_pre_aspect")


classes = (AK_PT_prereglages, AK_OT_preset_find, AK_MT_presets, AK_MT_preset_item, AK_MT_preset_dir, AK_MT_preset_move, AK_MT_preset_dirs, AK_MT_preset_aspect)


def register():
    W = bpy.types.WindowManager
    W.ak_pre_search = StringProperty(name="Rechercher un préréglage", options={"TEXTEDIT_UPDATE"}, update=lambda _w, _c: redraw())
    W.ak_pre_aspect = EnumProperty(name="Afficher les préréglages", items=[(k, n, d, i, e) for e, (k, n, d, i) in enumerate(ASPECT)], get=lambda w: [q[0] for q in ASPECT].index(rayon.choix.all()["aspect"]),
                                   set=lambda w, v: (rayon.choix.put("aspect", ASPECT[v][0]), redraw()) and None)
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    rayon.choix.forget()
    rayon.stale()
    _ours.clear()
    _dates.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("search", "aspect"):
        delattr(bpy.types.WindowManager, "ak_pre_" + n)
