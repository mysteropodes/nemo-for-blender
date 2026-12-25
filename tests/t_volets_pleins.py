"""Les colonnes de l'onglet Motion : le volet remplit toute sa zone, et la liste des canaux de l'éditeur NLA ne reste jamais ouverte. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
def colonnes(): return [a for a in W().screen.areas if a.type == "NLA_EDITOR"]
def larges(a): return {r.type: r.width for r in a.regions}
def pleine(nom):
    def f():
        for a in colonnes(): ok(nom, not a.spaces.active.show_region_channels and larges(a)["CHANNELS"] <= 1 and a.width - larges(a)["UI"] <= 2, (a.width, larges(a)))
    return f
def canaux():
    for a in colonnes():
        with bpy.context.temp_override(window=W(), screen=W().screen, area=a): a.spaces.active.show_region_channels = True
Q = [rien, rien, rien, lambda: ok("deux colonnes au départ", len(colonnes()) == 2, len(colonnes())), pleine("au départ, le volet remplit sa zone"),
     canaux, *[rien] * 8, pleine("la liste des canaux se referme, le volet reprend toute la place"), shot("fin")]
deroule(Q)
