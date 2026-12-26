"""Le mot « Compo vide » : seulement dans une timeline sans aucune ligne. Des compos posées ou un dossier replié suffisent à l'ôter ; tout timide, un autre mot le remplace."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import comp, comp_layer, folders
Q = []; pas = lambda *F: Q.extend(F); att = (rien,) * 4; D = {}; C = bpy.context; N = bpy.ops.nemo_kit; vrai, DIT = skin.text, []
VIDE, TIMIDE, NOM = "Compo vide", "Les calques timides sont masqués", "Aucun calque de ce nom"
def ecoute(x, y, s, *a, **k): DIT.append(s); return vrai(x, y, s, *a, **k)
skin.text = ecoute
def neuf():
    DIT.clear()
    for r in A("DOPESHEET_EDITOR").regions: r.tag_redraw()
def mots(): return [m for m in (VIDE, TIMIDE, NOM) if any(s.startswith(m) for s in DIT)]
def voit(n, attendu): pas(*att, neuf, *att, lambda: ok(n, bool(DIT) and mots() == attendu, (mots(), len(DIT))))
def cree():
    with vue():
        for x in [x for x in S().objects if x.type != "CAMERA"]: bpy.data.objects.remove(x)
        for x in [x for x in S().objects]: bpy.data.objects.remove(x)
    D["a"] = S().name; b = bpy.data.scenes.new("Carte"); comp.setup(b, 480, 270, 30, 2, (0, 0, 0), "2D"); b.ak_timeline = True; D["b"] = b.name; W().scene = b
def calque():
    with vue(): N.add_layer("EXEC_DEFAULT", kind="RECT"); C.object.name = "Fond"
def pose():
    W().scene = bpy.data.scenes[D["a"]]
    with vue(): [comp_layer.place(C, bpy.data.scenes[D["b"]]) for _ in range(2)]
def lignes():
    r = G("DOPESHEET_EDITOR", "WINDOW")
    with C.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=r): a, b, *_ = T.rows(C, r)
    return len(a), len(b)
pas(cree); voit("une compo sans calque : le mot est là", [VIDE])
pas(calque); voit("un calque : plus de mot", [])
def cherche(q): A("DOPESHEET_EDITOR").spaces.active.dopesheet.filter_text = q
pas(lambda: cherche("zzz")); voit("une recherche sans réponse le dit", [NOM])
pas(lambda: cherche("")); pas(lambda: (setattr(O("Fond"), "ak_shy", True), setattr(S(), "ak_shy_on", True))); voit("tout timide : la compo n'est pas dite vide", [TIMIDE])
pas(lambda: setattr(S(), "ak_shy_on", False))
def range_(): c = folders.new(C, [O("Fond")], "Lot"); c.ak_ouvert = False
def lot():
    with vue(): range_()
pas(lot); voit("un dossier replié : pas de mot", [])
pas(pose); pas(*att, lambda: ok("deux compos posées, aucune ligne de calque", S().name == D["a"] and lignes() == (0, 2), (S().name, lignes()))); voit("seulement des compos posées : pas de mot", []); pas(shot("poses"))
pas(lambda: setattr(skin, "text", vrai))
deroule(Q, .18)
