"""Travailler à plusieurs dans le bac à sable d'Edit, à trois : montages, cartes, notes, flèches et zones arrivent chez tous, avec leurs fichiers ; au hasard et sans s'attendre, tout le monde finit pareil ; Ctrl+Z ne défait que le sien ; un message piégé est refusé. Trois Blender"""
import sys, os, random, subprocess, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import porte
from bl_ext.user_default.nemo_kit import comp_layer, edit_clips as ec, edit_plan as plan, edit_range as er, partage_bac as B, partage_bac_sur as BS, partage_empreinte as E, partage_messages as PM, partage_session as PS
QUI = next((x for x in ("BEN", "ZOE") if x in sys.argv), "ANA"); D = os.path.join(OUT, "bac_trois"); TOUS = ("ANA", "BEN", "ZOE")
def tourne(t, cond=None):
    fin, veille = time.time() + t, 0
    while time.time() < fin:
        PS._horloge(); time.sleep(.01)
        if time.time() - veille > .3: veille = time.time(); comp_layer.settle(bpy.context.scene)
        bpy.context.view_layer.update()
        if os.path.exists(os.path.join(D, "mort")): os._exit(1)
        if cond and cond(): return True
    return cond() if cond else True
def dit(n, x="1"):
    p = os.path.join(D, n); f = open(p + ".part", "w", encoding="utf-8"); f.write(x); f.close(); os.replace(p + ".part", p)
def lu(n, t=90):
    p = os.path.join(D, n)
    if not tourne(t, lambda: os.path.exists(p)): raise RuntimeError("rien reçu : " + n)
    return open(p, encoding="utf-8").read()
def _mort(*a):
    import traceback; traceback.print_exception(*a); print("RESULTAT ECHEC arrêt", QUI, a[1], flush=True); dit("mort"); os._exit(1)
sys.excepthook = _mort
def ensemble(n, x="1"): dit(n + QUI, x); return {q: lu(n + q) for q in TOUS}
def montre(x): return x[E.PART] if isinstance(x, bpy.types.Scene) else er.nom(x)
def vu():
    """Le plan, sans regarder l'ordre des listes"""
    er.oublie(); d = er.lis(); return repr({o["id"]: (sorted(o.items()), montre(x) if (x := er.cible(o["id"])) else None) for L in plan.GENRES.values() for o in d[L]})
def dico(s): return dict(sorted(eval(s).items()))
def pareils(n):
    ensemble("fini " + n); tourne(4); V = ensemble(n, vu()); a = dico(V["ANA"])
    if QUI == "ANA":
        for q in ("BEN", "ZOE"): b = dico(V[q]); ok(f"{n} : Ana et {q} ont le même bac à sable", a == b, [(i, a.get(i), b.get(i)) for i in {**a, **b} if a.get(i) != b.get(i)][:3])
    return a
def pas(n): er.ecris(); bpy.ops.ed.undo_push(message=n)
def note(x, t): d = er.lis(); q = {"id": plan.neuf(d, "n"), "x": x, "y": 0, "w": 150, "h": 84, "t": t}; d["notes"].append(q); return q["id"]
def par(t): return next((o for o in er.lis()["notes"] if o["t"] == t), None)
def film(nom, c):
    p = os.path.join(D, nom); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={c}:s=64x36:r=25:d=1", "-pix_fmt", "yuv420p", p], check=True); return bpy.data.images.load(p)
if QUI == "ANA":
    os.makedirs(D, exist_ok=True); [os.remove(os.path.join(D, f)) for f in os.listdir(D)]
    compo(640, 360); S = bpy.context.scene; S.name = "Ouverture"; er.montage(S, 0, 0); er.carte(film("rouge.mp4", "red"), 400, 0); note(0, "départ"); pas("plan"); tourne(.1); ses = PS.partage("Ana", box=False); dit("code", ses.codes["modifier"])
    autres = [subprocess.Popen([bpy.app.binary_path, "--background", "--python", os.path.abspath(__file__), "--", q]) for q in ("BEN", "ZOE")]
