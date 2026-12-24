"""Interface agrandie : les colonnes Projet et Propriétés restent remplies, et la barre d'outils de Blender reste la sienne hors d'une compo"""
GARDE = "Compo 1"
import os, sys; sys.path.append(os.path.dirname(__file__))
import taille
from ecran import *
from bl_ext.user_default.nemo_kit import panes
taille.L[0] = 2000
P = bpy.context.preferences
cols = lambda: sorted((a for a in W().screen.areas if a.type == "NLA_EDITOR"), key=lambda a: a.x)
def ech(k): return lambda: setattr(P.view, "ui_scale", k)
def detail():
    """Chaque colonne, région par région : place, taille, largeur retenue. Pour comprendre un échec sur une machine lointaine"""
    from bl_ext.user_default.nemo_kit import docking, etapes, largeurs
    return [(a.x, a.y, a.width, a.height, a.spaces.active.show_region_header, [(r.type, r.x, r.y, r.width, r.height, r.alignment, largeurs.largeur(r)) for r in a.regions if r.width > 1]) for a in cols()], etapes.occupe(), docking._vu["taille"], docking._taille(W()), docking._vu["ecran"] == docking._cle(W()), list(panes._dits)
def etat(quand):
    def f():
        L = [(a.width, next(r.width for r in a.regions if r.type == "UI"), panes.hidden(a)) for a in cols()]
        ok(quand + " : Projet et Propriétés sont remplis", len(L) == 2 and not any(q[2] for q in L), (L, round(P.system.ui_scale, 2), [] if not any(q[2] for q in L) else detail()))
        K = sorted(a.type for a in W().screen.areas); ok(quand + " : mêmes zones, viewer large", K == R["zones"] and A("VIEW_3D").width > 700, (len(K), A("VIEW_3D").width))
        ok(quand + " : pas de bande vide à côté du volet", all(q[0] - q[1] < 62 for q in L), L)
    return f
def trop_large():
    """La largeur retenue par Blender dépasse la place de quelques points : il cache le volet, et sa largeur affichée ne le dit pas"""
    from bl_ext.user_default.nemo_kit import largeurs
    for a in cols():
        r = next(r for r in a.regions if r.type == "UI"); largeurs.regle(a, r, (a.width + 3) / P.system.ui_scale)
def coince():
    """Le volet est caché alors que la largeur retenue est déjà la bonne : Blender ne le remontre pas tout seul. ak_chantier : la veille du kit attend"""
    from bl_ext.user_default.nemo_kit import largeurs
    bpy.app.driver_namespace["ak_chantier"] = True
    for a in cols(): largeurs.regle(a, next(r for r in a.regions if r.type == "UI"), (a.width + 200) / P.system.ui_scale)
def libere():
    from bl_ext.user_default.nemo_kit import largeurs
    for a in cols(): largeurs._large(next(r for r in a.regions if r.type == "UI")).value = int((a.width - 1) / P.system.ui_scale)
    print("INFO coincés :", [(a.width, panes.hidden(a)) for a in cols()], flush=True); bpy.app.driver_namespace.pop("ak_chantier", None)
def cache(): print("INFO cachés :", [(a.width, next(r.width for r in a.regions if r.type == "UI"), panes.hidden(a)) for a in cols()], flush=True)
def debut(): R["zones"] = sorted(a.type for a in W().screen.areas)
def liste():
    c = bpy.types.VIEW3D_PT_tools_active
    return [getattr(t, "idname", "") for t in c._tools_flatten(c.tools_from_context(bpy.context, "OBJECT"))]
def outils():
    a = liste(); ok("dans une compo, les outils du kit sont là", sum(i.startswith("ak.") for i in a) > 15, len(a))
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW")): r = bpy.ops.nemo_kit.tool(tool="RECT"); n = bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname; bpy.ops.nemo_kit.tool(tool="SELECT")
    ok("un outil du kit se prend toujours", n == "ak.rect", n); W().workspace = bpy.data.workspaces["Layout"]
def ailleurs():
    b = liste(); ok("en scène 3D, la barre d'origine", not S().get("ak_compo") and not any(i.startswith("ak.") for i in b) and "builtin.select_box" in b and "builtin.move" in b, (S().name, [i for i in b if i.startswith("ak.")]))
def barre():
    from bl_ext.user_default.nemo_kit import viewer
    ok("le minuteur de la barre ne rend rien", all(viewer._bar(a) is None for a in W().screen.areas))
attends = [rien] * 4
lance([debut, *attends, etat("à 1"), ech(1.25), *attends, etat("à 1,25"), shot("e125"), ech(1.6), *attends, etat("à 1,6"), shot("e160"), ech(1), *attends, quand(lambda: not any(panes.hidden(a) for a in cols()), 2, 20), etat("revenu à 1"), shot("e100"), trop_large, cache, *attends, quand(lambda: not any(panes.hidden(a) for a in cols()), 2, 20), etat("un point trop large"), coince, rien, rien, libere, *attends, etat("caché sans raison"), outils, rien, rien, ailleurs, barre], .6)
