"""Caches (« track mattes ») : un calque ne se montre qu'à l'intérieur d'un autre, ou de plusieurs.
Une image sert de cache dans la matière, à travers sa transparence ou sa luminance. Une forme, un texte ou un dossier découpent
vraiment la surface du calque, le long de leur contour : le bord reste net à toutes les tailles."""
import json
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from . import dossier, hors_saisie, mattes_halos, mattes_lettres
from .caches import DRAWN, groups, live, plain, target
from .fx_dosage_lu import dessinees
from .fx_noeuds import image_node
from .mattes_image import MODE, OP, OPS, can, gradient, is_soft, loops, sources, users
from .reperes import T, scenes
from .decor_marques import modele
from .film_marques import FILM, SHEET


# ---------------------------------------------------------------- tenir à jour
def sign(o):
    """Ce dont dépend la découpe : si cela change, elle est à refaire"""
    out = [o.name, [len(g) for g in groups(o)]]
    for q in live(o):
        S = sources(q)
        ramp = [[round(e.position, 4), *(round(c, 4) for c in e.color)] for e in gradient(q.obj).color_ramp.elements] if q.obj and q.mode == "LUMA" and gradient(q.obj) else 0
        img = image_node(q.obj) if q.obj else None
        out.append([q.mode, q.invert, q.op, [[x.name, is_soft(x), "bloc" if "ak_rendu" in x else "ak_trans" in x] for x in S], ramp, [img.image.name, *img.image.size] if img and img.image else 0])
        if q.dessin:
            out[-1].append("masque")
        if q.exact:
            out[-1].append(["exact", [mattes_lettres.on(x) for x in S]])
        halos = [[x.name, *e[:2], e[3]] for x in S if q.halos for e in mattes_halos.effets(x)]
        if halos:
            out[-1].append(["halos", halos])
    if mattes_lettres.on(o):                            # un texte animé caché par une version d'avant la 0.8.9 était invisible : il se refait à l'ouverture
        out.append("lettres")
    if zones := dessinees(o):                           # les masques qui servent de zone à un effet dosé
        out.append({"zones": [[i, q.invert, q.obj.name] for i, q in zones]})
    return json.dumps(out)


def settle(scene):
    """Refait la découpe des calques dont un cache a changé de nature, et oublie les caches supprimés. L'image d'une compo filmée compte comme un calque"""
    from .fx import rebuild
    from .masques import sync
    done = sync(scene)
    for o in list(scene.objects):
        if o is None or dossier.LOW in o and SHEET not in o or not (len(o.ak_mattes) or "ak_mats" in o or o.get("ak_fxs")):
            continue
        for i in reversed(range(len(o.ak_mattes))):
            q = o.ak_mattes[i]
            x = target(q)
            if x is None or isinstance(x, bpy.types.Object) and not x.users_scene:
                o.ak_mattes.remove(i)
        if dossier.is_ctl(o):                           # c'est chacun de ses calques qui est découpé
            continue
        s = sign(o) if live(o) or dessinees(o) else ""
        if o.get("ak_mats", "") != s:
            if s:
                o["ak_mats"] = s
            else:
                del o["ak_mats"]
            rebuild(o)
            done = True
    return done


def hide(x, on=True):
    """L'œil du cache se coupe tout seul, comme dans After"""
    if isinstance(x, bpy.types.Collection):
        x.ak_hide = on
    else:
        x.ak_visible = not on


