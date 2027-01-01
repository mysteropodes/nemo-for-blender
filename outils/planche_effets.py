"""Réunit les vignettes rendues par vignettes_effets.py en une seule planche : nemo_kit/icons/effets.jpg, et l'ordre des effets dans effets.json. Demande Pillow.
python3 outils/planche_effets.py <dossier> [anime] refait tout ; « ajoute » met à la fin les seuls effets du dossier que la planche n'a pas encore, ou remplace leur image"""
import json, math, os, sys
from PIL import Image
src, W, H, COLS = sys.argv[1], 192, 108, 10
ici = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nemo_kit", "icons")
LARGE = set("bend bezier maille pin transfo warp wave lens extrude shatter rays haze".split())      # ce qui sort du cadre se montre de plus loin
FOND = (18, 20, 30, 255)


def carre(chemin, k, w1, h1):
    """L'image sur son fond, recadrée et réduite"""
    i = Image.open(chemin).convert("RGBA"); f = Image.new("RGBA", i.size, FOND); f.alpha_composite(i)
    w, h = f.size; q = .5 * (1 - (.62 if k in LARGE else .5))
    return f.convert("RGB").crop((round(w * q), round(h * q), round(w * (1 - q)), round(h * (1 - q)))).resize((w1, h1), Image.LANCZOS)


NEUFS = sorted(f[:-4] for f in os.listdir(src) if f.endswith(".png") and f not in ("paysage.png", "bosses.png"))
ajoute = sys.argv[2:] == ["ajoute"]
avant = json.load(open(ici + "/effets.json", encoding="utf-8")) if ajoute else {"effets": [], "anime": [], "boucle": []}
L = avant["effets"] + [k for k in NEUFS if k not in avant["effets"]]
rows = math.ceil(len(L) / COLS); p = Image.new("RGB", (COLS * W, rows * H))
if ajoute: p.paste(Image.open(ici + "/effets.jpg"), (0, 0))
for k in NEUFS: p.paste(carre(f"{src}/{k}.png", k, W, H), (L.index(k) % COLS * W, L.index(k) // COLS * H))
p.save(ici + "/effets.jpg", quality=92 if ajoute else 86, optimize=True, subsampling=0)
D = {**avant, "colonnes": COLS, "rangees": rows, "effets": L}
print(len(L), "effets", p.size, os.path.getsize(ici + "/effets.jpg") // 1024, "ko")

if ajoute or sys.argv[2:] == ["anime"]:                 # une petite planche de douze images par effet, lue au survol
    TOUR = set("newton lyapunov apollon frac3d bruit pellicule volutes fuites secousse holo niveaux sphere frappe feu pluie hue ramp wave kaleido relief grains particles shatter haze caustic ondes reseau spectrum scope echo poster rope fractal turb bolt rough aqua palette cells stars fluide ripple crt vhs glitch boil speed".split())      # tournent en boucle ; les autres vont et viennent
    out, K = ici + "/effets", sorted({f[:-7] for f in os.listdir(src + "/anime") if f.endswith("_11.png")}); os.makedirs(out, exist_ok=True)
    for k in K:
        p = Image.new("RGB", (4 * 160, 3 * 90))
        for n in range(12): p.paste(carre(f"{src}/anime/{k}_{n:02}.png", k, 160, 90), (n % 4 * 160, n // 4 * 90))
        p.save(f"{out}/{k}.webp", quality=74, method=6)
    K = sorted({*avant["anime"], *K}); D.update(boucle=sorted(TOUR & set(K)), anime=K)
    print(len(K), "animés", sum(os.path.getsize(f"{out}/{k}.webp") for k in K) // 1024, "ko")
with open(ici + "/effets.json", "w", encoding="utf-8") as f: json.dump(D, f)
