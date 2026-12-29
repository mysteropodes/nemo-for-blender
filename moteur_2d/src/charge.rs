//! Deux limites de Vello, qu'il franchit sans rien dire. La place réservée sur la carte est fixe : une image très chargée la dépasse et reste noire. Et il ne range que 256 cases de 256 points : le bas d'une image de 8K manque.
//! Ici : estimer la place avant chaque dessin et l'agrandir ; dessiner par bandes ce qui ne tient pas ; vérifier après coup que la place a suffi (un point témoin, marqué par fine.wgsl).

use std::sync::atomic::Ordering;
use vello::kurbo::{Affine, Rect};
use vello::wgpu;
use vello_encoding::NEMO_PLACES;

/// Octets d'un élément de chaque réserve : bin_data, tiles, lines, seg_counts, segments, blend_spill, ptcl
const OCTETS: [u64; 7] = [4, 8, 24, 8, 24, 4, 4];
/// Ce que Vello réserve d'ordinaire
const BASE: [u64; 7] = [1 << 18, 1 << 21, 1 << 21, 1 << 21, 1 << 21, 1 << 20, 1 << 23];
/// Côté d'une case, et combien Vello en range
const CASE: u32 = 256;
const CASES: u32 = 256;
/// Dessins vérifiés entre deux retours d'image
pub const TEMOINS: usize = 1024;
/// Ce que fine.wgsl écrit partout quand la place a manqué : une couleur sans opacité, qu'aucune image ne contient
const MANQUE: [u8; 4] = [255, 0, 255, 0];

pub struct Charge {
    taille: [f64; 2],
    carreaux: f64,
    cases: f64,
    lignes: f64,
    tour: f64,
    ouverts: u32,
    profond: u32,
    places: [u64; 7],
    marge: f64,
    plus: u64,
    tampon: wgpu::Buffer,
    faits: usize,
}

impl Charge {
    pub fn nouvelle(carte: &wgpu::Device) -> Self {
        let l = carte.limits();
        let tampon = carte.create_buffer(&wgpu::BufferDescriptor {
            label: Some("nemo-2d-temoins"),
            size: TEMOINS as u64 * 4,
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::COPY_SRC,
            mapped_at_creation: false,
        });
        Self { taille: [0.0; 2], carreaux: 0.0, cases: 0.0, lignes: 0.0, tour: 0.0, ouverts: 0, profond: 0, places: BASE, marge: 1.0, plus: l.max_storage_buffer_binding_size.min(l.max_buffer_size), tampon, faits: 0 }
    }

    pub fn commence(&mut self, taille: [u32; 2]) {
        self.taille = taille.map(f64::from);
        (self.carreaux, self.cases, self.lignes, self.tour, self.ouverts, self.profond) = (0.0, 0.0, 0.0, 0.0, 0, 0);
    }

    /// Une forme de plus. `tour` : la longueur de ses contours, dans son repère ; `points` : combien elle en a
    pub fn forme(&mut self, place: Affine, boite: Rect, tour: f64, points: usize) {
        let [l, h] = self.taille;
        let b = place.transform_rect_bbox(boite).intersect(Rect::new(0.0, 0.0, l, h));
        let (x, y) = (b.width().max(0.0), b.height().max(0.0));
        let [a, b, c, d, ..] = place.as_coeffs();
        let points = points as f64 + 4.0;
        self.carreaux += (x / 16.0 + 2.0) * (y / 16.0 + 2.0);
        self.cases += (x / 256.0 + 2.0) * (y / 256.0 + 2.0);
        self.lignes += points;
        self.tour += (tour * a.hypot(b).max(c.hypot(d))).min(points * (l + h));
    }

    pub fn rect(&mut self, place: Affine, r: Rect) {
        self.forme(place, r, 2.0 * (r.width() + r.height()), 4);
    }

    /// Un groupe s'ouvre, découpé par une forme déjà comptée
    pub fn ouvre(&mut self) {
        self.ouverts += 1;
        self.profond = self.profond.max(self.ouverts);
    }

    pub fn ferme(&mut self) {
        self.ouverts = self.ouverts.saturating_sub(1);
    }

