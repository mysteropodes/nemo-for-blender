"""L'image de chaque compo filmée, gardée à part : elle ressert quand le même moment revient, ou quand on n'a changé que le reste de la compo. Son nom dit tout ce qu'on y voit ; il n'y a donc rien à vider."""
import gpu
from . import apercu_cles, fusion_tranches
from .apercu_memoire import Reserve

RESERVE = Reserve(1 << 29)                              # pris sur la mémoire de l'aperçu, voir apercu_garde.limite


def cle(scene, k, regard, tailles, at):
    """regard : les réglages des compos filmées ; tailles : celles de leurs images. None : on n'est plus sûr de ce qu'elle montre"""
    q = apercu_cles.filmee(scene, k, scene.frame_current)
    return q and (q, str(regard), tuple(tailles.values()), at[3].shading.type)


def prete(c, n):
    """Gardée, en n échantillons au moins ?"""
    return c is not None and RESERVE.finesse(c) >= n


def pose(c, toile, n):
    """Garde une copie de ce qui vient d'être filmé"""
    octets = toile.width * toile.height * 8
    if c is None or prete(c, n) or octets > RESERVE.limite // 4:
        return
    t = gpu.types.GPUTexture((toile.width, toile.height), format="RGBA16F")
    with gpu.types.GPUFrameBuffer(color_slots=[t]).bind():
        fusion_tranches._pass("TEL", toile.texture_color, toile.texture_color, (0.0, 0.0, 1.0))
    RESERVE.pose(c, t, octets, n)
    while RESERVE.total > RESERVE.limite:               # la plus anciennement servie laisse sa place
        RESERVE.ote(min(RESERVE.images, key=lambda q: RESERVE.images[q][3]))
    RESERVE.partis.clear()                              # ici, la carte graphique est à nous : elle peut se libérer
