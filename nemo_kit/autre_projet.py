"""Reprendre des calques, ou une compo entière, d'un autre projet : on regarde ce qu'il contient sans l'ouvrir, puis on en copie ce qu'on a choisi"""
import os
import bpy
from . import bench, cadence, comp_layer, comp_lu, decor_marques, donnees, dossier, dossiers_lus, folders, precomp, renommer, sound
from .comp import drop_scene
from .comp_cadre import ensure_frame
from .comp_copie import loose
from .empile import sync_stack
from .reperes import T, backstage, in_comp

apres = []                                              # à appeler une fois la compo reprise : les modes de fusion y retirent ce que l'enregistrement avait monté (fusion_suivi.py)
KINDS = ("objects", "collections", "meshes", "curves", "grease_pencils", "armatures", "cameras", "lights", "speakers", "lattices", "materials", "worlds", "node_groups",
         "images", "sounds", "fonts", "texts", "actions", "shape_keys")


def look(path):
    """Ce que contient un projet : [(compo, [(sorte, nom, profondeur)])], du dessus au dessous. Rien n'entre dans le projet ouvert"""
    if not os.path.isfile(path):
        raise ValueError(f"Fichier introuvable : {os.path.basename(path)}")
    out = []

    def walk(nodes, deep, L):
        for n in nodes:
            if n[0] == "COLL":
                L.append(("COLL", n[1].name, deep))
                k = dossier.ctl(n[1])
                walk(() if k is not None and comp_lu.COMP in k else n[2], deep + 1, L)      # une compo posée se prend entière
            elif not decor_marques.est(n[1]) and (n[1].type not in {"CAMERA", "LIGHT"} or not n[1].get("ak_camera")):
                L.append(("OBJ", n[1].name, deep))
        return L
    with bpy.data.temp_data() as d:
        with d.libraries.load(path) as (there, here):
            here.scenes = list(there.scenes)
        for s in d.scenes:
            if in_comp(s) and not backstage(s):
                out.append((s.name, walk(dossiers_lus.tree(s), 0, [])))
    if not out:
        raise ValueError(f"Aucune compo dans {os.path.basename(path)} : ce projet n'a pas été fait avec le kit")
    return out


class Loan:
    """Une compo d'un autre projet, chargée le temps d'y prendre des calques"""

    def __init__(self, path, name):
        self.path, self.had = path, {k: set(getattr(bpy.data, k)) for k in (*KINDS, "scenes")}
        with bpy.data.libraries.load(path) as (there, here):
            if name not in there.scenes:
                raise ValueError(f"Compo introuvable : {name}")
            names = here.scenes, here.objects, here.collections = [name], list(there.objects), list(there.collections)
            self.names = [list(n) for n in names]
        self.scene = here.scenes[0]
        self.objects = {n: o for n, o in zip(self.names[1], here.objects) if o is not None}
        self.dirs = {n: c for n, c in zip(self.names[2], here.collections) if c is not None}
        self.paths()

    def new(self, kind):
        return [x for x in getattr(bpy.data, kind) if x not in self.had[kind]]

    def paths(self):
        """Un son noté par rapport à l'autre projet se note par rapport à celui-ci"""
        for o in self.new("objects"):
            p = o.get("ak_son")
            if isinstance(p, str) and p.startswith("//"):
                p = os.path.normpath(bpy.path.abspath(p, start=os.path.dirname(self.path)))
                try:
                    o["ak_son"] = bpy.path.relpath(p) if bpy.data.filepath else p
                except ValueError:                      # sur un autre disque
                    o["ak_son"] = p

    def rename(self, objs, twin=None):
        """Les expressions citent les calques par leur nom : ici, il a pu changer"""
        twin = twin or {}
        L = {n: twin.get(o, o).name for n, o in self.objects.items()}
        renommer.follow({a: b for a, b in L.items() if a != b}, objs)
        s = self.scene
        if s.name != self.names[0][0]:
            renommer.follow({self.names[0][0]: s.name}, objs, "comp")

    def close(self, keep=()):
        """Retire tout ce qui n'a pas servi. keep : les compos à garder, avec la scène 3D que chacune montre"""
        keep = {*keep, *decor_marques.scenes3d(keep)}
        away = [s for s in self.new("scenes") if s not in keep]
        gone = {o for s in away for o in s.objects if not any(q in keep or q in self.had["scenes"] for q in o.users_scene)}
        for s in away:
            drop_scene(s)
        bpy.data.batch_remove(list(gone))
        for _ in range(12):
            old = [x for k in KINDS if hasattr(bpy.data, k) and k != "shape_keys" for x in self.new(k) if x.users - x.use_fake_user <= 0 or k == "objects" and not x.users_scene and not used(x)]
            if not old:
                break
            bpy.data.batch_remove(old)
        donnees.reprend(self.path, self.new("objects"))