def give(context, o, x, mode="ALPHA", invert=False, op="INTER", dessin=False, exact=True, halos=True):
    """Ajoute x aux caches de o → un message si ce n'est pas possible. dessin : x est une forme tracée pour ce calque, elle devient un de ses masques. exact : False pour remettre un cache d'avant la 0.8.9 ; halos : d'avant la 0.9.0"""
    if isinstance(x, bpy.types.Object) and dossier.is_ctl(x):
        x = dossier.folder(x)
    if isinstance(x, bpy.types.Collection) and any(FILM in k for k in (dossier.ctl(c) for c in (x, *x.children_recursive)) if k):
        return "Une compo montrée par sa caméra ne peut pas servir de cache"
    if modele(o) or modele(x):
        return "Un modèle 3D ne reçoit pas de cache et n'en est pas un : le précomposer d'abord, puis donner le cache à sa compo"
    if not can(o):
        return "Ce type de calque ne peut pas recevoir de cache"
    if x == o or isinstance(x, bpy.types.Collection) and o in set(x.all_objects):
        return "Un calque ne peut pas se servir de cache à lui-même"
    if isinstance(x, bpy.types.Object) and not can(x):
        return "Choisir une forme, un texte, une image, un solide ou un dossier"
    if loops(o, x):
        return f"« {x.name} » est déjà découpé par ce calque"
    q = next((q for q in o.ak_mattes if target(q) == x), None)
    if q is None:
        q = o.ak_mattes.add()
        q.exact, q.halos = exact, halos
    if isinstance(x, bpy.types.Collection):
        q.coll, q.obj = x, None
    else:
        q.obj, q.coll = x, None
    q["mode"], q["op"] = [m[0] for m in MODE].index(mode), OPS[op]
    q["invert"], q["dessin"] = invert, dessin
    hide(x)
    if dessin:
        from .masques import adopt
        adopt(o, q)
    settle(context.scene)
    T().refresh_visibility(context.scene)
    return ""


def _changed(self, context):
    if context.scene:
        settle(context.scene)
        T().redraw()


def _named(self, context):
    from .masques import named
    named(self.id_data, self)
    T().redraw()


class AK_Matte(bpy.types.PropertyGroup):
    obj: PointerProperty(type=bpy.types.Object)
    coll: PointerProperty(type=bpy.types.Collection)
    mode: EnumProperty(name="Type", items=MODE, update=_changed)
    invert: BoolProperty(name="Inverser le cache", update=_changed)
    op: EnumProperty(name="Mode", description="Comment ce masque se combine avec ceux du dessus", items=OP, default="INTER", update=_changed)
    dessin: BoolProperty()                              # une forme tracée sur ce calque, rangée dans ses masques
    exact: BoolProperty()                               # posé depuis la 0.8.9 : il suit l'opacité des lettres d'un texte animé, et coupe net la boîte d'un texte. Un cache d'avant garde son image
    halos: BoolProperty()                               # posé depuis la 0.9.0 : l'ombre et la lueur de ce qui sert de cache comptent pour ce qu'on en voit, et non pour leur rectangle
    nom: StringProperty(name="Nom du masque", update=_named)
    vu: BoolProperty(name="Montrer ce masque", description="Éteint, le masque garde son tracé et ne découpe plus rien", default=True, update=_changed)


