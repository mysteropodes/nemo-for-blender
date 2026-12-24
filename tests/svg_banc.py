"""Banc de l'export SVG : l'image rendue par Blender contre le SVG dessiné par Chrome sans fenêtre, s'il est là (jamais celui de l'utilisateur : profil à part, jetable)"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import re, shutil, subprocess, tempfile, time
import numpy as np
from bl_ext.user_default.nemo_kit import langue, export_svg, fx, pixels
C = bpy.context
CHROME = next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("chromium") or "", shutil.which("google-chrome") or "") if p and os.path.exists(p)), None)
D = os.path.join(OUT, "svg"); os.makedirs(D, exist_ok=True)
def new(k, nom, x=0, y=0, couleur=None, **q):
    bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind=k); o = C.view_layer.objects.active; o.name = nom; o.location.x, o.location.y = x / 100, y / 100
    if couleur: next(n for n in o.active_material.node_tree.nodes if n.type == "RGB").outputs[0].default_value = (*couleur, 1)
    for a, v in q.items(): setattr(o, a, v)
    return o
def eff(o, k, **q):
    C.view_layer.objects.active = o; i = fx.add(C, o, k)
    for a, v in q.items(): fx.set_param(o, i, next(p for p in fx.FX[k][3] if p[0] in (a, langue.dico()['py'].get(a) if langue.EN else a)), v)
    C.view_layer.update(); return i
def chrome(svg, png, w, h):
    """→ ce que Chrome dit s'il n'a pas dessiné. Sous Linux, sans son bac à sable : les machines d'essai le lui refusent, et la page est la nôtre. Jamais de petite fenêtre : à 240 points de large, Chrome n'y montre plus toute la page sous Linux. L'image se lit dans son coin en haut à gauche"""
    P = tempfile.mkdtemp(prefix="svgx_"); dit = "trop long"
    a = [CHROME, "--headless=new", "--user-data-dir=" + P, "--no-first-run", "--disable-extensions", "--hide-scrollbars", "--force-device-scale-factor=1", "--force-color-profile=srgb", *(["--no-sandbox", "--disable-dev-shm-usage"] if sys.platform == "linux" else []), f"--window-size={max(w, 800)},{max(h, 600)}", "--screenshot=" + png, "file://" + svg]
    try: r = subprocess.run(a, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=40); dit = f"code {r.returncode} " + r.stderr.decode("utf-8", "replace")[-300:].replace("\n", " / ")
    except subprocess.TimeoutExpired: pass
    shutil.rmtree(P, ignore_errors=True); return "" if os.path.exists(png) else dit
def svg(nom, only=None, **q):
    with export_svg.Svg(C, only, **q) as e: t = e.build()
    open(os.path.join(D, nom + ".svg"), "w", encoding="utf-8").write(t); return t, e
def loin(a, b):
    """Écart d'un pixel à ce que l'autre image montre à un pixel à la ronde : le lissage des bords, fait en lumière par Blender et non par un navigateur, ne compte pas ; un décalage de plus d'un pixel ou une fausse couleur, si"""
    P = np.pad(b, ((1, 1), (1, 1), (0, 0)), mode="edge"); h, w, _ = b.shape
    V = np.stack([P[i:i + h, j:j + w] for i in range(3) for j in range(3)]); return np.maximum(np.maximum(V.min(0) - a, a - V.max(0)), 0).max(2)
def compare(nom, moyen=.6, gros=.0005, **q):
    """→ (texte, export). Écart sur 255, bords exceptés, et part des pixels à plus de 24 d'écart"""
    r = sc.render; w, h = r.resolution_x, r.resolution_y; f = sc.frame_current
    sc.eevee.taa_render_samples = 32; rendu("svg/" + nom, f); t, e = svg(nom, **q)
    print("DIT", nom, export_svg.told(e.drawn, e.lost), len(t))
    if CHROME:
        rate = chrome(os.path.join(D, nom + ".svg"), os.path.join(D, nom + "_chrome.png"), w, h)
        if rate: print("A PART", nom, "| Chrome n'a pas dessiné, rien à comparer :", rate, flush=True); return t, e
        a, b = (pixels.read_png(os.path.join(D, nom + x + ".png"))[..., :3] * 255 for x in ("", "_chrome")); b = b[:h, :w]
        if a.shape != b.shape: ok(nom + " : superposé", False, (a.shape, b.shape)); return t, e
        brut = float(np.abs(a - b).mean()); d = np.maximum(loin(a, b), loin(b, a)); m, g = float(d.mean()), float((d > 24).mean())
        pixels.png(os.path.join(D, nom + "_ecart.png"), np.dstack([np.clip(d * 4, 0, 255)] * 3).astype(np.uint8))
        ok(nom + " : superposé", m <= moyen and g <= gros, f"écart {m:.3f}/255, pixels faux {100 * g:.3f} %, pire {d.max():.0f} ; brut, bords compris {brut:.2f} ; couleur moyenne {a.mean((0, 1)).round()} et {b.mean((0, 1)).round()}")
    return t, e
