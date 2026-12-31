"""Lance les essais du kit sur n'importe quel système, sans zsh :
  python tests/partout.py --blender <programme> --zip <nemo_kit.zip> --out <dossier> [--ech <échantillons>] [--genre lot|ecran|tout] [--seul nom,nom] [--jobs 2] [--fois 8] [--langue en|zh]
Un profil neuf est fait dans <out>/iso, le kit y est installé depuis son .zip comme chez quelqu'un. --ech : dossier contenant ech, snd, vid et src.
Trois comptes : réussi, raté, à part (ce que cette machine ne peut pas dire : raison écrite). Un plantage après la fin de l'essai est réussi, avec la mention ; pendant l'essai, il rate et sa pile est écrite.
Sort avec 1 si un essai rate."""
import argparse
import concurrent.futures as cf
import glob
import os
import re
import shutil
import contextlib
import itertools
import subprocess
import sys
import time

for f in (sys.stdout, sys.stderr):
    f.reconfigure(encoding="utf-8", errors="replace")      # Windows, sortie redirigée : un seul mot chinois arrêtait toute la série
ICI = os.path.dirname(os.path.abspath(__file__))
P = argparse.ArgumentParser()
for a, d in (("blender", None), ("zip", None), ("out", None), ("ech", ""), ("genre", "tout"), ("seul", ""), ("jobs", "2"), ("lent", "1"), ("temps", "240"), ("tranche", "1/1"), ("fois", "1"), ("langue", "fr"), ("carte", "" if sys.platform == "darwin" else "opengl")):
    P.add_argument("--" + a, default=d, required=d is None)
A = P.parse_args()
SEUL = {n.strip().removeprefix("t_") for n in A.seul.split(",") if n.strip()}
OUT, BL = os.path.abspath(A.out), A.blender
ISO, KEASE = os.path.join(OUT, "iso"), os.path.join(OUT, "kease")
for d in (ISO, KEASE, os.path.join(OUT, "journaux"), os.path.join(OUT, "out")):
    os.makedirs(d, exist_ok=True)
for n in ("ech", "snd", "vid"):
    if A.ech and not os.path.isdir(os.path.join(OUT, n)):
        shutil.copytree(os.path.join(A.ech, n), os.path.join(OUT, n))