else: tourne(.5); PS.entre(QUI, lu("code")); tourne(60, lambda: PS.ouverte() is None or PS.ouverte().bac is not None)
ensemble("la "); ok(f"{QUI} : les trois sont là", tourne(10, lambda: len(PS.ouverte().gens) == 3)); s = PS.ouverte()
a = pareils("à l'arrivée"); ok(f"{QUI} : le plan de départ est là", len(a) == 3, a)
# chacun ajoute en même temps, avec un fichier que les autres n'ont pas, et un montage neuf
note(len(QUI) * 10, "note de " + QUI); er.carte(film(QUI + ".mp4", {"ANA": "green", "BEN": "blue", "ZOE": "white"}[QUI]), 100, 300)
n = ec.nouveau(bpy.data.scenes["Ouverture"], "Essai " + QUI); n.name = "Essai " + QUI; er.montage(n, 500, 100 * TOUS.index(QUI)); pas("ajouts"); tourne(8)
a = pareils("ajouts"); ok(f"{QUI} : trois notes, trois montages et trois cartes de plus", len(a) == 12, len(a)); ok(f"{QUI} : les fichiers des autres sont arrivés", all(os.path.isfile(er.chemin(er.cible(k["id"]))) for k in er.lis()["cartes"]))
# des flèches, puis on se dispute le même élément
if QUI != "ANA": e = {er.cible(o["id"]).name: o["id"] for o in er.lis()["edits"]}; plan.Plan(er.lis(), {}, {}, {}).relier(e["Ouverture"], e["Essai " + QUI], "iris", .8); pas("flèche")
par("départ").update(x=1000 + TOUS.index(QUI)); pas("dispute"); a = pareils("dispute"); ok(f"{QUI} : les deux flèches sont là", sum(i[0] == "l" for i in a) == 2)
# tenir : les autres le voient bouger ; remis à sa place, il y revient chez tous
i = par("départ")["id"]; ou = par("départ")["x"]
if QUI == "ZOE": PS.occupe, vrai = (lambda: True), PS.occupe; PM.BAC[0] = lambda: {"s": [i], "g": [[i, 5, 6]], "p": [5, 6]}; dit("tient")
else: lu("tient"); ok(f"{QUI} : ce que Zoé tient bouge ici, et sa souris se voit", tourne(8, lambda: par("départ")["x"] == 5 and any(q.get("b") and q["b"].get("p") == [5, 6] for q in PS.ouverte().ici.values())), par("départ"))
ensemble("tenu ")
if QUI == "ZOE": PM.BAC[0] = None; PS.occupe = vrai
pareils("lâché"); ok(f"{QUI} : lâché sans rien changer, tout est comme avant", par("départ")["x"] == ou, (par("départ"), ou))
# annuler : seulement le sien
if QUI == "BEN": par("départ").update(y=77); pas("bouge"); tourne(1)
ensemble("ben "); tourne(2)
if QUI == "ZOE": par("départ").update(t="mots de Zoé"); pas("écrit"); note(0, "encore Zoé"); pas("note"); tourne(1)
ensemble("zoe "); tourne(2)
if QUI == "BEN": par("note de BEN").update(y=55); pas("la sienne"); tourne(1.5); bpy.ops.ed.undo(); tourne(1)
ensemble("annule "); tourne(1); pareils("annuler"); ok(f"{QUI} : ce que Ben a annulé est défait, le travail de Zoé reste", par("note de BEN")["y"] == 0 and par("mots de Zoé") and par("encore Zoé"), er.lis()["notes"])
# enlever
if QUI == "ZOE": i = par("note de ANA")["id"]; plan.Plan(er.lis(), {}, {}, {}).retire(i); pas("enlève")
a = pareils("enlever"); ok(f"{QUI} : la note enlevée ne revient pas", par("note de ANA") is None)
# au hasard, sans s'attendre
h = random.Random(f"{os.environ.get('GRAINE', '1')} {QUI}")
for tour in range(3):
    for k in range(25):
        d = er.lis(); L = [o for g in ("edits", "cartes", "notes") for o in d[g]]; r = h.random(); o = h.choice(L)
        if r < .6: o.update(x=h.randrange(2000), y=h.randrange(900))
        elif r < .75: note(h.randrange(900), f"{QUI} {tour} {k}")
        elif r < .85 and d["notes"]: plan.Plan(d, {}, {}, {}).retire(h.choice(d["notes"])["id"])
        elif len(d["edits"]) > 1: x, y = h.sample(d["edits"], 2); plan.Plan(d, {}, {}, {}).relier(x["id"], y["id"])
        pas("hasard"); tourne(h.choice((0, .05, .2, .5)))
        if h.random() < .1: bpy.ops.ed.undo(); tourne(h.choice((0, .2)))
    pareils(f"hasard {tour}")