def settled():
    for f in apres:
        f()


def used(o):
    """Un objet hors de toute compo, mais dont un autre se sert, ou que montre l'instance de son dossier : une lumière de scène 3D"""
    return any(u != o and (not isinstance(u, bpy.types.Collection) or u.users_dupli_group) for u in bpy.data.user_map(subset=[o])[o])


def nodes_of(loan, chosen):
    """Les branches choisies, sans répéter ce qu'un dossier choisi contient déjà"""
    want = {loan.dirs.get(n) if kind == "COLL" else loan.objects.get(n) for kind, n in chosen} - {None}

    def walk(nodes):
        out = []
        for n in nodes:
            if n[1] in want:
                out.append(n)
            elif n[0] == "COLL":
                out += walk(n[2])
        return out
    tree = dossiers_lus.tree(loan.scene)
    return walk(tree) if chosen else [n for n in tree if n[0] == "COLL" or n[1].type not in {"CAMERA", "LIGHT"} and not decor_marques.est(n[1])]


def same_rate(context, s):
    """La compo prêtée passe à la cadence de celle qui reçoit : ses calques gardent leur vitesse"""
    home = context.window.scene
    if abs(bench.fps(s) - bench.fps(home)) > 1e-3:
        fps = bench.fps(home)
        context.window.scene = s                        # certaines fonctions travaillent sur la compo ouverte
        try:
            cadence.set_fps(s, fps)
        finally:
            context.window.scene = home


def layers(context, path, name, chosen=(), title=""):
    """Copie des calques et des dossiers d'une compo d'un autre projet dans la compo ouverte, dans un dossier à son nom, ou nommé title, s'il y en a plusieurs → leur nombre.
    chosen : [("OBJ" ou "COLL", nom)], vide pour tout prendre"""
    scene, t, keep = context.scene, T(), set()
    loan = Loan(path, name)
    try:
        nodes = nodes_of(loan, chosen)
        if not nodes:
            return 0
        same_rate(context, loan.scene)
        home = dossier.inside(scene)
        line = dossiers_lus.branch(dossiers_lus.tree(scene), home)
        first = line[0][1] if line else None
        made, twin = precomp.clone(nodes, home or scene.collection)
        context.view_layer.update()
        fresh = [o for o in twin.values() if isinstance(o, bpy.types.Object)]
        loose(scene, twin)
        loan.rename(fresh, twin)
        folders.put(scene, made, home, first)
        precomp.redo(scene, twin)
        sync_stack(scene)
        objs = [dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x for x in made]
        if len(made) > 1:
            c = folders.new(context, made, title or name)
            objs = [dossier.ctl(c)]
        names = named(loan, twin)
        used_ = {comp_lu.comp_of(o) for o in fresh} - {None}
        keep = used_ | {q for s in used_ for q in comp_lu.parts(s)}
        for o, n in list(twin.items()):                 # chaque compo posée a son propre cadre, et se remet d'accord avec la sienne
            if isinstance(o, bpy.types.Object) and comp_lu.comp_of(n) and o.get(comp_lu.FRAME) is not None:
                ensure_frame(scene, n).matrix_parent_inverse = o[comp_lu.FRAME].matrix_parent_inverse
        if used_:
            scene[comp_layer.HERE] = 1
            context.view_layer.update()
            comp_layer.settle(scene)
    finally:
        loan.close(keep)
        settled()
    restored(scene, names)
    sound.settle(scene)
    t.refresh_visibility(scene)
    t.pick(context, objs)
    t.redraw()
    return len(made)


def named(loan, twin):
    """Les copies qui n'ont pas gardé leur nom, pris par l'original → [(calque ?, son nom, celui d'avant)]"""
    return [(had is loan.objects, twin[x].name, n) for had in (loan.objects, loan.dirs) for n, x in had.items() if x in twin and twin[x].name != n]


def restored(scene, names):
    """L'emprunt rendu, ses noms sont libres : chaque copie reprend le sien, sauf si un calque d'ici le porte déjà"""
    out = []
    for layer, now, n in names:
        x = scene.objects.get(now) if layer else next((c for c in scene.collection.children_recursive if c.name == now), None)
        if x is not None and n not in (bpy.data.objects if layer else bpy.data.collections):
            out.append((x, n))
    renommer.rename(out)


def whole(context, path, name, show=True):
    """Ajoute au projet une compo entière d'un autre projet, avec celles qui y sont posées → la compo. show : l'ouvrir"""
    loan = Loan(path, name)
    s = loan.scene
    loan.rename([o for o in loan.new("objects")])
    loan.close({s, *comp_lu.parts(s), *(q for q in loan.new("scenes") if backstage(q))})
    settled()
    if context.window and show:
        context.window.scene = s
    T().refresh_visibility(s)
    T().redraw()
    return s
