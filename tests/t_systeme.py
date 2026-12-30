"""Ce qui change hors du Mac. Se lance normalement, ou avec NEMO_KIT_MACHINE=win32 / linux pour faire croire au kit qu'il est ailleurs"""
GARDE = "Cmd"                                           # en anglais, l'essai passe par la même traduction que le kit : hors du Mac, ce mot y devenait Ctrl et comptait les bons textes comme mauvais
import os, sys, tempfile, collections; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import machine as M, js, scripts, keymap, shortcuts, sysfonts, langue
print("machine :", M.KIND, "| moteur :", js.lib() and js.lib()[1].__name__)
from bl_ext.user_default.nemo_kit import natif
ok("moteur JavaScript présent", js.available()) if natif.LA else ok("sans ctypes, le moteur se dit absent sans erreur", not js.available())
import bl_ext.user_default.nemo_kit.reshape as r, bl_ext.user_default.nemo_kit.fx_clip as fc
textes = [d for c in bpy.types.Operator.__subclasses__() if (c.__module__ or "").startswith("bl_ext.user_default.nemo_kit") for d in (c.__doc__ or "", c.bl_label)]
n = sum("Cmd" in t for t in textes); c = sum("Ctrl" in t for t in textes); ok("touches dites pour ce clavier", (n > 5) if M.APPLE else (n == 0 and c > 5), (n, c))
# chaque touche ne fait qu'une chose par jeu de touches
kc = bpy.context.window_manager.keyconfigs.addon; D = []
for km in kc.keymaps:
    seen = {}
    for k in km.keymap_items:
        if not k.active or not k.idname.startswith("nemo_kit"): continue
        key = (k.type, k.value, k.ctrl, k.shift, k.alt, k.oskey, k.any, k.key_modifier, k.direction, k.repeat); what = (k.idname, str({p: str(getattr(k.properties, p)) for p in k.properties.keys()}) if k.properties else "")
        if key in seen and seen[key] != what: D.append((km.name, [m for m in ("ctrl", "shift", "alt", "oskey") if getattr(k, m)], k.type, k.value, seen[key], what))
        seen.setdefault(key, what)
print("DOUBLES", len(D)); [print("  ", *d) for d in D]
ok("aucune touche Cmd hors du Mac et de l'iPad", M.APPLE or not [k for km in kc.keymaps for k in km.keymap_items if k.oskey == True and k.idname.startswith("nemo_kit") and not k.any])
# chemins des scripts
if M.WIN:
    H = M.HOME.replace("\\", "/")
    for a, b in (("C:\\a\\b.txt", "C:/a/b.txt"), ("/c/a/../b", "C:/b"), ("C:", "C:/"), *([("~/x", H + "/x")] if sys.platform == "win32" else []), ("//srv/part/x", "//srv/part/x"), ("d/e", "C:/cur/d/e")): ok("chemin " + a, M.full(a, "C:/cur").lower() == b.lower(), M.full(a, "C:/cur"))
else:
    for a, b in (("/a/../b", "/b"), ("~/x", M.HOME + "/x"), ("d/e", "/cur/d/e")): ok("chemin " + a, M.full(a, "/cur") == b, M.full(a, "/cur"))
ok("raccourci du dossier personnel", M.short(M.HOME + "/a") .replace("\\", "/") == "~/a" and M.short(M.HOME + "2/a")[0] != "~", M.short(M.HOME + "/a"))
ok("bureau et documents existent", os.path.isdir(M.desktop()) and os.path.isdir(M.documents()), (M.desktop(), M.documents()))
if M.KIND == sys.platform:
    d = tempfile.mkdtemp()
    if not M.MAC: p = os.path.join(d, "essai nemo é.txt"); open(p, "w").close(); ok("corbeille", M.trash(p) and not os.path.exists(p))
    f = sysfonts.find("sans-serif"); ok("une police pour les textes sans police", f and os.path.isfile(f[0]), f)
    # un script qui écrit, relit, liste et renomme un fichier
    p = os.path.join(d, "s.jsx"); open(p, "w", encoding="utf-8").write("""var d = new File($.fileName).parent, f = new File(d.fsName + "/note é.txt"); f.open("w"); f.write("bonjour\\nœuf"); f.close();
var g = new File(d.fullName + "/" + encodeURI("note é.txt")); g.open("r"); var t = g.read(); g.close(); var n = d.getFiles("*.txt").length; g.rename("fin.txt");
$.writeln([t == "bonjour\\nœuf", n, new File(d.fsName + "/fin.txt").exists, Folder.desktop.exists, $.os.indexOf("Windows") >= 0, d.exists].join("|"));""")
    from bl_ext.user_default.nemo_kit import script_fichiers; script_fichiers.allow = lambda *a: True; r = scripts.launch(p); ok("fichiers depuis un script", r.log and r.log[0] == "true|1|true|true|%s|true" % str(M.WIN).lower(), (r.log, r.err)); r.close()
print("FIN")
