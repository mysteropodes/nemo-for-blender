"""Le panneau Projet à toutes les échelles d'interface : la barre des filtres reste sous le champ Rechercher. Blender arrondit la taille de ses boutons, l'écart grandissait avec la hauteur du volet. Vraie fenêtre."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bl_ext.user_default.nemo_kit import case_bouton, panes, peek, projet_dessin as D, projet_zones as Z_, shortcuts
pan = lambda: G("NLA_EDITOR", "UI"); X = {}
def echelle(v):
    def f(): bpy.context.preferences.view.ui_scale = v; panes.show(bpy.context, "Projet", "L")
    return f
def mesure(v):
    """Ce qui reste au volet, une fois ôtées la fiche et la liste : la ligne de recherche et ses marges, en points"""
    def f():
        r = pan(); q, u = peek.panel(r, "AK_PT_project"), bpy.context.preferences.system.ui_scale; X[v] = (q[5] - q[2] - D.CARD * u - D.need[r.as_pointer()]) / u
        haut, puce = q[5] - (D.CARD + 8) * u - case_bouton.case(), Z_.box(r, "CHIP", "ALL")
        ok(f"à {v} : les filtres sont sous le champ", puce and puce[3] <= haut + 1 and abs(X[v] - X[1.0]) < 5, (round(u, 3), case_bouton.case(), {k: round(x, 1) for k, x in X.items()}, puce and round(puce[3]), round(haut), r.height))
    return f
Q = [esc, *[rien] * 4]
for v in (1.0, 1.29, 1.1, 1.24, 1.5): Q += [echelle(v), *[rien] * 8, mesure(v), shot(f"echelle_{v}")]
deroule(Q)
