//! Une pile de calques devient une seule scène Vello, dessinée en un passage sur la carte.
//! La mise en place de la carte et du rendu vient de `native-engine/src/compositor.rs` de Nemo (même licence).
//! Là-bas chaque calque fondu a sa propre texture ; ici le dernier nuanceur connaît les modes du kit, donc un seul passage suffit.

use crate::charge::Charge;
use crate::cumul::Cumul;
use crate::halos::{self, Halos, Pret};
use crate::peintures::Peinture;
use crate::photos::Photos;
use crate::recettes::{Calcul, Recettes};
use crate::retour::Retour;
use std::collections::HashMap;
use std::time::Instant;
use vello::kurbo::{Affine, BezPath, Rect, Shape};
use vello::peniko::{BlendMode, Brush, Color, Compose, Fill, ImageBrush, Mix};
use vello::{wgpu, AaConfig, AaSupport, RenderParams, Renderer, RendererOptions, Scene};

/// 64 octets, l'ordre du contrat
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Calque {
    forme: u32,
    mode: u32,
    opacite: f32,
    couleur: [f32; 3],
    matrice: [f32; 6],
    genre: u32,
    rayon: f32,
    peinture: u32,
    /// pour une photo floue : 1 si ses bords se prolongent
    tendu: u32,
}

/// Les genres au-delà des formes et des halos
const OUVRE: u32 = 3;
const FERME: u32 = 4;
const PHOTO: u32 = 5;

/// Les modes de fusion_modes.ORDER, puis ceux du moteur (fabrique_modes.PLUS)
const MODES: u32 = 37;
/// Ajouté à un mode : la transparence de ce qui est dessous ne change pas
const GARDE: u32 = 56;
const LUMIERE: u32 = 32;
/// STENCIL_ALPHA, STENCIL_LUMA et GARDE : ils effacent aussi ce qui est hors du calque
const DEHORS: [u32; 3] = [28, 29, 33];

struct Forme {
    trace: BezPath,
    boite: Rect,
    regle: Fill,
    tour: f64,
    points: usize,
}

pub struct Moteur {
    pub fond: [f32; 4],
    largeur: u32,
    hauteur: u32,
    adaptateur: wgpu::Adapter,
    carte: wgpu::Device,
    file: wgpu::Queue,
    rendu: Renderer,
    scene: Scene,
    formes: HashMap<u32, Forme>,
    peintures: HashMap<u32, Peinture>,
    halos: Halos,
    photos: Photos,
    recettes: Recettes,
    cumul: Option<Cumul>,
    charge: Charge,
    bande: Option<wgpu::Texture>,
    /// l'image où sont rangés tous les halos
    grande: Option<ImageBrush>,
    texture: wgpu::Texture,
    vue: wgpu::TextureView,
    retour: Retour,
}

fn image(carte: &wgpu::Device, largeur: u32, hauteur: u32) -> wgpu::Texture {
    carte.create_texture(&wgpu::TextureDescriptor {
        label: Some("nemo-2d-image"),
        size: wgpu::Extent3d { width: largeur, height: hauteur, depth_or_array_layers: 1 },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: wgpu::TextureFormat::Rgba8Unorm,
        usage: wgpu::TextureUsages::STORAGE_BINDING | wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_SRC | wgpu::TextureUsages::COPY_DST,
        view_formats: &[],
    })
}

fn ecran(v: f32) -> u8 {
    let v = v.clamp(0.0, 1.0);
    let s = if v <= 0.003_130_8 { v * 12.92 } else { 1.055 * v.powf(1.0 / 2.4) - 0.055 };
    (s * 255.0).round() as u8
}

