"""Avec fenêtre : rendre à plusieurs, à la souris. L'invité prête son ordinateur dans le panneau « À plusieurs », l'hôte coche « Rendre avec les ordinateurs prêtés » dans la file et lance ; chacun voit où ça en est. Deux Blender"""
import sys, os, json, subprocess; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from ecran import ok as _ok
import porte
from bl_ext.user_default.nemo_kit import docking, panes, partage_session as PS, renders, rendu_fond as F, rendu_partage as RP, rendu_partage_invite as RI
ANA = "INVITE" not in sys.argv; D = os.path.join(OUT, "rendu_partage_duo"); N = bpy.ops.nemo_kit; P = {}; B = []; MORT = lambda: bool(B) and B[0].poll() is not None
def ok(n, c, i=""): _ok(("" if ANA else "chez l'invité : ") + n, c, i if not c else "")
def dit(n, f=lambda: 1):
    def g():
        p = os.path.join(D, n); q = open(p + ".part", "w", encoding="utf-8"); q.write(json.dumps(f())); q.close(); os.replace(p + ".part", p)
    return g
def lu(n): return json.load(open(os.path.join(D, n), encoding="utf-8"))
def att(n): return quand(lambda: os.path.exists(os.path.join(D, n)) or MORT(), 1, 1500)
def pause(s):
    k = [0]
    def f(): k[0] = k[0] or time.time(); return None if time.time() - k[0] > s else ATTENDS
    return f
def zone(k):
    """La région où ce volet se montre"""
    for a in W().screen.areas:
        for r in a.regions if a.type == "NLA_EDITOR" else ():
            if r.type == "UI" and r.width > 1:
                with bpy.context.temp_override(window=W(), area=a, region=r):
                    if panes.side(bpy.context) == docking._where.get(k): return a, r
def sous(a, r):
    """Le bouton sous la souris : sa commande, ou le réglage qu'il change"""
    wm = bpy.context.window_manager; wm.clipboard = ""
    for f in (bpy.ops.ui.copy_python_command_button, bpy.ops.ui.copy_data_path_button):
        try:
            with bpy.context.temp_override(window=W(), area=a, region=r): f()
        except RuntimeError: pass
        if wm.clipboard: return wm.clipboard
    return ""
def clique(mot, k):
    """Descend dans le volet k jusqu'au bouton cherché, et clique dessus pour de vrai"""
    q = {}
    def f():
        a, r = zone(k); q.setdefault("y", r.y + r.height - 6); x = r.x + r.width // 2
        if q.get("bas"): ev(x, q["y"], "LEFTMOUSE", "RELEASE"); return None
        if q.pop("vise", None) and mot in sous(a, r): ev(x, q["y"], "LEFTMOUSE", "PRESS"); q["bas"] = True; return ATTENDS
        q["y"] -= 7
        if q["y"] < r.y + 4: ok(f"le bouton {mot} se voit", False); return None
        ev(x + q["y"] % 2, q["y"]); q["vise"] = True; return ATTENDS
    return f
def devant_(k): return lambda: docking.montre(k)
def debut():
    N.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=4, color=(.07, .08, .11), mode="2D"); S().eevee.taa_render_samples = 16
    for k, n, x in (("RECT", "Carte", -1.5), ("ELLIPSE", "Soleil", 1.5)): N.add_layer(kind=k); q = bpy.context.object; q.name = n; q.location.x = x; q.keyframe_insert("rotation_euler", frame=0); q.rotation_euler.z = 2; q.keyframe_insert("rotation_euler", frame=99)
    bpy.context.preferences.view.render_display_type = "NONE"; bpy.ops.ed.undo_push(message="départ")
def op(f):
    def g():
        with vue(): f()
    return g
def file():
    renders.add(S(), D + "/film", "PRORES"); S().ak_rendus[0].moteur = "BLENDER"
