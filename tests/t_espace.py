"""L'espace de travail du kit s'appelle « Motion » ; celui d'un projet d'avant la 0.6 (« After ») prend ce nom, sans toucher aux espaces de l'utilisateur"""
GARDE = "Compo 1|Solide|Projet|Mien"
import os, sys; sys.path.append(os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import units, reperes, floating, ancien_nom, langue, kease
L = lambda: bpy.data.workspaces
noms = lambda: sorted(w.name for w in L())
F = lambda n: OUT + "/" + n + ".blend"
def ouvre(n): return lambda: bpy.ops.wm.open_mainfile(filepath=F(n), load_ui=True)
def garde(n): bpy.ops.wm.save_as_mainfile(filepath=F(n), copy=True)
volets = lambda: [floating.state(k) for k in ("L", "R", "KEASE")[:3 if kease.there() else 2]]; TOUS = lambda: ["DOCK"] * len(volets())
def vieux(w):
    if "ak_espace" in w: del w["ak_espace"]
    w.name = "After"
def onglet(n): return lambda: setattr(W(), "workspace", L()[n])
def copie(nom):
    """Un espace de l'utilisateur, copié de celui qui est ouvert. Blender change d'onglet au passage suivant : une étape à la fois"""
    def f():
        av = set(L())
        with bpy.context.temp_override(window=W()): bpy.ops.workspace.duplicate()
        next(w for w in L() if w not in av).name = nom
    return f
def debut():
    w = W().workspace; ok("démarrage d'avant : l'onglet est Motion", w.name == "Motion" and reperes.at_space(w) and w.get("ak_espace") and "After" not in L(), noms()); ok("une compo, trois volets", bool(S().get("ak_compo")) and volets() == TOUS(), volets())
    bpy.ops.mesh.primitive_plane_add(); O("Plane" if "Plane" in bpy.data.objects else bpy.context.object.name).name = "Mien"
    vieux(w); garde("ancien"); W().workspace = reperes.space3d()
def ancien2(): garde("ancien_layout"); W().workspace = reperes.space()
def rouvert(actif):
    def f():
        ok(f"ancien projet ({actif}) : Motion, sans doublon", [n for n in noms() if n[:5] in ("After", "Motio")] == ["Motion"], noms()); ok(f"ancien projet ({actif}) : onglet actif gardé", W().workspace.name in reperes.usine(actif, "WorkSpace"), W().workspace.name)
        ok(f"ancien projet ({actif}) : calque gardé", "Mien" in bpy.data.objects)
        if actif != "Motion": bpy.ops.nemo_kit.open_space(name="After")                     # un bouton d'avant
    return f
def compo(): ok("compo et volets en place", W().workspace.name == "Motion" and bool(S().get("ak_compo")) and volets() == TOUS(), (W().workspace.name, S().name, volets()))
def ferme(): m = reperes.space(); del m["ak_espace"]; [bpy.ops.nemo_kit.pane(pane=k, do="SHOW") for k in ("L",)]
def ferme2(): bpy.ops.nemo_kit.pane(pane="R", do="SHOW")
def ferme3(): m = reperes.space(); ok("colonnes fermées : l'espace du kit se reconnaît encore", m is not None and m.name == "Motion" and not any(a.type == "NLA_EDITOR" for a in W().screen.areas), (m and m.name, volets())); bpy.ops.nemo_kit.pane(pane="L", do="SHOW")
def ferme4(): bpy.ops.nemo_kit.pane(pane="R", do="SHOW"); ancien_nom.spaces()
def a_lui(): garde("deux")
def deux(): ok("un After à lui reste, à côté de Motion", "After" in L() and "Motion" in L() and reperes.space().name == "Motion" and not reperes.ours(L()["After"]), noms())
def seul2(): bpy.data.batch_remove([L()["Motion"]]); garde("seul")
def seul3(): ok("son After seul n'est pas pris", "After" in L() and "Motion" not in L() and reperes.space() is None, noms())
def cree2():
    with bpy.context.temp_override(window=W()): ok("création", bpy.ops.nemo_kit.start("EXEC_DEFAULT", look=False) == {"FINISHED"})
def cree3(): ok("Motion est créé à neuf, son After reste", W().workspace.name == "Motion" and bool(S().get("ak_compo")) and "After" in L() and reperes.at_space(W().workspace), (W().workspace.name, noms()))
def sien():
    vieux(L()["Motion"])
def sien2():
    ancien_nom.spaces(); m = reperes.space(); ok("son Motion à lui n'est pas pris pour celui du kit", m is not None and m.name == "After" and not L()["Motion"].get("ak_espace"), (m and m.name, noms()))
    bpy.ops.nemo_kit.open_space(name="Motion")
def sien3(): ok("l'onglet mène à celui du kit", W().workspace.name == "After" and reperes.at_space(W().workspace), W().workspace.name)
def noms_volets():
    P = {getattr(c, "bl_category", "") for c in bpy.types.Panel.__subclasses__() if c.__module__.startswith("bl_ext.user_default.nemo_kit") and getattr(c, "bl_space_type", "") == "VIEW_3D"}; ok("volet N des scènes 3D : Motion", "Motion" in P and "After" not in P, P)
    ok("texte du bouton de création", bpy.ops.nemo_kit.start.get_rna_type().name == ("Create the Motion workspace" if langue.EN else "Créer l'espace " + "Motion"), bpy.ops.nemo_kit.start.get_rna_type().name)
at = [rien] * 4
lance([debut, *at, ancien2, *at, ouvre("ancien"), *at, rouvert("Motion"), *at, compo, shot("ancien"), ouvre("ancien_layout"), *at, rouvert("Layout"), *at, compo, noms_volets,
       ferme, *at, ferme2, *at, ferme3, *at, ferme4, *at, lambda: setattr(W(), "workspace", reperes.space3d()), *at, copie("After"), *at, onglet("Motion"), *at, a_lui, *at, ouvre("deux"), *at, deux, onglet("After"), *at, seul2, *at, ouvre("seul"), *at, seul3, shot("seul"), lambda: setattr(W(), "workspace", reperes.space3d()), *at, cree2, *at, *at, *at, cree3, shot("cree"),
       lambda: setattr(L()["After"], "name", "Autre"), sien, *at, lambda: setattr(W(), "workspace", reperes.space3d()), *at, copie("Motion"), *at, sien2, *at, sien3], .25)