    /// De quoi dessiner ce qui vient d'être compté, en bandes de tant de points de haut
    fn voulu(&self, haut: u32) -> [f64; 7] {
        let n = (self.taille[1] / f64::from(haut)).max(1.0);
        let part = if n > 1.0 { (1.5 / n).min(1.0) } else { 1.0 };            // les calques ne se partagent pas également entre les bandes
        let ecran = (self.taille[0] / 16.0).ceil() * (self.taille[1].min(f64::from(haut)) / 16.0).ceil();
        let coupes = (self.tour / 16.0 * 1.5 + self.lignes * 2.0) * part;
        let carreaux = self.carreaux * part;
        // dans la liste d'un carreau : 64 mots d'office, puis par paquets de 256 ; une forme en prend une dizaine au plus
        let listes = ecran * 64.0 + carreaux * 10.0 + ecran.min(carreaux / 5.0) * 256.0;
        let pile = f64::from(self.profond.saturating_sub(4)) * 256.0 * ecran;
        [self.cases, carreaux, self.lignes, coupes, coupes, pile, listes].map(|v| v * self.marge)
    }

    fn plus(&self, i: usize) -> u64 {
        self.plus / OCTETS[i] * 9 / 10
    }

    /// Réserve la place du prochain dessin → la hauteur des bandes ; toute l'image, si elle tient
    pub fn reserve(&mut self) -> u32 {
        let [l, h] = self.taille.map(|v| v as u32);
        let mut haut = CASES / l.div_ceil(CASE).max(1) * CASE;
        if haut >= h {
            haut = h;
        }
        while haut > CASE && self.voulu(haut).iter().enumerate().any(|(i, v)| *v as u64 > self.plus(i)) {
            haut = (haut / 2).next_multiple_of(CASE);
        }
        for (i, v) in self.voulu(haut).into_iter().enumerate() {
            let v = v as u64;
            if v > self.places[i] {                     // un peu plus que demandé : une scène qui grossit ne change pas de réserve à chaque image
                self.places[i] = (v + v / 4).min(self.plus(i)).max(self.places[i]);
            }
            NEMO_PLACES[i].store(self.places[i].min(u64::from(u32::MAX)) as u32, Ordering::Relaxed);
        }
        haut
    }

    #[cfg(test)]
    pub fn etrangle(&mut self) {
        (self.places, self.marge) = ([1 << 14; 7], 1e-3);
    }

    /// Garde un point de l'image qui vient d'être dessinée
    pub fn temoigne(&mut self, carte: &wgpu::Device, file: &wgpu::Queue, texture: &wgpu::Texture) {
        let rang = self.faits.min(TEMOINS - 1);
        self.faits += 1;
        let mut ordres = carte.create_command_encoder(&Default::default());
        let vers = wgpu::TexelCopyBufferInfo { buffer: &self.tampon, layout: wgpu::TexelCopyBufferLayout { offset: rang as u64 * 4, bytes_per_row: None, rows_per_image: None } };
        ordres.copy_texture_to_buffer(texture.as_image_copy(), vers, wgpu::Extent3d { width: 1, height: 1, depth_or_array_layers: 1 });
        file.submit(Some(ordres.finish()));
    }

    /// Les témoins depuis le dernier retour → (où ils sont, combien)
    pub fn temoins(&mut self) -> (&wgpu::Buffer, usize) {
        let n = std::mem::take(&mut self.faits).min(TEMOINS);
        (&self.tampon, n)
    }

    /// Lève une erreur si un dessin a manqué de place, et en prévoit deux fois plus pour la suite
    pub fn verifie(&mut self, points: &[u8]) -> Result<(), String> {
        if points.chunks_exact(4).all(|p| p != MANQUE) {
            return Ok(());
        }
        self.marge *= 2.0;
        self.places = std::array::from_fn(|i| (self.places[i] * 2).min(self.plus(i)));
        Err("la carte graphique a manqué de place pour cette image : elle est trop grande ou trop chargée. Une réserve plus grande est prête, il faut la redessiner".into())
    }
}
