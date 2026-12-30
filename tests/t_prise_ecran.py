"""Enregistrer une voix : le vrai déroulé dans la fenêtre, avec un micro joué par l'essai (AK_MICRO=1 : le vrai micro de la machine). Ce faux micro dit l'heure : on peut donc vérifier que ce qui a été dit sur une image s'entend sur cette image"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import micro, prise_ui, son_propre, tl_places as L_
VRAI = os.environ.get("AK_MICRO") == "1"
D0 = time.perf_counter(); M = {"vus": [], "ferme": 0}
class Faux(micro.Prise):
    """Une rampe : chaque échantillon vaut l'instant où il a été dit, au centième de millième. Les paquets arrivent en retard, comme ceux d'un vrai micro"""
    def __init__(self, faute=None): super().__init__(); self.a = time.perf_counter() + .3; self.panne = faute
    def etat(self):
        t = time.perf_counter()
        if self.panne and self.n > micro.RATE * self.panne: raise micro.Muet("Micro débranché pour l'essai")
        while self.a + (self.n + micro.BLOC) / micro.RATE < t - .004:
            q = self.a + (self.n + np.arange(micro.BLOC)) / micro.RATE - D0
            self.recoit((q / 100 * 32767).astype("<i2").tobytes())
        return super().etat()
    def ferme(self): M["ferme"] += 1
if not VRAI: micro.ecoute = lambda p="": Faux(M.get("panne"))
def suit(s, *_a): M["vus"].append((s.frame_current, time.perf_counter()))
bpy.app.handlers.frame_change_post.append(suit)
etat = prise_ui._etat
def debut():
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "projet.blend"))
    for o in list(bpy.data.objects):
        if not o.get("ak_camera"): bpy.data.objects.remove(o)
    with vue():
        N = bpy.ops.nemo_kit; N.comp_settings(preset="16_9", fps=25, seconds=4, color=(.02, .03, .05), mode="2D")
        N.add_layer(kind="RECT"); bpy.context.object.name = "Carré"; O("Carré").keyframe_insert("location", frame=0); S().frame_set(20); S().sync_mode, S().use_audio = "NONE", True; bpy.ops.ed.undo_push(message="Départ")
def commence(**k):
    def f():
        M["vus"].clear(); M["avant"] = {o.name for o in S().objects}; M["n"] = M["ferme"]; M["seul"] = S().sync_mode == "NONE"
        with vue(): bpy.ops.nemo_kit.voix("EXEC_DEFAULT", **{"compte": 0, **k})
    return f
def neuf(): return next((o for o in S().objects if o.name not in M["avant"]), None)
def decale(o):
    """De combien d'images la voix est en avance ou en retard sur ce que la compo montrait"""
    x, r = son_propre.lit(bpy.path.abspath(o["ak_son"])); f0 = round(o["ak_start"])
    V = [(f, t) for f, t in M["vus"] if f > f0]; vrai = min(t - (f - f0) / 25 for f, t in V)      # l'instant où l'image f0 a commencé
    return (float(x[r // 2:r, 0].mean()) * 100 + D0 - vrai - .75) * 25 if len(x) >= r else 99
fini = quand(lambda: not etat and not prise_ui._trouve and neuf() is not None, 3)
def rendu(): return S().sync_mode == ("NONE" if neuf() is None and M.get("seul") else "FRAME_DROP") and S().use_audio and not W().screen.is_animation_playing
at = [rien] * 3
def verifie(nom, f0, long):
    def f():
        o = neuf(); q = son_propre.lit(bpy.path.abspath(o["ak_son"]))[0] if o else []
        ok(nom + " : un calque de son, à la bonne image", o is not None and T.span_of(o, S())[0] == f0, o and T.span_of(o, S())); ok(nom + " : de la bonne longueur", abs(len(q) / micro.RATE - long) < .12, (len(q) / micro.RATE, long))
        if not VRAI and long > 1: ok(nom + " : ce qui a été dit sur une image s'entend sur cette image", abs(decale(o)) < 1, round(decale(o), 2))
        ok(nom + " : la compo est rendue comme elle était, le micro fermé", rendu() and S().frame_current == f0 and (VRAI or M["ferme"] == M["n"] + 1), (S().sync_mode, S().use_audio, S().frame_current))
    return f
Q = [esc, rien, debut, *at,
     # jusqu'à la fin de la compo : elle s'arrête seule
     commence(), quand(lambda: etat.get("quoi") == "PRISE"), *[rien] * 6, lambda: ok("pendant la prise, la compo se lit et se tait", W().screen.is_animation_playing and not S().use_audio and S().frame_current > 20, S().frame_current), shot("pendant"), fini, *at, verifie("jusqu'à la fin", 20, 80 / 25), shot("calque"),
     lambda: ok("le fichier est à côté du projet", os.path.dirname(neuf()["ak_son"]) == os.path.join(OUT, "Voix"), neuf()["ak_son"]),
     lambda: M.update(p=neuf()["ak_son"]), lambda: touche("Z", "DOPESHEET_EDITOR", oskey=True), *at, *at, lambda: ok("une annulation retire le calque, pas le fichier", neuf() is None and os.path.isfile(M["p"])),
     # Espace garde ce qui est dit
     lambda: S().frame_set(10), commence(compte=3), quand(lambda: etat.get("quoi") == "COMPTE"), lambda: ok("le compte à rebours ne lit pas encore", not W().screen.is_animation_playing and S().frame_current == 10), shot("compte"), quand(lambda: etat.get("quoi") == "PRISE" and etat["duree"] > 1.5), lambda: M.update(d=etat["duree"]), lambda: touche("SPACE"), fini, *at,
     lambda: ok("Espace : la prise s'arrête là", M["d"] - .1 <= len(son_propre.lit(neuf()["ak_son"])[0]) / micro.RATE < M["d"] + .7 and T.span_of(neuf(), S())[0] == 10 and (VRAI or abs(decale(neuf())) < 1), (T.span_of(neuf(), S()), VRAI or round(decale(neuf()), 2))), lambda: ok("une nouvelle prise n'écrase pas l'autre", neuf()["ak_son"] != M["p"] and os.path.isfile(M["p"])),
     # Échap jette
     commence(), quand(lambda: etat.get("quoi") == "PRISE"), *at, esc, *at, *at, lambda: ok("Échap : rien n'est gardé", not etat and neuf() is None and rendu() and S().frame_current == 10 and (VRAI or M["ferme"] == M["n"] + 1), (dict(etat), neuf(), S().sync_mode, S().use_audio, S().frame_current, M["ferme"], M["n"])),
     # sans lire la compo, et nettoyée
     commence(lit=False, nettoie=True), quand(lambda: etat.get("quoi") == "PRISE" and etat["duree"] > 1), lambda: ok("sans lire la compo", not W().screen.is_animation_playing and S().frame_current == 10), lambda: touche("RET"), fini, *at,
     lambda: ok("nettoyée dès la fin, la prise d'origine gardée", son_propre.propre(neuf()) and os.path.isfile(son_propre.vrai(neuf())) and son_propre.vrai(neuf()) != neuf()["ak_son"], neuf()["ak_son"]), shot("proprietes"),
     # débranché en route ; aucun micro
     *([] if VRAI else [lambda: M.update(panne=1.2), commence(lit=False), fini, *at, lambda: ok("micro débranché : ce qui est dit est gardé", neuf() is not None and .7 < len(son_propre.lit(neuf()["ak_son"])[0]) / micro.RATE < 1.6), lambda: setattr(micro, "ecoute", lambda p="": (_ for _ in ()).throw(micro.Muet(micro.SANS))),
      commence(), *at, lambda: ok("aucun micro : un message, et rien ne change", not etat and neuf() is None and rendu(), (dict(etat), neuf(), S().sync_mode))]),
     # nettoyer dans la fenêtre, avec l'avancement
     lambda: T.pick(bpy.context, [o for o in S().objects if o.get("ak_son")][:1]), lambda: M.update(o=bpy.context.object, p=bpy.context.object["ak_son"])]
def ouvre():
    with vue(): bpy.ops.nemo_kit.son_net("INVOKE_DEFAULT")
Q += [ouvre, *at, shot("reglages"), lambda: touche("RET"), quand(lambda: M["o"]["ak_son"] != M["p"], 2), lambda: ok("la fenêtre des réglages, validée au clavier", son_propre.propre(M["o"]), M["o"]["ak_son"]), shot("nettoye")]
def ouvre_regle():
    with vue(): bpy.ops.nemo_kit.son_regle("INVOKE_DEFAULT")
    from bl_ext.user_default.nemo_kit import son_net_ui as N; M["vrai"], N.essaie = N.essaie, lambda o, s, *q: M.update(essai=(o, *q))
def ecoute_finie():
    from bl_ext.user_default.nemo_kit import son_net_ui as N; N.essaie = M["vrai"]; ok("« Écouter » essaie ces réglages, avec le nettoyage du calque", M.get("essai") and M["essai"][0] == M["o"] and tuple(M["essai"][1]) == tuple(M["o"]["ak_net"]) and M["essai"][2] is None, M.get("essai"))
Y = 756 if bpy.app.version >= (5, 3, 0) else 505      # Blender 5.2 ouvre cette fenêtre plus bas
Q += [ouvre_regle, *at, shot("timbre"), lambda: ev(776, Y), rien, lambda: ev(777, Y), rien, lambda: clic(777, Y), rien, rien, ecoute_finie, lambda: touche("RET"), *at, lambda: ok("régler, tout à zéro : le nettoyage reste", son_propre.propre(M["o"]) and "ak_net" in M["o"] and "ak_regle" not in M["o"])]
def dialogue():
    with vue(): bpy.ops.nemo_kit.voix("INVOKE_DEFAULT")
Q += [dialogue, *at, shot("fenetre_voix"), esc]
deroule(Q)