def deux(): return F.LOTS and isinstance(F.LOTS[0], RP.Commun) and F.LOTS[0].plan and len(F.LOTS[0].plan.compte()) == 2
def pendant():
    ok("les deux machines rendent en même temps", deux(), F.LOTS and F.LOTS[0].lignes()); P["l"] = F.LOTS and F.LOTS[0]
def bilan():
    n = P["l"].plan.compte(); ok("chacune en a fait, et cent en tout", len(n) == 2 and sum(n.values()) == 100, n); ok("le film est là, la file le dit", os.path.isfile(D + "/film.mov") and [q.state for q in S().ak_rendus] == ["DONE"], [(q.state, q.path) for q in S().ak_rendus]); ok("qui a rendu quoi se lit encore", all(x in RP.DIT["bilan"] for x in ("Ana", "Ben")), RP.DIT)
A_ = [esc, rien, op(debut), pause(1), lambda: PS.partage("Ana", box=False), pause(.5), lambda: dit("code", lambda: PS.ouverte().codes["modifier"])(), devant_("AK_PT_queue"), op(file), pause(1), shot("hote_avant"), lambda: ok("sans ordinateur prêté, rien à cocher", not RP.voulu() and not RP.prets(PS.ouverte())),
      att("prete"), quand(lambda: RP.prets(PS.ouverte()), 2), rien, clique("ak_rendu_partage", "AK_PT_queue"), rien, lambda: ok("la case est cochée, à la souris", RP.voulu()), clique("do='RUN'", "AK_PT_queue"), pause(.5), lambda: ok("le rendu est parti", len(F.LOTS) == 1 and isinstance(F.LOTS[0], RP.Commun), (F.LOTS, RP.DIT)),
      quand(deux, 1, 1500), pendant, rien, shot("hote_pendant"), devant_("AK_PT_partage"), rien, rien, shot("hote_partage"), devant_("AK_PT_queue"), quand(lambda: not F.LOTS, 2, 2500), rien, bilan, shot("hote_fini"), dit("fin"), quand(lambda: os.path.exists(os.path.join(D, "sorti")) or MORT(), 1, 600)]
B_ = [esc, rien, att("code"), lambda: PS.entre("Ben", lu("code")), quand(lambda: PS.ouverte() is not None and PS.ouverte().etat is not None, 3, 1500), pause(1), devant_("AK_PT_partage"), pause(1), shot("invite_avant"), clique("rendu_prete", "AK_PT_partage"), rien, lambda: ok("un clic prête l'ordinateur", RI.PRETE[0] is PS.ouverte()), dit("prete"),
      quand(lambda: RI.ICI and RI.ICI[0].donnees > 2, 1, 2500), lambda: (P.update(d=RI.ICI[0].d), ok("il rend des images pour l'autre", os.path.isdir(P["d"]))), rien, shot("invite_pendant"), op(lambda: N.add_layer(kind="RECT")), lambda: ok("et l'on continue à travailler", bpy.context.object is not None and bool(PS.ouverte())),
      att("fin"), quand(lambda: not RI.ICI, 2, 200), lambda: ok("il n'en reste rien chez lui", not RI.ICI and not os.path.exists(P["d"])), clique("rendu_prete", "AK_PT_partage"), rien, lambda: ok("un clic le reprend", RI.PRETE[0] is None), dit("sorti"), pause(1)]
if ANA:
    os.makedirs(D, exist_ok=True); [os.remove(os.path.join(D, f)) for f in os.listdir(D) if os.path.isfile(os.path.join(D, f))]; i = sys.argv.index("--python"); B.append(subprocess.Popen([*sys.argv, "--", "INVITE"], env={**os.environ, "DISPLAY": os.environ.get("AK_ECRAN2", os.environ.get("DISPLAY", ""))}))      # AK_ECRAN2 : un second écran, pour que les captures ne se couvrent pas
def secours():
    if MORT() and not os.path.exists(os.path.join(D, "sorti")): print("ECHEC l'autre s'est arrêté", flush=True); os._exit(1)
    return 1
bpy.app.timers.register(secours, persistent=True); deroule(A_ if ANA else B_)