# ce qui est piégé
if QUI == "ANA":
    for nom, m in {"un numéro qui n'en est pas un": {"o": [], "x": ["../x"]}, "une transition inconnue": {"o": [[{"id": "l1", "a": "e1", "b": "e2", "k": "import os", "d": 1}, None]], "x": []}, "un nombre en mots": {"o": [[{"id": "n1", "x": "0", "y": 0, "w": 9, "h": 9, "t": ""}, None]], "x": []}, "un chemin à la place d'un numéro": {"o": [[{"id": "k1", "x": 0, "y": 0}, ["m", "/etc/passwd", "p", "I", "FILE"]]], "x": []}, "trop d'éléments": {"o": [], "x": ["n1"] * 9999}}.items():
        try: BS.propre(m); r = "accepté"
        except (ValueError, KeyError, TypeError): r = ""
        ok("refusé : " + nom, not r, r)
    q = BS.element({"id": "n1", "x": 1e99, "y": 0, "w": 9, "h": 9, "t": "a\x00b", "ak_script": "x"}); ok("les champs inconnus tombent, les nombres sont bornés", q == {"id": "n1", "x": 1e7, "y": 0, "w": 20, "h": 20, "t": "ab"}, q)
    ok("un média non annoncé ne s'ouvre pas", B._trouve(s, ["m", "0" * 16, "secret.png", "I", "FILE"]) is None)
    for nom, v in {"une souris à un seul nombre": {"p": [5]}, "une souris qui tient un numéro inventé": {"g": [["../x", 0, 0]]}}.items():
        try: BS.main(v); r = "accepté"
        except (ValueError, KeyError, TypeError): r = ""
        ok("refusé : " + nom, not r, r)
    ok("un numéro démesuré n'use pas la numérotation", BS.compte("n99999999") == 0 and BS.compte("e12_3") == 12)
    import json; t = json.dumps({"n": 10 ** 12, "x": "script", "edits": [{"id": "e1", "x": 0, "y": 0, "z": "?"}, {"id": "e1", "x": 5, "y": 0}, {"id": "e2"}, 7], "zones": [{"id": "n3", "x": 0, "y": 0, "w": 9, "h": 9, "t": ""}], "liens": [{"id": "l4", "a": "e1", "b": "e9", "k": "iris", "d": 1}], "cartes": 3 * [None], "notes": []})
    q = BS.plan_sur(t); ok("un plan piégé, dans le projet qu'on rejoint, n'en garde que le juste", q == {**plan.vide(), "edits": [{"id": "e1", "x": 0, "y": 0}], "n": 4}, q)
    ok("un plan qui n'en est pas un devient vide", all(BS.plan_sur(t) == plan.vide() for t in ("[]", "3", "{", '{"edits": 4}', "[" * 5000)))
    g = bpy.data.node_groups.new("Colis", "ShaderNodeTree"); g["ak_plan"] = t; BS.desarme([g]); ok("un colis de calques n'apporte pas de plan", "ak_plan" not in g); bpy.data.node_groups.remove(g)
    from bl_ext.user_default.nemo_kit import edit_place; Z = [{"id": f"z{i}", "n": "", "x": i, "y": i, "w": 2000 - 2 * i, "h": 2000 - 2 * i, "compo": 1} for i in range(60)]; p = plan.Plan({**plan.vide(), "zones": Z}, {}, {}, {}); t0 = time.time(); edit_place.Vue().zone(p, Z[0]); ok("soixante zones emboîtées se mesurent tout de suite", time.time() - t0 < 1, time.time() - t0)
    B.recoit(s, 1, {"t": "bac", "de": 1, "o": [[{"id": "l99999998_7", "a": "e777_7", "b": "e778_7", "k": "iris", "d": 1.0}, None]], "x": ["n555_7"], "k": 0}); ok("une flèche sans ses montages attend, et ce qui n'existe pas ne s'enlève pas", "l99999998_7" in s.bac.dus and "l99999998_7" not in vu() and "n555_7" not in s.bac.auteurs, s.bac.dus); s.bac.dus.clear()
ok(f"{QUI} : personne n'est sorti", PS.ouverte() is not None and len(PS.ouverte().gens) == 3); ensemble("fin ")
if QUI == "ANA": tourne(1); PS.arrete(); [x.wait(30) for x in autres]; ok("après le partage, les numéros redeviennent simples", plan.SUITE == [""])
else: tourne(1.5); PS.arrete()