@hors_saisie.finit()
class AK_OT_track_matte(bpy.types.Operator):
    "Cache par un autre calque"
    bl_idname = "nemo_kit.track_matte"
    bl_label = "Cache"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("SET", "Choisir ce cache", ""), ("SWAP", "Remplacer ce cache", ""), ("ADD", "Ajouter ce cache", ""), ("REMOVE", "Retirer ce cache", ""), ("CLEAR", "Pas de cache", ""), ("MODE", "Alpha ou luminance", ""), ("INVERT", "Inverser le cache", ""),
                            ("OP", "Comment il se combine avec le précédent", ""), ("ABOVE", "Le calque du dessus sert de cache", "")])
    layer: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    name: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    folder: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    i: IntProperty(options={"HIDDEN", "SKIP_SAVE"})
    op: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        i = p.bl_rna.properties["do"].enum_items[p.do]
        return i.description or i.name

    @classmethod
    def poll(cls, context):
        return bool(T()) and hors_saisie.libre(context)

    def layers(self, context):
        o = bpy.data.objects.get(self.layer)
        sel = [x for x in context.selected_objects if can(x)]
        return sel if o is None or o in sel else [o]

    def execute(self, context):
        L, scene = self.layers(context), context.scene
        if not L:
            self.report({"WARNING"}, "Sélectionner d'abord un calque")
            return {"CANCELLED"}
        if self.do in ("SET", "SWAP", "ADD", "ABOVE"):
            x = (bpy.data.collections if self.folder else bpy.data.objects).get(self.name)
            if self.do == "ABOVE":
                from . import dossiers_lus                   # le voisin du dessus, au même niveau : calque ou dossier
                Q = [dossier.folder(o, scene) or o for o in L]

                def above(ns):
                    seq = [n[1] for n in ns if n[0] == "COLL" or can(n[1])]
                    hit = [seq.index(q) for q in Q if q in seq]
                    if hit:
                        return seq[min(hit) - 1] if min(hit) else None
                    return next((y for n in ns if n[0] == "COLL" for y in [above(n[2])] if y), None)
                x = above(dossiers_lus.tree(scene))
            if x is None:
                self.report({"WARNING"}, "Pas de calque au-dessus" if self.do == "ABOVE" else "Calque introuvable")
                return {"CANCELLED"}
            for o in L:
                if o == x:
                    continue
                rows = [n for n, _q in plain(o)]        # ses masques dessinés ne bougent pas
                old = [(target(q), q.mode, q.invert, q.op, False, q.exact, q.halos) for _n, q in plain(o)]
                bad = ""
                if self.do == "SWAP" and self.i in rows:
                    new = [((x,) + q[1:4]) if n == self.i else q for n, q in zip(rows, old)]
                    free(o)
                    for q in new:
                        bad = give(context, o, *q) or bad
                    if bad:                             # impossible : on remet ce qu'il y avait
                        free(o)
                        for q in old:
                            give(context, o, *q)
                elif self.do == "ADD":
                    bad = give(context, o, x)
                else:
                    keep = old[0][1:3] if len(old) == 1 else ("ALPHA", False)
                    free(o)
                    bad = give(context, o, x, *keep)
                    if bad:
                        for q in old:
                            give(context, o, *q)
                if bad:
                    self.report({"WARNING"}, bad)
                    return {"CANCELLED"}
        else:
            lead = bpy.data.objects.get(self.layer) or L[0]
            rank = next((k for k, (n, _q) in enumerate(plain(lead)) if n == self.i), -1)
            ref = plain(lead)[rank][1] if rank >= 0 else None
            flip = ref and {"MODE": ("mode", "ALPHA" if ref.mode == "LUMA" else "LUMA"), "INVERT": ("invert", not ref.invert), "OP": ("op", self.op or ("INTER" if ref.op == "ADD" else "ADD"))}.get(self.do)
            for o in L:
                if self.do == "CLEAR":
                    free(o)
                elif 0 <= rank < len(plain(o)):
                    n, q = plain(o)[rank]
                    if self.do == "REMOVE":
                        free(o, n)
                    elif flip:
                        setattr(q, *flip)
            settle(scene)
        T().refresh_visibility(scene)
        T().redraw()
        return {"FINISHED"}


def free(o, i=None):
    """Retire un cache (ou tous) ; son œil se rallume s'il ne sert plus à personne. Les masques dessinés restent"""
    out = [(n, target(q)) for n, q in plain(o) if i in (None, n)]
    gone = [x for _n, x in out]
    for n, _x in reversed(out):
        o.ak_mattes.remove(n)
    for s in scenes(o):
        for x in gone:
            if x and not users(s, x):
                hide(x, False)


# ---------------------------------------------------------------- menus
def choices(scene, o):
    """Calques et dossiers qui peuvent servir de cache à o, dans l'ordre de la liste : [(retrait, calque ou dossier)]"""
    from . import dossiers_lus
    out = []

    def walk(ns, d):
        for n in ns:
            x = n[1]
            if n[0] == "COLL":
                if any(can(y) for y in x.all_objects) and not loops(o, x):
                    out.append((d, x))
                walk(n[2], d + 1)
            elif can(x) and x != o and DRAWN not in x and not loops(o, x):
                out.append((d, x))
    walk(dossiers_lus.tree(scene), 0)
    return out[:80]


