"""L'aperçu gardé sur le disque : le projet rouvert retrouve ses images, au point près et sans rien calculer ; une image qui a changé n'est jamais reprise. PARTIE=simple|lourd|formes|film"""
import os, sys, time, shutil; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import apercu_range as AR, footage
P = os.environ.get("PARTIE") or "simple"; NB = 12 if logiciel() else 40; LIEU = OUT + "/disque_" + P; BLEND = OUT + f"/rouvre_{P}.blend"; PNG = OUT + f"/carton_{P}.png"; shutil.rmtree(LIEU, ignore_errors=True)
def carton(c, age=0): i = bpy.data.images.new("c", 64, 64); i.generated_color = (*c, 1); i.filepath_raw, i.file_format = PNG, "PNG"; i.save(); bpy.data.images.remove(i); os.utime(PNG, (time.time() - age,) * 2)
def monte():
    AG.REPOS = 1e9; AG.reglages().apercu_dossier = LIEU; AG.reglages().apercu_disque = AG.reglages().apercu = True; PROJETS["simple" if P == "film" else P](); P == "film" and film(); carton((1, 0, 0), 99); s = S(); s.use_preview_range, s.frame_preview_start, s.frame_preview_end = True, 0, NB - 1
    with vue(): footage.add_image(bpy.context, PNG)
    if logiciel(): s.eevee.taa_samples = 4
    s.frame_set(0); recadre()
def film():
    """Une suite d'images : pour Blender, c'est une vidéo"""
    D = OUT + "/suite_rouvre"; os.makedirs(D, exist_ok=True)
    for f in range(1, NB + 1): i = bpy.data.images.new("t", 64, 64); i.generated_color = (f / NB, .5, 0, 1); i.filepath_raw, i.file_format = D + f"/v_{f:03d}.png", "PNG"; i.save(); bpy.data.images.remove(i); os.utime(D + f"/v_{f:03d}.png", (time.time() - 99,) * 2)
    with vue(): footage.add_image(bpy.context, D + "/v_001.png")
    o = bpy.context.object; o.name = "Vidéo"; o.location.x = -4; o.scale = (3, 3, 1)
def tout():
    s = S(); p = AG.plan(s)
    with AI.ailleurs(s, p[0]):
        for f, k in p[1].items():
            if k not in AG.RESERVE: AG.fait(s, p[0], f, k, AG.pleine(s))
def noms(): p = AG.plan(S()); N = AR.noms(S()); return [N.get(p[1][f]) for f in range(NB)]
def ranges(): d = AR.disque(); AG.plan(S()); return sum(d.a(n) for n in noms() if n)
def garde(): t = time.perf_counter(); tout(); C["calcul"] = time.perf_counter() - t; t = time.perf_counter(); C["noms"] = noms(); print("INFO noms en", round((time.perf_counter() - t) * 1000, 1), "ms"); C.pop("lu", 0); dit(""); ok("chaque image a un nom", all(C["noms"]), sum(map(bool, C["noms"])))
def range_():
    p, n = AG.plan(S()), 0
    while AR.une_de_plus(AG.RESERVE, S(), p) and n < 4000: n += 1; time.sleep(.005)
    AR.disque().ecrit.submit(int).result(); d = AR.disque(); K = p[1]; C["px"] = {f: pixels(AG.RESERVE.prend(K[f])) for f in range(NB)}; ok("tout est sur le disque", ranges() == NB, (ranges(), round(d.total / 1e6, 1)))
def sans_doute(q):
    def f(): AG.plan(S()); ok("aucun doute après " + q, not any(AC._doutes.values()) and noms() == C["noms"], dict(AC._doutes))
    return f
def recentre():
    with vue(): bpy.ops.view3d.view_center_camera()
def choisit():
    L = [o for o in S().objects if o.type == "MESH" and not o.hide_select]
    for o in L: o.select_set(o == L[-1])
    bpy.context.view_layer.objects.active = L[-1]
    if P == "film": o = bpy.data.objects["Vidéo"]; o.select_set(True); bpy.context.view_layer.objects.active = o
def sur_place(): S().frame_set(S().frame_current)
def enregistre():
    os.makedirs(LIEU + "/ailleurs", exist_ok=True)
    for p in (LIEU + "/ailleurs/p.blend", BLEND): bpy.ops.wm.save_as_mainfile(filepath=p); dit("enregistré"); ok("mêmes noms après l'enregistrement, " + os.path.basename(p), noms() == C["noms"])