/// Le rang du mode voyage dans les deux octets du mode de Vello ; `nemo_mode` le relit dans fine.wgsl
fn melange(mode: u32) -> BlendMode {
    const HAUT: [Mix; 8] = [Mix::Multiply, Mix::Screen, Mix::Overlay, Mix::Darken, Mix::Lighten, Mix::ColorDodge, Mix::ColorBurn, Mix::HardLight];
    const BAS: [Compose; 14] = [
        Compose::Clear,
        Compose::Copy,
        Compose::Dest,
        Compose::SrcOver,
        Compose::DestOver,
        Compose::SrcIn,
        Compose::DestIn,
        Compose::SrcOut,
        Compose::DestOut,
        Compose::SrcAtop,
        Compose::DestAtop,
        Compose::Xor,
        Compose::Plus,
        Compose::PlusLighter,
    ];
    if mode == 0 {
        return BlendMode::new(Mix::Normal, Compose::SrcOver);
    }
    BlendMode::new(HAUT[(mode / 14) as usize], BAS[(mode % 14) as usize])
}

impl Moteur {
    pub fn ouvre(largeur: u32, hauteur: u32) -> Result<Self, String> {
        let instance = wgpu::Instance::new(wgpu::InstanceDescriptor {
            backends: wgpu::Backends::PRIMARY,
            ..wgpu::InstanceDescriptor::new_without_display_handle()
        });
        let adaptateur = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions {
            power_preference: wgpu::PowerPreference::HighPerformance,
            force_fallback_adapter: false,
            compatible_surface: None,
        }))
        .map_err(|e| format!("pas de carte graphique : {e}"))?;
        let plus = adaptateur.limits().max_texture_dimension_2d;
        if largeur == 0 || hauteur == 0 || largeur > plus || hauteur > plus {
            return Err(format!("taille impossible : {largeur} × {hauteur}"));
        }
        let (carte, file) = pollster::block_on(adaptateur.request_device(&wgpu::DeviceDescriptor {
            label: Some("nemo-2d"),
            required_limits: adaptateur.limits(),
            ..Default::default()
        }))
        .map_err(|e| format!("la carte graphique refuse : {e}"))?;
        let rendu = Renderer::new(&carte, RendererOptions { antialiasing_support: AaSupport::area_only(), ..Default::default() }).map_err(|e| format!("nuanceurs : {e}"))?;
        let texture = image(&carte, largeur, hauteur);
        let vue = texture.create_view(&Default::default());
        let retour = Retour::nouveau(largeur, hauteur);
        let halos = Halos::nouveau(&carte);
        let photos = Photos::nouveau(&carte);
        let recettes = Recettes::nouveau(&carte);
        let charge = Charge::nouvelle(&carte);
        Ok(Self { fond: [0.0; 4], largeur, hauteur, adaptateur, carte, file, rendu, scene: Scene::new(), formes: HashMap::new(), peintures: HashMap::new(), halos, photos, recettes, cumul: None, charge, bande: None, grande: None, texture, vue, retour })
    }

    pub fn carte(&self) -> String {
        let i = self.adaptateur.get_info();
        format!("{} ({:?})", i.name, i.backend)
    }

    pub fn octets(&self) -> usize {
        self.largeur as usize * self.hauteur as usize * 4
    }

    pub fn forme(&mut self, numero: u32, tailles: &[u32], points: &[f32], regle: u32) -> Result<(), String> {
        if points.iter().any(|p| !p.is_finite()) {
            return Err(format!("forme {numero} : un point n'est pas un nombre"));
        }
        let mut trace = BezPath::new();
        let mut reste = points.chunks_exact(2).map(|p| (f64::from(p[0]), f64::from(p[1])));
        for n in tailles {
            for (i, p) in reste.by_ref().take(*n as usize).enumerate() {
                if i == 0 {
                    trace.move_to(p);
                } else {
                    trace.line_to(p);
                }
            }
            if *n > 0 {
                trace.close_path();
            }
        }
        let boite = trace.bounding_box();
        let tour = trace.segments().map(|s| vello::kurbo::ParamCurveArclen::arclen(&s, 1.0)).sum();
        let regle = if regle == 1 { Fill::EvenOdd } else { Fill::NonZero };
        self.formes.insert(numero, Forme { trace, boite, regle, tour, points: points.len() / 2 });
        self.halos.forme(numero, tailles, points);
        Ok(())
    }

    pub fn peinture(&mut self, numero: u32, p: Peinture) {
        self.peintures.insert(numero, p);
        self.recettes.oublie(&mut self.rendu, numero);
        self.photos.change(numero);
    }

    /// Une image dont une matière a besoin
    pub fn source(&mut self, numero: u32, taille: [u32; 2], pixels: &[u8]) -> Result<(), String> {
        self.recettes.source(&self.carte, &self.file, numero, taille, pixels)
    }

    /// Une image que la carte calcule elle-même
    pub fn calcul(&mut self, numero: u32, c: &Calcul) -> Result<(), String> {
        self.recettes.calcule(&self.carte, &self.file, &mut self.rendu, numero, c)
    }

    /// Une image calculée, adoucie dans une autre
    pub fn floute(&mut self, vers: u32, de: u32, ecart: f32, tendu: bool, lue: bool) -> Result<(), String> {
        self.recettes.floute(&self.carte, &self.file, &mut self.rendu, [vers, de], ecart, tendu, lue)
    }

    /// Combien va le bord progressif de chaque point d'une forme déjà envoyée
    pub fn largeurs(&mut self, numero: u32, valeurs: &[f32]) -> Result<(), String> {
        self.halos.largeurs(numero, valeurs)
    }

    fn empile(&mut self, calques: &[Calque]) -> Result<(), String> {
        let mut emplois: HashMap<u32, u32> = HashMap::new();
        let mut prets = self.halos(calques)?.into_iter();
        self.scene.reset();
        self.charge.commence([self.largeur, self.hauteur]);
        let mut ouverts = 0u32;
        for c in calques {
            if c.mode % GARDE >= MODES || c.mode >= 2 * GARDE {
                return Err(format!("mode de fusion {} inconnu", c.mode));
            }
            if !c.matrice.iter().all(|v| v.is_finite()) {
                return Err("position impossible".into());
            }
            match c.genre {
                OUVRE => {
                    self.groupe(c.mode, c.opacite.clamp(0.0, 1.0));
                    ouverts += 1;
                }
                FERME if ouverts > 0 => {
                    self.scene.pop_layer();
                    self.charge.ferme();
                    ouverts -= 1;
                }
                halos::FLOU | halos::LUEUR | halos::DOUX => self.halo(c, &prets.next().ok_or("halo perdu")?)?,
                0 if c.peinture != 0 && self.recettes.connait(c.peinture) => {
                    let place = Affine::new(c.matrice.map(f64::from));
                    let faite = self.recettes.pinceau(&self.carte, &mut self.rendu, c.peinture, place)?;
                    self.plein(c, Some(faite))?;
                }
                0 => self.plein(c, None)?,
                PHOTO => {
                    let p = self.peintures.get(&c.peinture).ok_or_else(|| format!("image {} jamais envoyée", c.peinture))?;
                    let n = emplois.entry(c.peinture).or_insert(0);
                    *n += 1;
                    let place = Affine::new(c.matrice.map(f64::from));
                    let floue = self.photos.floue(&self.carte, &self.file, &mut self.rendu, (c.peinture, *n), p, c.rayon, c.tendu == 1, place)?;
                    self.plein(c, Some(floue))?;
                }
                g => return Err(format!("calque de genre {g} inattendu")),
            }
        }
        if ouverts > 0 { Err("un groupe n'est pas refermé".into()) } else { Ok(()) }
    }

    /// Ouvre un groupe de la taille de l'image
    fn groupe(&mut self, mode: u32, opacite: f32) {
        let partout = Rect::new(0.0, 0.0, f64::from(self.largeur), f64::from(self.hauteur));
        self.scene.push_layer(Fill::NonZero, melange(mode), opacite, Affine::IDENTITY, &partout);
        self.charge.rect(Affine::IDENTITY, partout);
        self.charge.ouvre();
    }

    /// Une forme remplie d'une couleur ou d'une image. `floue` : l'image déjà adoucie ou calculée qui la remplace
    fn plein(&mut self, c: &Calque, floue: Option<(ImageBrush, Affine)>) -> Result<(), String> {
        let f = self.formes.get(&c.forme).ok_or_else(|| format!("forme {} jamais envoyée", c.forme))?;
        let place = Affine::new(c.matrice.map(f64::from));
        let [r, v, b] = c.couleur.map(ecran);
        let direct = c.mode == 0 && (c.opacite >= 1.0 || c.peinture != 0);
        let opacite = c.opacite.clamp(0.0, 1.0);
        let (pinceau, dedans): (Brush, _) = match (c.peinture, floue) {
            (_, Some((p, k))) => (p.with_alpha(if direct { opacite } else { 1.0 }).into(), Some(k)),
            (0, _) => (Color::from_rgb8(r, v, b).into(), None),
            (n, _) => {
                let p = self.peintures.get(&n).ok_or_else(|| format!("image {n} jamais envoyée"))?;
                let (p, k) = p.pinceau(place, if direct { opacite } else { 1.0 });
                (p.into(), Some(k))
            }
        };
        let (boite, tour, points) = (f.boite, f.tour, f.points);
        self.charge.forme(place, boite, tour, points);
        if direct {
            self.scene.fill(f.regle, place, &pinceau, dedans, &f.trace);
            return Ok(());
        }
        if DEHORS.contains(&(c.mode % GARDE)) {
            self.groupe(c.mode, opacite);
            let f = &self.formes[&c.forme];
            self.scene.fill(f.regle, place, &pinceau, dedans, &f.trace);
        } else {
            // la forme découpe un aplat un peu plus grand qu'elle : ses bords ne comptent qu'une fois
            let l = (f.boite.width() + f.boite.height()).max(1e-3);
            self.scene.push_layer(f.regle, melange(c.mode), opacite, place, &f.trace);
            self.scene.fill(Fill::NonZero, place, &pinceau, dedans, &f.boite.inflate(l, l));
            self.charge.rect(place, boite.inflate(l, l));
            self.charge.ouvre();
        }
        self.scene.pop_layer();
        self.charge.ferme();
        Ok(())
    }

    /// Demande tous les halos de l'image d'avance : ils se calculent ensemble, avant le dessin
    fn halos(&mut self, calques: &[Calque]) -> Result<Vec<Pret>, String> {
        self.halos.commence();
        let mut prets = vec![];
        for c in calques.iter().filter(|c| [halos::FLOU, halos::LUEUR, halos::DOUX].contains(&c.genre)) {
            let f = self.formes.get(&c.forme).ok_or_else(|| format!("forme {} jamais envoyée", c.forme))?;
            if !c.rayon.is_finite() || c.rayon < 0.0 || c.rayon == 0.0 && c.genre != halos::DOUX {
                return Err("halo sans rayon".into());
            }
            let m = c.matrice;
            let echelle = m[0].hypot(m[1]).max(m[2].hypot(m[3])).clamp(1e-6, 1e6);
            let [r, v, b] = c.couleur.map(|v| f32::from(ecran(v)) / 255.0);
            prets.push(self.halos.demande(c.forme, f.boite, f.regle == Fill::EvenOdd, c.genre, c.rayon, echelle, [r, v, b, 1.0])?);
        }
        if let Some((texture, neuve)) = self.halos.calcule(&self.carte, &self.file) {
            if neuve || self.grande.is_none() {
                if let Some(g) = self.grande.take() {
                    self.rendu.unregister_texture(g.image);
                }
                self.grande = Some(self.rendu.register_texture(texture.clone()).into());
            } else if let Some(g) = &self.grande {
                self.rendu.mark_override_image_dirty(&g.image);
            }
        }
        Ok(prets)
    }

    /// Une forme floue, son ombre ou sa lueur : une case de la grande image, déjà de la couleur du calque
    fn halo(&mut self, c: &Calque, p: &Pret) -> Result<(), String> {
        let grande = self.grande.clone().ok_or("halos perdus")?;
        let place = Affine::new(c.matrice.map(f64::from));
        let dedans = Affine::new([p.pas, 0.0, 0.0, p.pas, p.origine[0], p.origine[1]]) * Affine::translate((-p.case.x0, -p.case.y0));
        let trace = p.case.inset(-1.0);
        // une lueur peut dépasser 100 % : elle s'ajoute alors plusieurs fois
        let fois = if c.mode == LUMIERE { c.opacite.ceil().clamp(1.0, 16.0) } else { 1.0 };
        let opacite = (c.opacite / fois).clamp(0.0, 1.0);
        for _ in 0..fois as u32 {
            if c.mode != 0 {
                self.groupe(c.mode, 1.0);
            }
            let pinceau: Brush = grande.clone().with_alpha(opacite).into();
            self.scene.fill(Fill::NonZero, place * dedans, &pinceau, None, &trace);
            self.charge.rect(place * dedans, trace);
            if c.mode != 0 {
                self.scene.pop_layer();
                self.charge.ferme();
            }
        }
        Ok(())
    }

    /// → préparation, dessin, retour, total, en secondes. `attend` : on attend la carte entre deux, pour les séparer
    pub fn image(&mut self, calques: &[Calque], sortie: Option<&mut [u8]>, attend: bool) -> Result<[f64; 4], String> {
        let debut = Instant::now();
        self.empile(calques)?;
        let prepare = debut.elapsed().as_secs_f64();
        let [r, v, b, a] = self.fond;
        let fond = Color::from_rgba8(ecran(r), ecran(v), ecran(b), (a.clamp(0.0, 1.0) * 255.0).round() as u8);
        self.recettes.part(&self.file);
        self.rend(&self.texture.clone(), &self.vue.clone(), [self.largeur, self.hauteur], fond)?;
        if attend {
            self.carte.poll(wgpu::PollType::wait_indefinitely()).map_err(|e| format!("attente du dessin : {e}"))?;
        }
        let dessine = debut.elapsed().as_secs_f64();
        if let Some(s) = sortie {
            self.retour.rapporte(&self.carte, &self.file, &self.texture, &mut self.charge, s)?;
        }
        let total = debut.elapsed().as_secs_f64();
        Ok([prepare, dessine - prepare, total - dessine, total])
    }

    /// Dessine la pile dans cette image, par bandes si elle est trop grande ou trop chargée pour un seul passage
    fn rend(&mut self, texture: &wgpu::Texture, vue: &wgpu::TextureView, [l, h]: [u32; 2], fond: Color) -> Result<(), String> {
        let haut = self.charge.reserve();
        let r = RenderParams { base_color: fond, width: l, height: haut, antialiasing_method: AaConfig::Area };
        if haut >= h {
            self.rendu.render_to_texture(&self.carte, &self.file, &self.scene, vue, &r).map_err(|e| format!("dessin : {e}"))?;
            self.charge.temoigne(&self.carte, &self.file, texture);
            return Ok(());
        }
        if self.bande.as_ref().is_none_or(|b| (b.width(), b.height()) != (l, haut)) {
            self.bande = Some(image(&self.carte, l, haut));
        }
        let bande = self.bande.as_ref().ok_or("bande perdue")?;
        let la = bande.create_view(&Default::default());
        for y in (0..h).step_by(haut as usize) {
            let mut part = Scene::new();
            part.append(&self.scene, Some(Affine::translate((0.0, -f64::from(y)))));
            self.rendu.render_to_texture(&self.carte, &self.file, &part, &la, &r).map_err(|e| format!("dessin par bandes : {e}"))?;
            self.charge.temoigne(&self.carte, &self.file, bande);
            let mut ordres = self.carte.create_command_encoder(&Default::default());
            let vers = wgpu::TexelCopyTextureInfo { origin: wgpu::Origin3d { x: 0, y, z: 0 }, ..texture.as_image_copy() };
            ordres.copy_texture_to_texture(bande.as_image_copy(), vers, wgpu::Extent3d { width: l, height: haut.min(h - y), depth_or_array_layers: 1 });
            self.file.submit(Some(ordres.finish()));
        }
        Ok(())
    }

    /// Des calques dessinés à part, sur rien, dans une image que liront des matières
    pub fn a_part(&mut self, numero: u32, taille: [u32; 2], calques: &[Calque]) -> Result<(), String> {
        let plus = self.adaptateur.limits().max_texture_dimension_2d;
        if taille.iter().any(|t| *t == 0 || *t > plus) {
            return Err("calque à part de taille impossible".into());
        }
        let toute = (self.largeur, self.hauteur);
        (self.largeur, self.hauteur) = (taille[0], taille[1]);
        let pile = self.empile(calques);
        (self.largeur, self.hauteur) = toute;
        pile?;
        self.recettes.part(&self.file);
        let (texture, vue) = self.recettes.a_part(&self.carte, numero, taille);
        self.rend(&texture, &vue, taille, Color::from_rgba8(0, 0, 0, 0))
    }

    /// L'image dessinée part vers la mémoire sans qu'on l'attende
    pub fn part(&mut self) -> Result<(), String> {
        self.retour.part(&self.carte, &self.file, &self.texture, &mut self.charge)
    }

    /// La plus ancienne des images parties
    pub fn arrive(&mut self, sortie: &mut [u8]) -> Result<(), String> {
        self.retour.arrive(&self.carte, &mut self.charge, sortie)
    }

    /// Ajoute à la moyenne l'image qui vient d'être dessinée
    pub fn ajoute(&mut self, poids: f32, neuf: bool) {
        let c = self.cumul.get_or_insert_with(|| Cumul::nouveau(&self.carte, &self.vue, self.largeur, self.hauteur));
        c.ajoute(&self.carte, &self.file, poids, neuf);
    }

    /// Remplace l'image par la moyenne, et la rapporte
    pub fn moyenne(&mut self, sortie: Option<&mut [u8]>) -> Result<(), String> {
        self.cumul.as_ref().ok_or("aucun instant à mélanger")?.rend(&self.carte, &self.file);
        sortie.map_or(Ok(()), |s| self.retour.rapporte(&self.carte, &self.file, &self.texture, &mut self.charge, s))
    }
}

