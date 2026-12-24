"""Un projet fait avec Kease, ouvert sur une machine qui ne l'a pas : sa zone se referme, la timeline reprend la place ; Kease revenu, sa zone aussi. Un faux Kease suffit : seul compte son éditeur"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *
fin = [calme(), *att]
class Faux(bpy.types.NodeTree): bl_idname, bl_label, bl_icon = kease.TREE, "Kease", "NODETREE"
def coche(on): return lambda: (bpy.utils.register_class if on else bpy.utils.unregister_class)(Faux)

def sauve(): p = OUT + "/kease.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); R["p"] = p
def rouvre(): bpy.ops.wm.open_mainfile(filepath=R["p"], load_ui=True)
def noms(): return sorted(Z.zones(W().screen))
def va(n): return [fais("layout", do="LOAD", name=n), *fin]
def seul(q): return v(q, lambda: (Zo("KEASE") is None and Zo("TIME#2") is None and pareil() and larges() and tuple(noms()) == ("L", "R", "TIME", "VIEW"), noms()))
Q = [calme(), esc, coche(True), *va("@animation"), *va("@standard"), fais("layout", do="RESET"), *fin, v("avec Kease : sa zone est là", lambda: (Zo("KEASE") is not None and pareil(), noms())), sauve,
     coche(False), *att, rouvre, *fin, *fin, *att, seul("sans lui, le projet rouvert : sa zone se referme"), shot("sans"),
     *va("@animation"), v("une autre disposition", lambda: (pareil() and Zo("KEASE") is None, noms())), *va("@standard"), seul("de retour à Standard"),
     coche(True), *va("@animation"), *va("@standard"), v("Kease revenu : sa zone aussi", lambda: (Zo("KEASE") is not None and pareil(), noms())), v("dessin sans erreur", lambda: (not skin._error, skin._error))]
if kease.there(): print("RESULTAT ok  Kease est installé ici : rien à essayer\nFIN", flush=True); os._exit(0)
deroule(Q, .07)
