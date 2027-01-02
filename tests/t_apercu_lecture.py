"""Lire l'aperçu : vitesse, boucle, son, arrêts, mémoire trop petite, changement pendant la lecture, compo, projet et fenêtre fermés"""
import os, sys, time, wave, struct, math; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import footage, comps, au_calme
def bip():
    p = OUT + "/bip.wav"
    with wave.open(p, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i * .05) * (1 if i % 24000 < 4800 else 0))) for i in range(48000 * 5)))
    return p
def monte(): SON.FORT[0] = 0.0; AG.reglages().apercu = True; AG.REPOS = 1e9; simple(50); S().frame_set(0); recadre()
def son():
    with vue(): footage.add_sound(bpy.context, bip())
def joue(): C["t"] = time.perf_counter(); AL.joue(bpy.context); C["vu"] = []
def suis():
    if AL.en_lecture(): C["vu"].append((time.perf_counter(), AL.image(), AL._lit.get("horloge") is not None, bool(AL._lit.get("horloge") and AL._lit["horloge"].main)))
def etat(q): return lambda: print("INFO", q, "lecture", AL.en_lecture(), "image", S().frame_current, AL.dernier, "vus", [(round(t - C["t"], 2), f, h, m) for t, f, h, m in C["vu"]][:40:4], flush=True)
def juste(q, son=False):
    """L'image montrée est celle de l'heure, à une image près, tout du long"""
    def f():
        V = [v for v in C["vu"] if v[2]]; E = [((v[1] - V[0][1]) - (v[0] - V[0][0]) * 25 + 25) % 50 - 25 for v in V]
        vite("à l'heure, " + q, len(V) > 5 and max(map(abs, E)) < 2.5, (len(V), [round(e, 1) for e in E][::5]))
        joue_ = all(v[3] for v in V)
        if son and not joue_ and logiciel(): print("A PART le son joue, " + q, "| pas de sortie son sur cette machine", flush=True)
        else: ok("le son joue, " + q, joue_ == son, son)
    return f
def stop(): C["der"] = AL.image(); AL.joue(bpy.context)
def reste(): ok("arrêt sur l'image montrée", S().frame_current == AL.dernier["f"] and not AL.en_lecture(), (S().frame_current, AL.dernier)); vite("arrêt tout de suite", abs(S().frame_current - C["der"]) <= 1, (S().frame_current, C["der"]))
def aucune(): vite("aucune image sautée", AL.dernier["sautees"] == 0, AL.dernier)
def souris(): w = W(); r = G("VIEW_3D", "WINDOW"); w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=r.x + 300 + len(C["vu"]) % 7, y=r.y + 200)
def touche_(k): w = W(); r = G("VIEW_3D", "WINDOW"); w.event_simulate(type=k, value="PRESS", x=r.x + 300, y=r.y + 200); w.event_simulate(type=k, value="RELEASE", x=r.x + 300, y=r.y + 200)
def va(f): return lambda: S().frame_set(f)
def vide_(): bpy.ops.nemo_kit.apercu_vide(); ok("vidé", len(AG.RESERVE) == 0 and AG.RESERVE.total == 0)
def petite(): AG.reglages().apercu_memoire = 128; AG.RESERVE.limite = int(2.6e6 * 12); C["lim"] = AG.limite; AG.limite = lambda: None
def grande(): AG.limite = C["lim"]; AG.reglages().apercu_memoire = 1024
def change(): S().objects["Carré"].location.y = 1; S().objects["Fond"].scale.x *= .9
def compo2():
    C["un"] = S().name
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
def rien_ne_reste(q): return lambda: (ok("plus rien ne se lit, " + q, not AL.en_lecture() and not AG._vie["lit"] and not au_calme.lecture()), etat(q)())
S_ = lambda n: [suis] * n
# ---------- le bouton : le clic qui arrête la lecture arrive ensuite à lui
def bouton_(): k = bpy.context.window_manager.keyconfigs.addon.keymaps.new(name="3D View", space_type="VIEW_3D"); C["bouton"] = k, k.keymap_items.new("nemo_kit.apercu_joue", "LEFTMOUSE", "RELEASE", any=True, head=True)
def sans_bouton(): C["bouton"][0].keymap_items.remove(C["bouton"][1])
def clique(v, dx=0): return lambda: (lambda r: ev(r.x + 300 + dx, r.y + 200, "LEFTMOUSE", v) if v else ev(r.x + 300 + dx, r.y + 200))(G("VIEW_3D", "WINDOW"))
def lit_(q, oui): return lambda: ok(q, AL.en_lecture() == oui, AL.en_lecture())
BOUTON = [bouton_, clique(None), clique("PRESS"), clique("RELEASE"), rien, rien, lit_("le bouton lance la lecture", True), *S_(4), clique("PRESS"), rien, clique("RELEASE"), *[rien] * 25, lit_("le même bouton l'arrête, et elle ne repart pas", False), clique("PRESS"), rien, clique("RELEASE"), rien, rien, lit_("un clic de plus la relance", True), stop, rien, rien, sans_bouton]
# ---------- le départ n'attend pas : ce qui reste à relire l'est en lisant
def lourde(): C["fiche"] = AC.apercu_fiche.fiche; C["lus"] = 0; AC.ombre(); AC.apercu_fiche.fiche = lambda *a: (time.sleep(.02), C.update(lus=C["lus"] + 1), C["fiche"](*a))[2]
def part_(): AC.ombre(); C["lus"] = 0; t = time.perf_counter(); AL.joue(); C["depart"] = C["lus"]; print("INFO départ", round((time.perf_counter() - t) * 1000), "ms", C["lus"], "fiches", flush=True); ok("le départ ne relit rien", not C["lus"] and AL.en_lecture(), C["lus"])
def verifie(): ok("et tout se vérifie en lisant", C["lus"] > 0 and not AC.en_cours() and AL.en_lecture(), C["lus"]); AC.apercu_fiche.fiche = C["fiche"]
def cache_(): o = next(o for o in S().objects if o.type not in {"CAMERA", "LIGHT"}); AC.ombre(); C["o"] = o, o.ak_visible; C["cles"] = dict(carte())
def en_douce():
    with AC.muet(): C["o"][0].ak_visible = not C["o"][1]
    AL.joue()
