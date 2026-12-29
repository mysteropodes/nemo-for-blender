"""Flou de mouvement ajouté à une vidéo : un disque avance de 8 points par image sur un fond immobile. Il doit s'étaler autant que l'obturateur est ouvert, le fond rester net, et tout revenir quand on l'enlève"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import flou_film as F, image_entre as I
Y, X = np.mgrid[0:180, 0:320]; FOND = 60 + 25 * np.sin(X / 9) * np.sin(Y / 7)
def image(i, pas=8, y=60, fond=FOND):
    a = np.repeat(fond[..., None], 3, 2); d = np.hypot(X - 60 - pas * i, Y - y); a[d < 24] = np.stack([235 - 1.5 * d, 40 + 2 * d, 30 + 0 * d], -1)[d < 24]; return a.clip(0, 255).astype(np.float32)
def etale(q, y=60): L = q[y - 4:y + 4, :, 0].mean(0); return float((np.clip(L - 95, 0, None) > 8).sum())
def entre(L): E = {}; return lambda i: E.setdefault(i, I.Entre(L[i], L[i + 1])) if 0 <= i < len(L) - 1 else None
L = [image(i) for i in range(4)]; e = entre(L); net = etale(L[1])
ok("l'ouverture : 180° fait une demi-image, 720° deux, jamais plus que les voisines", F.ouvert(180, 1) == .25 and F.ouvert(360, .5) == .25 and F.ouvert(720, 3) == 1)
ok("il voit de combien ça bouge", abs(F.chemin(e(1)) - 8) < 1, F.chemin(e(1)))
q = F.moyenne(e, 1.0, F.ouvert(360, 1)); d = etale(q) - net; ok("360° : le disque s'étale d'environ un pas", 4 <= d <= 10, d)
h = F.moyenne(e, 1.0, F.ouvert(180, 1)); ok("180° : deux fois moins", 1 <= etale(h) - net < d, etale(h) - net)
c = (q[56:64, :, 0].mean(0) - 95).clip(0); ok("il reste centré là où il était", abs((c * np.arange(320)).sum() / c.sum() - 68) < 1.2, (c * np.arange(320)).sum() / c.sum())
ok("le fond immobile reste net", np.abs(q[110:, :] - L[1][110:, :]).max() < 1.5 and np.abs(q[:, 200:] - L[1][:, 200:]).max() < 1.5, np.abs(q[110:, :] - L[1][110:, :]).max())
ok("rien ne bouge : l'image telle quelle", F.moyenne(entre([L[0]] * 3), 1.0, .5) is not None and np.abs(F.moyenne(entre([L[0]] * 3), 1.0, .5) - L[0]).max() < .01)
ok("première et dernière image : ce qui existe suffit", all(np.abs(F.moyenne(e, x, .5)[110:] - L[0][110:]).max() < 1.5 for x in (0.0, 3.0)) and F.moyenne(lambda i: None, 0.0, .5) is None)
g = np.random.default_rng(3); autre = lambda: np.kron(g.uniform(0, 255, (12, 20, 3)), np.ones((15, 16, 1))).astype(np.float32); a, b = autre(), autre(); q = F.moyenne(entre([a, a, b, b]), 1.0, 1.0); ok("un changement de plan ne se mélange pas", np.abs(q - a).max() < 1.5, np.abs(q - a).max())
A = [np.concatenate([p, np.where(p[..., :1] > 120, 255, 0)], -1) for p in L]; q = F.moyenne(entre(A), 1.0, .5); ok("la transparence suit", q.shape[2] == 4 and q[..., 3].max() > 250 and ((q[..., 3] > 20) & (q[..., 3] < 235)).any())
