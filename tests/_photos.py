"""Provisoire : écrit les captures des essais dans le journal, réduites, pour les regarder sans télécharger les fichiers joints"""
import base64, glob, io, os, sys
from PIL import Image
par = {}
for p in sorted(glob.glob(os.path.join(sys.argv[1], "out", "**", "*.png"), recursive=True), key=os.path.getmtime): par.setdefault(os.path.dirname(p), []).append(p)
for d, L in par.items():
    n = 20 if "langues_ecran" in d else 4; L = L if len(L) <= n else [L[round(i * (len(L) - 1) / (n - 1))] for i in range(n)]
    for p in L:
        try: im = Image.open(p).convert("RGB")
        except Exception as e: print("PHOTO ratée", p, e); continue
        im.thumbnail((1500, 1500)); b = io.BytesIO(); im.save(b, "JPEG", quality=62); t = base64.b64encode(b.getvalue()).decode(); nom = os.path.basename(d) + "__" + os.path.basename(p)[:-4]
        for i in range(0, len(t), 6000): print(f"@@{nom}@{i // 6000}@{t[i:i + 6000]}")