def vu_(): ok("un changement que Blender n'a pas dit se voit en lisant", AL.en_lecture() and AL._lit["cles"][1] != C["cles"])
def remet_(): C["o"][0].ak_visible = C["o"][1]
LOURDE = [va(0), remplis, rien, lourde, part_, quand(lambda: not AC.en_cours(), 1, 100), verifie, stop, rien, rien, cache_, en_douce, quand(lambda: not AC.en_cours() and AL._lit.get("cles") and AL._lit["cles"][1] != C["cles"], 1, 100), vu_, stop, rien, rien, remet_, rien, vide_]
lance([monte, *[rien] * 5, remplis, joue, *S_(3), lambda: ok("les panneaux savent que ça lit", AL.en_lecture() and au_calme.lecture()), *S_(27), etat("sans son"), stop, rien, rien, reste, aucune, juste("sans son"), va(7), rien, joue, *S_(8), lambda: touche_("ESC"), rien, rien, rien, lambda: ok("Échap revient", S().frame_current == 7 and not AL.en_lecture(), S().frame_current),
       joue, *S_(5), lambda: touche_("SPACE"), rien, rien, rien, lambda: ok("Espace arrête ici", S().frame_current != 7 and not AL.en_lecture(), S().frame_current), joue, *[g for _ in range(12) for g in (souris, suis)], stop, rien, rien, aucune, juste("souris qui bouge"),
       *BOUTON, *LOURDE, va(0), remplis, rien,
       son, rien, rien, va(0), remplis, joue, *S_(30), etat("avec son"), stop, rien, rien, reste, aucune, juste("avec son", True),
       vide_, va(0), joue, *S_(25), etat("en calculant"), stop, rien, rien, lambda: vite("tout s'est calculé en passant", AL.dernier["calculees"] > 20 and AL.dernier["sautees"] == 0, AL.dernier), 
       petite, vide_, va(5), joue, *S_(25), etat("petite mémoire"), lambda: ok("sous la limite", AG.RESERVE.total <= AG.RESERVE.limite, (AG.RESERVE.total, AG.RESERVE.limite)), stop, rien, rien, lambda: ok("lit ce qui tient, à partir de la tête", AL.dernier["a"] == 5 and 5 < AL.dernier["b"] < 49, AL.dernier), grande,
       va(0), remplis, joue, *S_(5), change, quand(lambda: AL._lit.get("calculees"), 1, 300), *S_(4), etat("changée en lisant"), lambda: ok("un changement pendant la lecture se voit", AL.en_lecture() and AL._lit["calculees"] > 0, AL._lit.get("calculees")), stop, rien, rien,
       joue, *S_(4), compo2, rien, rien, rien, rien_ne_reste("autre compo"), lambda: setattr(W(), "scene", bpy.data.scenes[C["un"]]), rien, rien, vide_, joue, quand(lambda: "part" in AL._lit, 1, 100), lambda: ok("la compo se calculait", "part" in AL._lit), lambda: bpy.ops.wm.read_homefile(use_empty=False), rien, rien, rien, lambda: (ok("plus rien ne se lit, autre projet", not AL.en_lecture() and not AG._vie["lit"] and len(AG.RESERVE) == 0, len(AG.RESERVE)), ok("les changements s'entendent de nouveau", AC._etat["muet"] == 0, AC._etat["muet"]))], .1)
