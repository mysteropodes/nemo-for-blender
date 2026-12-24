"""Détoure un sujet avec SAM 2, lancé par le Python que l'utilisateur a choisi dans les préférences : Blender et le kit ne contiennent ni PyTorch, ni le modèle.
python roto_sam2.py <modèle.pt> <images> <masques> <travail.json>    travail : {"image": numéro, "points": [[x, y, 1 ou 0]]}, x et y de 0 à 1 depuis le haut à gauche
Rend <masques>/<numéro>_1.png, puis <numéro>.ok."""
import json
import os
import sys


def reglage(modele):
    """Le fichier de réglages qui va avec le modèle, d'après son nom d'origine"""
    n = os.path.basename(modele).lower()
    taille = next((c for k, c in (("tiny", "t"), ("small", "s"), ("base_plus", "b+"), ("large", "l")) if k in n), "t")
    return f"configs/sam2.1/sam2.1_hiera_{taille}.yaml" if "2.1" in n else f"configs/sam2/sam2_hiera_{taille}.yaml"


def main(modele, images, masques, travail):
    import numpy as np
    import torch
    from PIL import Image
    from sam2.build_sam import build_sam2_video_predictor
    ou = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    with open(travail, encoding="utf-8") as f:
        t = json.load(f)
    K = sorted(int(n[:-4]) for n in os.listdir(images) if n.endswith(".jpg"))
    sam = build_sam2_video_predictor(reglage(modele), modele, device=ou)
    with torch.inference_mode():
        e = sam.init_state(video_path=images, offload_video_to_cpu=True)
        P = np.array(t["points"], np.float32)
        ici = K.index(t["image"])
        sam.add_new_points_or_box(e, frame_idx=ici, obj_id=1, points=P[:, :2] * (e["video_width"], e["video_height"]), labels=P[:, 2].astype(np.int32))
        for envers in (False, True):
            for i, _objets, m in sam.propagate_in_video(e, start_frame_idx=ici, reverse=envers):
                a = (torch.sigmoid(m[0, 0]) * 255).byte().cpu().numpy()
                Image.fromarray(a, "L").save(os.path.join(masques, f"{K[i]:05d}_1.png"))
                with open(os.path.join(masques, f"{K[i]:05d}.ok"), "w") as f:
                    f.write("1")


if __name__ == "__main__":
    main(*sys.argv[1:5])
