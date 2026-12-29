//! L'image telle que Blender la veut pour l'écrire dans un film : linéaire, multipliée par l'opacité, première ligne en bas.
use std::sync::OnceLock;

fn table() -> &'static [f32; 256] {
    static T: OnceLock<[f32; 256]> = OnceLock::new();
    T.get_or_init(|| std::array::from_fn(|i| {
        let v = i as f64 / 255.0;
        (if v <= 0.04045 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }) as f32
    }))
}

/// `octets` : RGBA sRGB, opacité non multipliée, première ligne en haut ; `sortie` : autant de nombres.
pub fn lineaire(octets: &[u8], largeur: usize, sortie: &mut [f32]) {
    let (t, ligne) = (table(), largeur * 4);
    let hauteur = octets.len() / ligne;
    let fils = std::thread::available_parallelism().map_or(1, |n| n.get()).min(8);
    let part = hauteur.div_ceil(fils).max(1);
    std::thread::scope(|s| {
        for (n, morceau) in sortie.chunks_mut(part * ligne).enumerate() {
            s.spawn(move || {
                for (i, vers) in morceau.chunks_exact_mut(ligne).enumerate() {
                    let y = (hauteur - 1 - (n * part + i)) * ligne;
                    for (d, o) in vers.chunks_exact_mut(4).zip(octets[y..y + ligne].chunks_exact(4)) {
                        let a = o[3] as f32 / 255.0;
                        for c in 0..3 {
                            d[c] = t[o[c] as usize] * a;
                        }
                        d[3] = a;
                    }
                }
            });
        }
    });
}

#[cfg(test)]
mod essais {
    #[test]
    fn haut_en_bas_et_multiplie() {
        let (l, h) = (3, 5);
        let mut o = vec![255u8; l * h * 4];
        o[0..4].copy_from_slice(&[255, 0, 188, 128]); // en haut à gauche
        let mut s = vec![9.0f32; l * h * 4];
        super::lineaire(&o, l, &mut s);
        let a = 128.0 / 255.0;
        let q = &s[(h - 1) * l * 4..][..4];
        assert!((q[0] - a).abs() < 1e-6 && q[1] == 0.0 && (q[2] - 0.5029 * a).abs() < 1e-3 && q[3] == a);
        assert!(s[..4].iter().all(|v| *v == 1.0));
    }
}