def listing(l, context, o, do, i=0, now=None):
    Q = choices(context.scene, o)
    if not Q:
        l.label(text="Aucun autre calque")
    for d, x in Q:
        coll = isinstance(x, bpy.types.Collection)
        b = l.operator("nemo_kit.track_matte", text="    " * d + x.name, translate=False, icon="CHECKMARK" if x == now else "FILE_FOLDER" if coll else "BLANK1")
        b.do, b.layer, b.name, b.folder, b.i = do, o.name, x.name, coll, i


def pull(l, context, o, i):
    """Le menu de la colonne Cache. i : quel cache, -1 pour le calque entier"""
    if o is None or not can(o):
        l.label(text="Pas de cache possible sur ce calque")
        return
    Q = dict(plain(o))
    n, first = len(Q), min(Q, default=0)

    def act(text, do, icon="BLANK1", k=0, op=""):
        b = l.operator("nemo_kit.track_matte", text=text, icon=icon)
        b.do, b.layer, b.i, b.op = do, o.name, k, op
    if i < 0 or n < 2:
        act("Pas de cache", "CLEAR", "BLANK1" if n else "CHECKMARK")
    if i >= 0 and n > 1:
        act("Retirer ce cache", "REMOVE", "X", i)
    k = i if i in Q else first
    if n < 2 or i >= 0:
        l.separator()
        listing(l, context, o, "SWAP" if n else "SET", k, target(Q[k]) if n else None)
    if n:
        l.separator()
        l.menu("AK_MT_matte_add", icon="ADD")
    if n and (n < 2 or i >= 0):
        q = Q[k]
        l.separator()
        for text, m in (("Cache alpha", "ALPHA"), ("Cache de luminance", "LUMA")):
            b = l.column()
            b.enabled = q.mode != m
            b = b.operator("nemo_kit.track_matte", text=text, icon="CHECKMARK" if q.mode == m else "BLANK1")
            b.do, b.layer, b.i = "MODE", o.name, k
        act("Inverser le cache", "INVERT", "CHECKMARK" if q.invert else "BLANK1", k)
        if k != first:
            l.separator()
            for text, op in (("Croiser avec le précédent", "INTER"), ("Ajouter au précédent", "ADD"), ("Soustraire du précédent", "SUB"), ("Différence avec le précédent", "DIFF")):
                act(text, "OP", "CHECKMARK" if q.op == op else "BLANK1", k, op)


class AK_MT_matte(bpy.types.Menu):
    bl_idname = "AK_MT_matte"
    bl_label = "Cache"

    def draw(self, context):
        wm = context.window_manager
        pull(self.layout, context, bpy.data.objects.get(wm.ak_matte_on) if wm.ak_matte_on else context.object, wm.ak_matte_i)


class AK_MT_matte_add(bpy.types.Menu):
    bl_idname = "AK_MT_matte_add"
    bl_label = "Ajouter un autre cache"

    def draw(self, context):
        wm = context.window_manager
        o = bpy.data.objects.get(wm.ak_matte_on) if wm.ak_matte_on else context.object
        if o:
            listing(self.layout, context, o, "ADD")


class AK_MT_matte_layer(bpy.types.Menu):
    bl_idname = "AK_MT_matte_layer"
    bl_label = "Cache"

    def draw(self, context):
        o, l = context.object, self.layout
        l.operator("nemo_kit.track_matte", text="Utiliser le calque du dessus").do = "ABOVE"
        l.separator()
        pull(l, context, o, -1)


classes = (AK_Matte, AK_OT_track_matte, AK_MT_matte, AK_MT_matte_add, AK_MT_matte_layer)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.ak_mattes = CollectionProperty(type=AK_Matte)
    bpy.types.WindowManager.ak_matte_on = StringProperty()
    bpy.types.WindowManager.ak_matte_i = IntProperty(default=-1)


def unregister():
    del bpy.types.Object.ak_mattes, bpy.types.WindowManager.ak_matte_on, bpy.types.WindowManager.ak_matte_i
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
