"""Ce qui guide la main dans un montage ouvert : la ligne qui dit quoi faire, le chiffre près de la souris, l'entrée et la sortie, les marqueurs, le trou choisi, et là où tomberaient les plans qu'on tire ensemble"""
from . import edit_mode as M, marques
from .edit_rogne import COUPE, DEDANS, ENTRE, SUITE, VITESSE
from .style import ACCENT, ACCENT_HI, BG

DITS = {"V": "Tire un plan pour le déplacer, son bord pour le rogner. Alt : une copie. Cmd sur un bord : la suite suit", "A": "Clique : tout ce qui commence après part avec la souris. Maj : cette piste seulement",
        "C": "Clique sur un plan pour le couper", "H": "Tire pour te promener", SUITE: "Tire un bord : la suite se rapproche ou s'écarte, sans laisser de trou", COUPE: "Tire une coupe : un plan gagne ce que l'autre perd",
        VITESSE: "Tire un bord : le plan garde son contenu, et va plus vite ou plus lentement", DEDANS: "Tire le plan : l'image défile dedans, le plan reste à sa place", ENTRE: "Tire le plan : il coulisse, et ses voisins s'ajustent",
        "son": "Tire la ligne pour le volume, un rond pour un fondu. Alt et clic : 0 dB",
        "T": "Au bord d'un plan : rogner et refermer. Sur une coupe : la déplacer. En haut du plan : son contenu. En bas : le faire coulisser"}
VERT = "7FD6A4"


def conseil():
    return DITS.get(M.E.get("conseil") or M.E["outil"], DITS["V"])


def fantomes(g, m):
    """Où tomberaient les plans qu'on tire ensemble : [(rangée, seconde, durée, nom)]"""
    out = []
    for _n, son, p, s, d, nom in g["L"]:
        p += g["dp"] if son == g["son"] else 0
        r = m.nv + p - 1 if son else m.nv - p
        out.append((max(0, min(len(m.pistes) - 1, r)), s + g["d"] / m.ips, d, nom))
    return out


def passage(s):
    """(entrée, sortie) posées dans cette compo, en images, ou None"""
    return (s.frame_preview_start, s.frame_preview_end) if s.use_preview_range else None


def sur_la_regle(q, i, m, L):
    """L'entrée et la sortie, et les marqueurs"""
    s = M.scene_de(i)
    p, g = passage(s), L.x + L.g
    if p:
        x0, x1 = max(g, L.X(m.temps(p[0]))), L.X(m.temps(p[1] + 1))
        if x1 > g:
            q.rect((x0, L.y + L.regle, x1 - x0, L.h), ACCENT, .1)
            q.rect((x0, L.y + L.regle - 3, x1 - x0, 3), ACCENT_HI)
            for x in (x0, x1):
                q.rect((x - .75, L.y + 3, 1.5, L.regle - 3), ACCENT_HI)
    for k in s.timeline_markers:
        x = L.X(m.temps(k.frame))
        if g - 1 <= x < q.W:
            c = marques.tint(s, k)
            c = "".join(f"{round(max(0, min(1, v)) * 255):02X}" for v in c[:3]) if c else VERT
            q.rect((x - .5, L.y + L.regle, 1, L.h), c, .35)
            q.tri((x - 5, L.y + 2), (x + 5, L.y + 2), (x, L.y + 10), c)


def dessus(q, i, m, L, g):
    """Par-dessus les plans : le trou choisi, et les plans qu'on tire"""
    t = M.E.get("trou")
    if t and t[0] == i:
        from .edit_rogne import trou
        v = trou(m, t[1], t[2], t[3])
        r = m.nv + t[2] - 1 if t[1] else m.nv - t[2]
        if v and r < len(m.pistes):
            b = L.X(m.temps(v[0])), L.y + L.Y[r], (v[1] - v[0] + 1) / m.ips * L.pps, L.A[r]
            q.rect(b, "FFFFFF", .12, 3, "FFFFFF", 1.4)
            q.mot("Suppr referme ce trou", b[0] + 8, b[1] + b[3] / 2, b[2] - 14, "ECEAE7", 10.5)
    if g and g["k"] == "groupe" and g["bouge"]:
        non = g.get("non")
        for r, s, d, nom in fantomes(g, m):
            b = L.X(s), L.y + L.Y[r], d * L.pps, L.A[r]
            q.rect((b[0] + .5, b[1], b[2] - 1, b[3]), "D05050" if non else ACCENT, .45, 4, "FF9A9A" if non else ACCENT_HI, 1.6)
            q.mot(nom, b[0] + 6, b[1] + min(9, b[3] / 2), b[2] - 8, "FFFFFF", 10.5)


def ecran(q, g):
    """La ligne d'aide, et le chiffre du geste près de la souris"""
    if M.vue.ouvert and M.vue.e > .9 and not M.E["dit"]:
        q.couche()
        q.rect((0, q.H - 21, q.W, 21), BG, .92)
        q.mot(conseil(), 12, q.H - 10.5, q.W - 24, "D5D4D8", 11)
    if g and g.get("mot"):
        w = q.large(g["mot"], 11.5) + 16
        x, y = min(g["x"] + 14, q.W - w - 4), max(4, g["y"] - 34)
        q.couche()
        q.rect((x, y, w, 21), BG, .95, 5, ACCENT_HI, 1)
        q.mot(g["mot"], x + 8, y + 10.5, 0, "FFFFFF", 11.5)
