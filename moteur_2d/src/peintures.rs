//! Les images qui remplissent une forme : une photo, un dégradé, une scène 3D.

use vello::kurbo::Affine;
use vello::peniko::{Blob, Extend, ImageAlphaType, ImageBrush, ImageData, ImageFormat, ImageQuality};

/// Au-delà, Vello laisserait l'image de côté sans le dire
const PLUS: u32 = 8192;

/// Une image et ses réductions, de moitié en moitié : rapetissée, elle ne scintille pas
pub struct Peinture {
    images: Vec<ImageBrush>,
    /// d'un pixel de l'image au repère de la forme
    place: Affine,
    /// lue telle quelle par fine.wgsl : une image linéaire sans plafond, ou la table d'une vue
    brute: bool,
}

/// Ce que contiennent les pixels
#[derive(Clone, Copy, PartialEq)]
pub enum Sorte {
    /// couleurs d'écran, multipliées par l'opacité en linéaire
    Multipliee,
    /// couleurs d'écran, sans l'opacité
    Droite,
    /// linéaire et sans plafond, multipliée : deux points pour un, en nombres courts
    Large,
    /// la table d'une vue de Blender
    Vue,
}

fn lineaire(v: u8) -> f32 {
    let c = f32::from(v) / 255.0;
    if c <= 0.040_45 { c / 12.92 } else { ((c + 0.055) / 1.055).powf(2.4) }
}

fn code(v: f32) -> u8 {
    let s = if v <= 0.003_130_8 { v * 12.92 } else { 1.055 * v.powf(1.0 / 2.4) - 0.055 };
    (s * 255.0).round().clamp(0.0, 255.0) as u8
}

/// La moitié d'une image dont les couleurs sont multipliées en linéaire puis codées
fn moitie(p: &[u8], w: usize, h: usize, dec: &[f32; 256]) -> (Vec<u8>, usize, usize) {
    let (l, k) = (w.div_ceil(2), h.div_ceil(2));
    let mut out = vec![0; l * k * 4];
    for (y, ligne) in out.chunks_exact_mut(l * 4).enumerate() {
        let (a, b) = (2 * y * w * 4, (2 * y + 1).min(h - 1) * w * 4);
        for (x, q) in ligne.chunks_exact_mut(4).enumerate() {
            let (c, d) = (2 * x * 4, (2 * x + 1).min(w - 1) * 4);
            let coins = [&p[a + c..a + c + 4], &p[a + d..a + d + 4], &p[b + c..b + c + 4], &p[b + d..b + d + 4]];
            for i in 0..3 {
                q[i] = code(coins.iter().map(|r| dec[r[i] as usize]).sum::<f32>() / 4.0);
            }
            q[3] = (coins.iter().map(|r| u32::from(r[3])).sum::<u32>() as f32 / 4.0).round() as u8;
        }
    }
    (out, l, k)
}

impl Peinture {
    /// `reduit` : préparer les réductions
    pub fn nouvelle(largeur: u32, hauteur: u32, mut pixels: Vec<u8>, sorte: Sorte, reduit: bool, place: Affine) -> Result<Self, String> {
        if largeur == 0 || hauteur == 0 || largeur > PLUS || hauteur > PLUS {
            return Err(format!("image de taille impossible : {largeur} × {hauteur}"));
        }
        let dec: [f32; 256] = std::array::from_fn(|i| lineaire(i as u8));
        if sorte == Sorte::Droite {
            for q in pixels.chunks_exact_mut(4).filter(|q| q[3] != 255) {
                let a = f32::from(q[3]) / 255.0;
                for i in 0..3 {
                    q[i] = code(dec[q[i] as usize] * a);
                }
            }
        }
        let (mut w, mut h) = (largeur as usize, hauteur as usize);
        let mut images = vec![];
        loop {
            let suite = (reduit && w.max(h) > 16).then(|| moitie(&pixels, w, h, &dec));
            let q = ImageBrush::new(ImageData { data: Blob::from(pixels), format: ImageFormat::Rgba8, alpha_type: ImageAlphaType::AlphaPremultiplied, width: w as u32, height: h as u32 });
            images.push(match sorte {
                Sorte::Large => q.with_x_extend(Extend::Reflect),
                Sorte::Vue => q.with_y_extend(Extend::Reflect),
                _ => q,
            });
            let Some(q) = suite else { break };
            (pixels, w, h) = q;
        }
        Ok(Self { images, place, brute: matches!(sorte, Sorte::Large | Sorte::Vue) })
    }

    pub fn niveaux(&self) -> usize {
        self.images.len()
    }

    /// La réduction qui convient à cette place à l'écran
    pub fn niveau(&self, ecran: Affine) -> usize {
        let m = (ecran * self.place).as_coeffs();
        let taille = m[0].hypot(m[1]).max(m[2].hypot(m[3]));       // pixels de l'écran par pixel de l'image
        ((1.0 / taille.max(1e-6)).log2().round().max(0.0) as usize).min(self.images.len() - 1)
    }

    /// D'un pixel de cette réduction au repère de la forme
    pub fn place(&self, niveau: usize) -> Affine {
        let (une, i) = (&self.images[0].image, &self.images[niveau].image);
        self.place * Affine::scale_non_uniform(f64::from(une.width) / f64::from(i.width), f64::from(une.height) / f64::from(i.height))
    }

    pub fn pixels(&self, niveau: usize) -> (&[u8], u32, u32) {
        let i = &self.images[niveau].image;
        (i.data.data(), i.width, i.height)
    }

    /// L'image à prendre pour cette place à l'écran, et où la mettre dans la forme
    pub fn pinceau(&self, ecran: Affine, opacite: f32) -> (ImageBrush, Affine) {
        let m = (ecran * self.place).as_coeffs();
        let droite = m[..4] == [1.0, 0.0, 0.0, 1.0] && m[4].fract() == 0.0 && m[5].fract() == 0.0;
        let n = self.niveau(ecran);
        let q = if droite || self.brute { ImageQuality::Low } else { ImageQuality::Medium };       // pixel sur pixel, elle se relit telle quelle
        (self.images[n].clone().with_quality(q).with_alpha(opacite), self.place(n))
    }
}
