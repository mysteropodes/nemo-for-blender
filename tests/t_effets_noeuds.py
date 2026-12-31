"""Un effet posé sur un calque d'effets n'ajoute pas des milliers de nœuds à la compo : Blender relit tout l'arbre à chaque nœud, et se figeait plusieurs minutes. Rien ne reste quand on l'enlève"""
import sys, os, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_pile
C = bpy.context; compo(320, 180, (.02, .02, .02)); bpy.ops.nemo_kit.add_layer(kind="RECT", color=(.9, .3, .1)); bpy.ops.nemo_kit.add_layer(kind="ADJUST"); o = C.object
avant = len(bpy.data.node_groups); L = {}
for k in [k for k in fx.FX if fx_pile.fits(o, k)]:
    t = time.perf_counter()
    try: fx.add(C, o, k)
    except Exception as x: print("DIT", k, x); continue
    g = sc.compositing_node_group; G = {id(g): g} if g else {}; G.update({n.node_tree.as_pointer(): n.node_tree for n in (g.nodes if g else ()) if getattr(n, "node_tree", None)})
    L[k] = max((len(x.nodes) for x in G.values()), default=0), round(time.perf_counter() - t, 2); C.view_layer.objects.active = o; bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=fx.stack(o)[-1][0])
gros = sorted(L.items(), key=lambda q: -q[1][0]); print("MESURE", gros[:8], "les plus longs", sorted(L.items(), key=lambda q: -q[1][1])[:6])
ok("aucun arbre de plus de 750 nœuds", len(L) > 100 and gros[0][1][0] < 750, (len(L), gros[0]))
ok("rien ne reste une fois les effets enlevés", len(bpy.data.node_groups) <= avant, (avant, [g.name for g in bpy.data.node_groups])); print("FIN")
