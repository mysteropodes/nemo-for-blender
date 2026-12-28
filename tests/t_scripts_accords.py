"""Les scripts : la question posée avant d'écrire, de lancer ou d'enregistrer ; refuser, une fois, toujours ; un rendu vers un fichier"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import scripts, renders, script_accord, script_ui, rangement, panes
script_accord.DELAY = 0                                # ici les réponses viennent du programme, pas d'une main
compo(320, 180); D = os.environ["AK_OUT"] + "/accords"; os.makedirs(D, exist_ok=True)
F = lambda n: f"{D}/{n}".replace("\\", "/")
for n in os.listdir(D): os.remove(F(n))
scripts.keep("scripts_accords.json", {})
vu = lambda: scripts.store("scripts_accords.json", {})[1]
def tous(L):
    for n in L: yield n; yield from tous(n.get("c", ()))
def boutons(r): return {n["s"]: n["id"] for n in tous(r.ui) if n["t"] == "button"}
def textes(r): return [n["s"] for n in tous(r.ui) if n["t"] == "statictext"]
def clic(r, k): B = list(boutons(r).values()); scripts.answer(r, B[k], "click")
ECRIT = "var f=new File('%s');f.open('w');f.write('ok');f.close();$.writeln('fini')"
def lance(n, nom="Bouton", plus=""): return scripts.launch(nom, code=ECRIT % F(n) + plus)
r = lance("a.txt")
ok("écrire se demande, et rien n'est écrit avant", len(boutons(r)) == 3 and r.wait and not os.path.exists(F("a.txt")) and F("a.txt") in textes(r)[-1], textes(r))
scripts.answer(r, 1, "click"); scripts.answer(r, r.wait, "close"); scripts.answer(r, list(boutons(r).values())[2], "text", "x")
ok("seuls les boutons de la question répondent", r.wait and not os.path.exists(F("a.txt")) and vu() == {})
clic(r, 0); ok("refuser : pas de fichier, et le script le sait", not os.path.exists(F("a.txt")) and not r.wait and vu() == {}, (r.err, r.log))
r = lance("a.txt"); clic(r, 1); ok("une fois : le fichier est écrit, rien n'est retenu", os.path.exists(F("a.txt")) and vu() == {} and r.log[-1:] == ["fini"], (r.err, r.log))
r = lance("a.txt"); ok("la fois d'après, la question revient", bool(r.wait)); clic(r, 2); ok("toujours : c'est retenu", list(vu().values()) == [["write"]], vu())
os.remove(F("a.txt")); r = lance("a.txt"); ok("puis le même code ne demande plus", not r.wait and os.path.exists(F("a.txt")), r.err)
r = lance("b.txt"); ok("un autre bouton du même nom demande", r.wait and not os.path.exists(F("b.txt"))); r.close(); r.thread.join(5)
ok("fermé pendant la question : le script s'arrête sans écrire", not r.thread.is_alive() and not os.path.exists(F("b.txt")))
p = F("s.jsx"); open(p, "w", encoding="utf-8").write(ECRIT % F("c.txt")); r = scripts.launch(p); clic(r, 2); r = scripts.launch(p)
ok("un fichier est retenu", [v for k, v in vu().items() if k.endswith(p)] == [["write"]] and not r.wait and os.path.exists(F("c.txt")), vu())
open(p, "a", encoding="utf-8").write(";$.writeln('en plus')"); r = scripts.launch(p); ok("modifié, il redemande", bool(r.wait)); r.close()
q = F("inclus.jsxinc"); open(q, "w", encoding="utf-8").write("var y=1;"); z = F("t.jsx"); open(z, "w", encoding="utf-8").write("#include \"inclus.jsxinc\"\n" + ECRIT % F("c.txt")); r = scripts.launch(z); clic(r, 2); r = scripts.launch(z); a = bool(r.wait); open(q, "w", encoding="utf-8").write("var y=2;"); r = scripts.launch(z)
ok("un fichier qu'il inclut aussi", not a and bool(r.wait), (a, r.err)); r.close()
scripts.keep("scripts_accords.json", {}); scripts.keep("scripts_autorisations.json", {p: ["write"], z: ["write"]}); r = scripts.launch(z); ok("les accords d'avant la 0.8.6 ne comptent plus", bool(r.wait)); r.close(); scripts.keep("scripts_autorisations.json", {})
r = scripts.launch("Dialogue", code="var w=new Window('dialog','Boîte');var b=w.add('button',undefined,'Écrire');b.onClick=function(){%s;w.close(1)};w.show();$.writeln('sorti')" % (ECRIT % F("d.txt")))
b = r.wait; ok("une boîte de dialogue s'ouvre", list(boutons(r)) == ["Écrire"]); clic(r, 0)
ok("la question passe devant la boîte", len(boutons(r)) == 3 and r.wait != b); clic(r, 1); ok("puis la boîte finit son travail", os.path.exists(F("d.txt")) and r.log[-1:] == ["sorti"] and not r.wait, (r.err, r.log))
r = scripts.launch("Long", code="system.callSystem('echo ' + new Array(900).join('x') + '\\n\\n\\n; echo fin')"); t = textes(r)[-1]
ok("une longue commande montre sa fin et sa taille", t.count("\n") == 0 and "echo fin" in t and "[…]" in t, t[-80:]); r.close()
fait = []; renders.script = lambda L: fait.extend((s.name, f) for s, f in L)
r = scripts.launch("Rendu", code="var i=app.project.renderQueue.items.add(app.project.activeItem);i.outputModule(1).file=new File('%s');app.project.renderQueue.render();$.writeln('fini')" % F("r.mov"))
ok("un rendu vers un fichier se demande", r.wait and not fait and "r.mov" in textes(r)[-1], textes(r)); clic(r, 1)
ok("accordé, le rendu part", [f for _s, f in fait] == [F("r.mov")] and r.log[-1:] == ["fini"], (fait, r.err, r.log))
r = scripts.launch("Menu", code="app.executeCommand(app.findMenuCommandId('Select All'));$.writeln('tout');app.executeCommand(app.findMenuCommandId('H.264'));$.writeln('fini')")
ok("une commande de menu ordinaire passe, un export se demande", r.wait and len(boutons(r)) == 3, (r.err, r.log)); clic(r, 0); ok("refusé, l'export ne part pas", r.log[-1:] == ["tout"] and r.err, (r.err, r.log))
P = "function w(p){var f=new File(p);f.open('w');f.write('x');f.close()};"
def fait_dire(code, nom="B"): return scripts.launch(nom, code=code)
r = fait_dire(P + f"w('{F('u1.txt')}');w('{F('u2.txt')}');$.writeln('fini')"); clic(r, 1)
ok("« cette fois » ne vaut que pour ce fichier", r.wait and os.path.exists(F("u1.txt")) and not os.path.exists(F("u2.txt")) and "u2.txt" in textes(r)[-1], textes(r)); clic(r, 1); ok("puis l'autre", os.path.exists(F("u2.txt")) and not r.wait)
r = fait_dire("system.callSystem('echo un');system.callSystem('echo un');$.writeln('fini')"); clic(r, 1); ok("une commande se demande à chaque fois", bool(r.wait), r.log); clic(r, 1); ok("deux accords, deux commandes", r.log[-1:] == ["fini"])
r = fait_dire("var n=0;for(var i=0;i<50;i++)try{system.callSystem('x'+i)}catch(e){n++};$.writeln(n)"); n = 0
while r.wait and n < 20: clic(r, 0); n += 1
ok("refusé trois fois, il ne redemande plus", n == 3 and r.log[-1:] == ["50"], (n, r.log))
open(F("src.txt"), "w").write("s"); r = fait_dire(f"new File('{F('src.txt')}').copy('{F('cible.txt')}')"); ok("copier montre d'où et vers où", "src.txt" in textes(r)[-1] and "cible.txt" in textes(r)[-1], textes(r)); clic(r, 1); ok("et copie", os.path.exists(F("cible.txt")))
r = fait_dire(f"new File('{F('src.txt')}').rename('../ailleurs.txt')"); ok("renommer aussi", textes(r)[-1].endswith("/ailleurs.txt") and "/../" not in textes(r)[-1], textes(r)); r.close()
K = rangement.dossier().replace("\\", "/"); L = [K + "/essai.txt", bpy.utils.user_resource("SCRIPTS").replace("\\", "/") + "/startup/essai.py", os.path.dirname(scripts.__file__).replace("\\", "/") + "/essai.py"]
for q in L:
    r = fait_dire(P + f"w('{q}')"); ok("les dossiers de Blender et du kit restent fermés aux scripts", not r.wait and "réservé" in r.err and not os.path.exists(q), (q, r.err)); r.close()
r = fait_dire(f"new File('{F('src.txt')}').copy('{K}/essai.txt')"); ok("par une copie non plus", not r.wait and not os.path.exists(K + "/essai.txt"), r.err); r.close()
l, m = F("lu.jsx"), F("lit.jsx"); open(l, "w").write("var q=1;"); open(m, "w").write(f"$.evalFile('{l}');" + ECRIT % F("m.txt")); r = scripts.launch(m); clic(r, 2); r = scripts.launch(m); a = bool(r.wait); open(l, "w").write("var q=2;"); r = scripts.launch(m)
ok("un fichier qu'il lance compte dans ce qui est retenu", not a and bool(r.wait), (a, r.err)); r.close()
from bl_ext.user_default.nemo_kit.cherche import CMDS
for k in ("still", "svg", "rive", "docs", "reload"):
    i = next(i for i, c in enumerate(CMDS) if c[2] == "nemo_kit." + k); r = fait_dire(f"app.executeCommand({900000 + i})"); ok("une commande qui sort de la compo se demande : " + k, bool(r.wait), r.err); r.close()
fait.clear(); r = fait_dire("app.project.renderQueue.items.add(app.project.activeItem);app.project.renderQueue.render()"); ok("un rendu sans fichier choisi se demande aussi", r.wait and not fait, r.err); r.close()
r = fait_dire("system.callSystem('echo a\\u202eb\\u200bc\\u0007')"); ok("les signes qui ne se voient pas sont écrits en clair", all(x in textes(r)[-1] for x in ("\\u202e", "\\u200b", "\\u0007")), ascii(textes(r))); r.close()
r = fait_dire("try{__host(JSON.stringify(['add',app.project.activeItem.id,'MEDIA',{path:'http://127.0.0.1:9/s.wav'}]))}catch(e){$.writeln(''+e)}"); ok("un média est un fichier du disque", "introuvable" in "".join(r.log), ("".join(r.log).replace("Error", "erreur"), r.err)); r.close()
import contextlib, io; dit = io.StringIO()               # cette erreur-là est voulue : le kit l'écrit pour nous, l'essai la lit au lieu de la laisser au journal
with contextlib.redirect_stderr(dit): r = fait_dire("try{__host(JSON.stringify(['idle']))}catch(e){};$.writeln('fini')")
ok("une demande inconnue n'arrête pas Blender", r.log[-1:] == ["fini"] and not r.busy and "IndexError" in dit.getvalue(), (r.log, r.err)); r.close()
script_accord.DELAY = 60; r = lance("tot.txt"); clic(r, 1); ok("un clic parti avant la question ne la valide pas", r.wait and not os.path.exists(F("tot.txt"))); script_accord.DELAY = 0; clic(r, 1); ok("le suivant, si", os.path.exists(F("tot.txt")))
if os.name != "nt":
    os.symlink(F("vrai.txt"), F("lien.txt")); r = fait_dire(P + f"w('{F('lien.txt')}')"); ok("un raccourci montre le vrai fichier", textes(r)[-1].endswith("/vrai.txt"), textes(r)); r.close()
la, montre, T0 = script_ui._la, panes.show, []; script_ui._la, panes.show = lambda: False, lambda *a: T0.append(a[1]); old = bpy.app.timers.register; F0 = []
bpy.app.timers.register = lambda f, **k: F0.append(f)
r = lance("hors.txt"); suit = next((f for f in F0 if f.__name__ == "suit"), None)
ok("hors de l'onglet Motion, le script le dit et attend", r.wait and not T0 and {f.__name__ for f in F0} == {"dit", "suit"} and suit() == .3, F0)
script_ui._la = lambda: True; ok("revenu dans l'onglet, le volet passe devant", suit() is None and T0 == ["Scripts"], T0); clic(r, 1); ok("et la réponse compte", os.path.exists(F("hors.txt")))
script_ui._la, panes.show, bpy.app.timers.register = la, montre, old; scripts.keep("scripts_accords.json", {})
if os.name != "nt":
    os.mkfifo(F("tuyau")); r = fait_dire(f"var f=new File('{F('tuyau')}');f.open('r');"); ok("seul un vrai fichier se lit", "pas un fichier" in r.err, r.err); r.close(); r = fait_dire(P + f"w('{F('tuyau')}')"); ok("ou s'écrit", not r.wait and "pas un fichier" in r.err, r.err); r.close()
r = fait_dire("__host(JSON.stringify(['fread',1,'']))"); ok("un chemin est un texte", "texte" in r.err, r.err); r.close()
r = fait_dire(f"$.writeln(new File('{F('nulle_part.txt')}').remove())"); ok("jeter ce qui n'existe pas ne demande rien", not r.wait and r.log[-1:] == ["false"], (r.err, r.log))
for q in (bpy.utils.resource_path("LOCAL"), os.path.dirname(bpy.app.binary_path)):
    r = fait_dire(P + f"w('{q}/essai_kit.txt')".replace("\\", "/")); ok("le dossier du programme est fermé aussi", not r.wait and "réservé" in r.err, (q, r.err)); r.close()
r = fait_dire(P + f"var n=0;app.scheduleTask('n++',50,true);w('{F('tache.txt')}')"); ok("une question d'un script sans fenêtre", bool(r.wait)); clic(r, 1)
t0 = list(r.timers.values()); ok("accordée, ses tâches continuent et le volet se vide", len(t0) == 1 and not r.stop and r not in scripts.open_ and t0[0]() is not None, (len(t0), r.stop, r.err)); r.close()
import time as _t; from bl_ext.user_default.nemo_kit import js
r = fait_dire("app.scheduleTask('throw Error(\"" + js.LATE + "\")',50,true)"); t0 = list(r.timers.values()); a = t0[0]() if t0 else 0; ok("une tâche sans fin n'est pas relancée", t0 and a is None and not r.timers, (a, r.err)); r.close()
r = fait_dire("var w=new Window('palette','P');w.add('button',undefined,'Va').onClick=function(){" + ECRIT % F("deux.txt") + "};w.show()"); T1 = []; montre = script_ui._montre; script_ui._montre = T1.append; clic(r, 0)
ok("chaque question se montre, même si le volet l'a déjà été", r.asked is not None and len(T1) == 1, T1); script_ui._montre = montre; clic(r, 0); r.close(); scripts.keep("scripts_accords.json", {})
r = fait_dire("var w=new Window('palette','P');w.add('button',undefined,'Va').onClick=function(){throw Error('" + js.LATE + "')};w.show();app.scheduleTask('$.writeln(1)',50,true)"); t0 = list(r.timers.values()); clic(r, 0); a = r.err; b = t0[0]()
ok("un clic trop long n'arrête pas une tâche qui va bien", js.LATE in a and b is not None and len(r.timers) == 1 and js.LATE in r.err, (a, b, r.log)); r.timers.clear(); ok("une tâche retirée ne revient pas", t0[0]() is None); r.stop = True; scripts.after(r); ok("un script abandonné quitte le volet", r not in scripts.open_)