BASE = {**os.environ, "BLENDER_USER_RESOURCES": ISO, "KEASE_USER_FOLDER": KEASE, "S": OUT, "R": os.path.dirname(ICI), "AK_TESTS": ICI, "LENT": A.lent, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
FENETRE = ["--no-window-focus", "--enable-event-simulate", "--window-geometry", "0", "0", "1800", "1100", *(["--gpu-backend", A.carte] if A.carte else [])]
# --enable-event-simulate empêche la fenêtre de Blender de dormir 5 ms entre deux tours : elle tourne des milliers de fois par seconde, et tombe sans cesse sur un défaut de Blender 5.3
# (RE_FreeUnusedGPUResources libère le contexte OpenGL d'un rendu à plusieurs scènes pendant qu'il s'en sert : BadAccess). Un essai de rendu qui ne simule aucun geste s'en passe, comme chez l'utilisateur. Le défaut reste dit dans les limites connues du CHANGELOG
SANS_GESTE = {"fusion_rendu", "vrais_gestes"}             # le second envoie de vrais événements du Mac, que Blender n'entend plus avec cette option (comme dans un.sh)
# --carte : sans Vulkan, Blender passe à OpenGL et ouvre une boîte d'avis au milieu de l'écran ; elle avale le premier geste et couvre l'image. Demander OpenGL d'emblée évite la boîte
# Pas ici, et pourquoi : compté « à part » dans le bilan, jamais tu
SANS = {"vieux": "projet d'une vieille version, fabriqué chez l'auteur", "kease2d": "module d'un autre auteur", "kease2d_ecran": "module d'un autre auteur", "kbar_ecran": "configuration de l'auteur", "scripts_ecran": "scripts d'After installés chez l'auteur",
        "scripts": "scripts d'After installés chez l'auteur", "scripts_tous": "scripts d'After installés chez l'auteur", **({} if sys.platform == "darwin" else {"volets": "titres de fenêtres lus par macOS"})}
# Ces essais changent la disposition des volets, qui s'enregistre dans le profil : chacun a le sien, sinon l'essai d'à côté démarre avec la compo dans une autre fenêtre
BOUGENT = {"voir", "volets", "panneaux", "fenetres", "dispositions", "vrais_gestes", "dispo_vie", "dispo_rude", "detache", "detache_vie", "ecran2", "vue_tournee_2d", "parcours_bords_ecran", "tenues", "auto", "onglets_ecran", "onglets_icones_ecran", "onglets_cote_ecran", "bords_ecran", "apercu_tire"}
FINI = "FIN DU SCRIPT"                                  # écrit par Blender après le script de l'essai
VOULUES = {"avis", "tl_ecran_2"}                        # provoquent une erreur exprès : l'enregistreur la note-t-il, la timeline se remet-elle à dessiner ?


def lire(l):
    try:
        return l.decode("utf-8")
    except UnicodeDecodeError:
        return l.decode("cp1252", "replace")


_ecrans = itertools.count(int(os.environ.get("AK_ECRAN", 150)))     # deux séries à la fois : un autre départ pour la deuxième


@contextlib.contextmanager
def ecran_seul(args, env):
    """Linux : un écran pour chaque Blender. Deux fenêtres sur le même se couvrent, et une capture photographie l'essai d'à côté"""
    if not sys.platform.startswith("linux") or "--window-geometry" not in args or not shutil.which("Xvfb"):
        yield env
        return
    n = next(_ecrans)
    x = subprocess.Popen(["Xvfb", f":{n}", "-screen", "0", "1920x1100x24", "-dpi", "96", "+extension", "GLX", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        if os.path.exists(f"/tmp/.X11-unix/X{n}"):
            break
        time.sleep(.1)
    try:
        yield {**{k: v for k, v in env.items() if k != "XAUTHORITY"}, "DISPLAY": f":{n}"}
    finally:
        x.terminate()
        x.wait()


def blender(args, env, log, temps):
    if os.name == "nt":                                 # les essais écrivent ces dossiers dans d'autres scripts : pas de barres inverses
        env = {k: v.replace("\\", "/") if k in {"S", "R", "AK_TESTS", "AK_OUT", "BLENDER_USER_RESOURCES", "KEASE_USER_FOLDER"} else v for k, v in env.items()}
    t = time.time()
    with open(log, "wb") as f, ecran_seul(args, env) as env:
        try:
            c = subprocess.run([BL, *args], env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=temps).returncode
        except subprocess.TimeoutExpired:
            c = "TROP LONG"
    with open(log, "rb") as f:                          # Windows : Blender et Python n'écrivent pas dans le même encodage
        L = f.read().replace(b"\r", b"").split(b"\n")
    return c, "\n".join(lire(l) for l in L), time.time() - t


def erreurs(s):
    """Les erreurs Python entières et ce que dit la carte graphique, chacune une fois"""
    L, out, i = s.splitlines(), [], 0
    while i < len(L):
        if "Traceback (most recent" in L[i]:
            j = i + 1
            while j < len(L) and (L[j][:1] in " \t" or not L[j].strip()):
                j += 1
            b = "\n".join(x[:260] for x in L[i + 1:j + 1][-7:]); i = j
            if b not in out:
                out.append(b)
        elif re.search(r"shader|GLSL|Vulkan|OpenGL|EGL", L[i], re.I) and re.search(r"error|fail|warn", L[i], re.I) and L[i][-160:] not in [x[-160:] for x in out]:
            out.append("\n".join(x[:260] for x in L[i:i + 4] if "Traceback" not in x))
        i += 1
    return out


def pile(s):
    """La pile d'un plantage : Blender l'écrit dans un fichier et donne son nom"""
    for q in re.findall(r"[Ww]riting: (.*?crash\.txt)", s)[-1:]:
        if os.path.isfile(q.strip()):
            with open(q.strip(), encoding="utf-8", errors="replace") as f:
                t = f.read()
            return t[max(t.find("backtrace"), t.find("Stack trace"), 0):][:3000]
    return ""


def essai(q):
    genre, nom, part, fois = q
    ecran = genre in "fakg"
    if genre == "a":
        nom, part = "anim2d", nom
    if genre == "k":
        nom, part = "touches", nom
    if genre == "g":                                    # une leçon des parcours guidés
        nom, part = "parcours_ecran", nom
    t = nom if nom.startswith("t_") else "t_" + nom
    cle = re.sub(r"[^\w-]+", "-", t[2:] + ("_" + part if part else ""))[:60] + (f"-{fois + 1}" if fois else "")
    out = os.path.join(OUT, "out", cle)
    os.makedirs(out, exist_ok=True)
    if A.ech:
        shutil.copytree(os.path.join(A.ech, "src"), os.path.join(out, "src"), dirs_exist_ok=True)
    tmp = os.path.join(OUT, "tmp", cle)                 # chacun le sien : deux Blenders à la fois écriraient le même fichier de plantage
    os.makedirs(tmp, exist_ok=True)
    env = {**BASE, "TMPDIR": tmp, "TEMP": tmp, "TMP": tmp, "AK_T": t, "AK_OUT": out, **({"PART": part} if genre in "akg" else {"PARTIE": part} if part else {})}
    seul = os.path.join(OUT, "iso_" + cle) if t[2:] in BOUGENT else ""
    if seul:
        shutil.copytree(ISO, seul, dirs_exist_ok=True, ignore=shutil.ignore_patterns("disposition.json*", "*.pyc*"))      # ce que l'autre Blender écrit peut-être en ce moment
        env["BLENDER_USER_RESOURCES"] = seul
    args = [*[x for x in FENETRE if t[2:] not in SANS_GESTE or x != "--enable-event-simulate"], "--python", os.path.join(ICI, "taille.py")] if ecran else ["--background"]
    c, s, d = blender([*args, "--python", os.path.join(ICI, ("en" if A.langue != "fr" else t) + ".py"), *([] if ecran else ["--python-expr", f"print('\\n{FINI}', flush=True)"])], env, os.path.join(OUT, "journaux", cle + ".txt"), float(A.temps))
    if seul:
        shutil.rmtree(seul, ignore_errors=True)
    for r_, _d, F in os.walk(out):                      # noms permis sur Mac, refusés par Windows et par l'envoi des captures
        for f in F:
            if re.search(r'[:*?"<>|]', f):
                os.replace(os.path.join(r_, f), os.path.join(r_, re.sub(r'[:*?"<>|]', "-", f)))
    ok = s.count("RESULTAT ok")
    fini = bool(re.search(r"^FIN", s, re.M))
    prevus = re.findall(r"^PREVU (.+)$", s, re.M)       # l'essai provoque ces erreurs exprès. En français Blender écrit « Erreur », en anglais « Error » : il les annonce, mot pour mot
    plante = "EXCEPTION_ACCESS_VIOLATION" in s or isinstance(c, int) and (c < 0 or c > 0x80000000)
    bad = [l for l in s.splitlines() if re.search(r"ECHEC|Traceback|\bError\b", l) and "Add-on not loaded" not in l and "CUEW" not in l and "EXCEPTION_ACCESS_VIOLATION" not in l and not (cle in VOULUES and "RESULTAT" not in l) and not (re.match("Error: (?!Python)|échec attendu", l) and any(p in l for p in prevus))]
    vert = fini and not bad and c != "TROP LONG"
    der = os.path.join(out, "dernier.txt")              # l'essai y note ce qu'il allait faire
    der = open(der, encoding="utf-8", errors="replace").read()[:200] + "\n" if plante and not fini and os.path.isfile(der) else ""
    mot = "" if not plante else "plante en se fermant, après la fin" if fini else "PLANTE PENDANT L'ESSAI\n" + der + pile(s)
    return vert, cle, ok, c, d, bad, s, mot


def main():
    env = {**BASE, "AK_OUT": OUT}
    if os.path.isdir(os.path.join(ISO, "extensions", "user_default", "nemo_kit")):
        print("Attention : le kit déjà installé dans", ISO, "sert tel quel, pas le zip", flush=True)
    else:
        for _fois in range(3):                          # les machines Windows de GitHub plantent parfois au démarrage de Blender, avant toute installation
            c, s, _d = blender(["--offline-mode", "--command", "extension", "install-file", "-r", "user_default", "-e", os.path.abspath(A.zip)], env, os.path.join(OUT, "journaux", "_installation.txt"), 300)
            print("installation :", c, flush=True)
            if not (isinstance(c, int) and c > 0x80000000):
                break
        if c:
            sys.exit(s)
    # le profil est en français, comme les essais ; --langue en ou zh : ils passent par la même traduction que le kit (en.py)
    # tant que le kit n'a pas de zh.json, un faux où chaque texte change : il montre les mots que le code aurait dû garder
    livre = glob.glob(os.path.join(ISO, "extensions", "user_default", "nemo_kit"))
    if A.langue == "zh" and livre and not os.path.exists(os.path.join(livre[0], "zh.json")):
        print("faux dictionnaire :", subprocess.run([sys.executable, os.path.join(ICI, "..", "langues", "autre.py"), "zh", "faux", livre[0]], capture_output=True, text=True).stdout, flush=True)
    # use_preferences_save : un Blender qui se ferme réécrivait ses réglages pendant qu'un autre les lisait, et celui-là s'ouvrait sans le kit (vu sous Windows)
    fr = os.path.join(OUT, "francais.py")
    with open(fr, "w", encoding="utf-8") as f:
        f.write("import bpy\nv = bpy.context.preferences.view\nv.language = '" + {"en": "en_US", "zh": "zh_HANS"}.get(A.langue, "fr_FR") + "'\nv.show_splash = False\nbpy.context.preferences.use_preferences_save = False\nv.use_translate_interface = v.use_translate_tooltips = True\nbpy.ops.wm.save_userpref()\n"
                "from bl_ext.user_default.nemo_kit import js, machine\nprint('SYSTEME', machine.KIND, '| moteur', js.lib() and js.lib()[1].__name__)\n")
    c, s, _d = blender(["--background", "--python", fr], env, os.path.join(OUT, "journaux", "_langue.txt"), 300)
    print(*[l for l in s.splitlines() if re.search("SYSTEME|Error|Trace", l)], flush=True)
    if A.genre != "lot":
        c, s, _d = blender([*FENETRE, "--python", os.path.join(ICI, "taille.py"), "--python", os.path.join(ICI, "..", "disposition.py"), "--", "--enregistrer"], {**env, "AK_SHOT": os.path.join(OUT, "depart.png")}, os.path.join(OUT, "journaux", "_depart.txt"), 300)
        print("espace de travail :", c, *[l for l in s.splitlines() if re.search("Error|Trace", l)], flush=True)
        if c:                                           # sans lui, tous les essais à l'écran seraient faux
            sys.exit(s[-3000:])
    for cas in ("fenetre", "bavard") if A.seul in ("diag",) else ():      # "nu", "kit", "compo" : la fermeture après un rendu, sans puis avec le kit
        fond = [*FENETRE, *(["--debug-events", "--debug-handlers"] if cas == "bavard" else [])] if cas in ("fenetre", "bavard") else ["--background"]
        c, s, d = blender([*fond, *(["--factory-startup"] if cas == "nu" else []), "--python", os.path.join(ICI, "diag_systeme.py")], {**env, "CAS": "fenetre" if cas == "bavard" else cas}, os.path.join(OUT, "journaux", "_diag_" + cas + ".txt"), 400)
        print(f"diagnostic {cas} : {c}, {d:.0f} s", *[l for l in s.splitlines() if re.search("^DIAG|Traceback|Error|EXCEPTION", l)], sep="\n   ", flush=True)
        if cas == "bavard":
            t = [l for l in s.splitlines() if "drawab" not in l or "DIAG" in l]; t = t[next((i for i, l in enumerate(t) if "avant | U" in l), 0):]; t = [q for q in "\n".join(t).split("\n\n") if re.search("type:\\d+/U,", q)]
            t = "\n--\n".join(t[:3]).splitlines()
            print(len(t), *t[:110], sep="\n   ", flush=True)
        if pile(s):
            print("   " + pile(s).replace("\n", "\n   "), flush=True)
    L, absents, part, vus = [], set(), [], set()
    with open(os.path.join(ICI, "liste.txt"), encoding="utf-8") as f:
        for l in f:
            q = (l.split() + [""])[:3] if len(l.split()) < 3 else l.split()
            nom = {"a": "anim2d", "k": "touches", "g": "parcours_ecran"}.get(q[0], q[1])
            court = nom.removeprefix("t_")
            if not os.path.isfile(os.path.join(ICI, "t_" + court + ".py")):
                absents.add(court); continue
            precis = f"{court}_{(q[1] if q[0] in 'akg' else q[2]).replace(',', '-')}"        # --seul parcours_ecran_dosage : une seule partie
            vus |= {court, precis}
            if A.genre == "lot" and q[0] in "fakg" or A.genre == "ecran" and q[0] not in "fakg":
                continue
            if not A.seul and "diag" in nom:
                continue
            if A.seul and not {court, precis} & SEUL:
                continue
            if court in SANS:
                part.append((court, SANS[court])); continue
            L.append(q)
    i, n = map(int, A.tranche.split("/"))
    L, R = [(*q, k) for k in range(int(A.fois)) for q in L][i - 1::n], []      # --fois 8 : le même essai huit fois, pour un échec qui va et vient
    with cf.ThreadPoolExecutor(int(A.jobs)) as ex:
        for r in ex.map(essai, L):
            vert, cle, ok, c, d, bad, s, mot = r
            part += [(cle, l[7:].strip()) for l in s.splitlines() if l.startswith("A PART")]
            R.append(r)
            print(f"{'  ok ' if vert else 'RATE '} {cle:44} {ok:4} ok  {d:5.0f} s", "" if vert else c, "" if not mot else "| " + mot.replace("\n", "\n         | "), flush=True)
            for l in [l for l in s.splitlines() if l.startswith("DIAG")][:120]:
                print("         " + l[:300], flush=True)
            for l in [l for l in bad if "Traceback" not in l][:12]:
                print("        ", l[:300], flush=True)
            if not vert and re.search(r"has no attribute 'ak_|nemo_kit\.\w+\" error, could not be found", s):      # le kit n'est pas chargé : le début du journal dit pourquoi
                print("         le kit manque, début du journal :", *[l[:200] for l in s.splitlines() if l.strip()][:25], sep="\n         : ", flush=True)
            for b in [] if vert else erreurs(s)[:10]:
                print("         | " + b.replace("\n", "\n         | "), flush=True)
            if not vert and not bad:
                print("        ", *s.splitlines()[-4:], sep="\n         ", flush=True)
    rate = [r[1] for r in R if not r[0]]
    ferme = [r[1] for r in R if r[0] and r[7]]
    print(f"\n{len(R) - len(rate)} séries sur {len(R)} sans échec, {sum(r[2] for r in R)} contrôles bons", "| ratées : " + ", ".join(rate) if rate else "")
    if ferme:
        print(f"{len(ferme)} réussies dont Blender plante en se fermant : " + ", ".join(ferme))
    for n, q in sorted(set(part)) if part else ():
        print(f"à part : {n}, {q}")
    if absents:
        print("dans la liste mais pas dans ce dossier : " + ", ".join(sorted(absents)))
    perdus = sorted(SEUL - vus - {"diag"})
    if perdus:                                          # demandé et absent, ou mal écrit : un lot vide ne doit jamais sortir en vert
        print("RATE  demandés mais introuvables : " + ", ".join(perdus))
    sys.exit(bool(rate or perdus))


main()