#[cfg(test)]
mod essais {
    use super::*;

    /// Une réserve trop petite se dit, au lieu de rendre une image noire ou celle d'avant ; et l'image d'après est bonne
    #[test]
    fn la_place_qui_manque_se_dit() {
        let mut m = Moteur::ouvre(640, 640).unwrap();
        m.fond = [1.0, 1.0, 1.0, 1.0];
        m.forme(1, &[4], &[0.0, 0.0, 10.0, 0.0, 10.0, 10.0, 0.0, 10.0], 0).unwrap();
        let calques: Vec<_> = (0..4000).map(|i| Calque { forme: 1, mode: 0, opacite: 1.0, couleur: [1.0, 0.0, 0.0], matrice: [1.0, 0.0, 0.0, 1.0, (i % 63) as f32 * 10.0, (i / 63) as f32 * 10.0], genre: 0, rayon: 0.0, peinture: 0, tendu: 0 }).collect();
        let mut vue = vec![0; m.octets()];
        m.charge.etrangle();
        let e = m.image(&calques, Some(&mut vue), true).unwrap_err();
        assert!(e.contains("manqué de place"), "{e}");
        let mut essais = 1;
        while m.image(&calques, Some(&mut vue), true).is_err() {
            essais += 1;
            assert!(essais < 20);
        }
        assert_eq!(vue[..4], [255, 0, 0, 255]);
    }
}