def anime(): return next(o for o in S().objects if o.type in {"MESH", "CURVE", "FONT"} and any(True for _fc in T.curves_for(o, "location", None)))
def pousse(): AG.plan(S()); o = anime(); C["mu"] = o.name; o.location.x += .7
def pousse_vu(): AG.plan(S()); ok("un calque animé déplacé sans clé : on doute, plus de nom", any(AC._doutes.values()) and not all(noms()), (C["mu"], dict(AC._doutes)))
def ailleurs_(): S().frame_set(S().frame_current + 1)
def revenu(): AG.plan(S()); ok("l'image a changé, il est revenu à sa place : mêmes noms qu'avant", noms() == C["noms"] and not any(AC._doutes.values()), dict(AC._doutes))
def rouvre(): bpy.app.timers.register(lambda: bpy.ops.wm.open_mainfile(filepath=BLEND) and None, first_interval=.1)
def retrouve(q="rouvert"):
    def f():
        ok("mémoire vide, " + q, len(AG.RESERVE) == 0); N = noms(); dit(q); ok("mêmes noms, " + q, N == C["noms"], [i for i, (a, b) in enumerate(zip(N, C["noms"])) if a != b][:9]); r, k = AR._vie["relues"], []
        vrai, AI.prend = AI.prend, lambda *a: k.append(a[2]) or vrai(*a); t = time.perf_counter()
        try: tout()
        finally: AI.prend = vrai
        print("INFO", P, q, "relu en", round(time.perf_counter() - t, 3), "s ; calculé en", round(C["calcul"], 3)); ok("rien recalculé, " + q, not k and AR._vie["relues"] - r == len(set(N)), k); K = AG.plan(S())[1]
        ok("au point près, " + q, all((pixels(AG.RESERVE.prend(K[f])) == C["px"][f]).all() for f in range(NB)))
    return f
def deplace(): S().objects["Fond"].location.x += .3; AC.ombre()
def change(): AG.plan(S()); ok("un calque changé : d'autres noms", not set(noms()) & set(C["noms"]) and not ranges())
def fichier(): carton((0, 1, 0), 50)
def autre(): ok("le fichier d'une image a changé pendant la fermeture : rien n'est repris", len(AG.RESERVE) == 0 and not set(noms()) & set(C["noms"]) and not ranges())
def recent(): carton((0, 0, 1), -5); AR.ferme_projet(); AR._vie["carte"] = None; import bl_ext.user_default.nemo_kit.apercu_durable as DU; DU._etat["ouvert"] = time.time() - 60; ok("le fichier change sous nos yeux : pas de nom", not any(noms()), noms()[:2])
def vide_(): bpy.ops.nemo_kit.apercu_vide(); AG.plan(S()); ok("vider l'aperçu vide aussi le disque, pour cette compo", not ranges() and len(AG.RESERVE) == 0)
def eteint(): AG.reglages().apercu_disque = False; ok("éteint : plus de rangement ouvert", AR.disque() is None and AR._vie["disque"] is None)
def dit(q):
    """Pour chercher : ce qui a été lu de chaque élément, sans les numéros de séance"""
    from bl_ext.user_default.nemo_kit import apercu_fiche as AF; import json
    L, todo, X = {}, [S(), *S().objects], set()
    while todo:
        x = todo.pop()
        if x.session_uid in X or not AC.fiche(x.session_uid): continue
        X.add(x.session_uid); f = AF.fiche(x, 0, NB, mots=True); L[f"{x.bl_rna.identifier} {x.name_full}"] = [AF.PASSAGER.sub(b"", repr(m).encode()).decode() for m in f.mots]; todo.extend(f.refs)
    if "lu" in C: [print("INFO DIFFÈRE", q, k, [(a, b) for a, b in zip(L.get(k, []), v) if a != b][:3], len(L.get(k, [])), len(v)) for k, v in C["lu"].items() if L.get(k) != v]
    C["lu"] = L
W4 = [rien] * 6; ouvert = [rouvre, *W4, quand(lambda: bpy.data.filepath and S().camera, 2, 40), recadre, *W4]
lance([monte, *W4, recadre, *W4, garde, range_, recentre, rien, rien, sans_doute("la vue recentrée"), choisit, rien, rien, sans_doute("un calque choisi"), sur_place, rien, rien, sans_doute("un retour sur place"), enregistre, *W4, sans_doute("l'enregistrement"), *ouvert, retrouve(), *ouvert, deplace, rien, change, *ouvert, retrouve("rouvert encore"), rien, pousse, rien, rien, pousse_vu, ailleurs_, rien, rien, revenu, rien, vide_, garde, range_, fichier, *ouvert, autre, recent, eteint])
