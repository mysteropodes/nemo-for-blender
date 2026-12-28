//! Une pile de calques devient une seule scène Vello, dessinée en un passage sur la carte.
//! La mise en place de la carte et du rendu vient de `native-engine/src/compositor.rs` de Nemo (même licence).
//! Là-bas chaque calque fondu a sa propre texture ; ici le dernier nuanceur connaît les modes du kit, donc un seul passage suffit.

use crate::retour::Retour;
use std::collections::HashMap;
use std::time::Instant;
use vello::kurbo::{Affine, BezPath, Rect, Shape};
use vello::peniko::{Blob, BlendMode, Brush, Color, Compose, Fill, ImageAlphaType, ImageBrush, ImageData, ImageFormat, ImageQuality, Mix};
use vello::{wgpu, AaConfig, AaSupport, RenderParams, Renderer, RendererOptions, Scene};

/// 48 octets, l'ordre du contrat
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Calque {
    forme: u32,
    mode: u32,
    opacite: f32,
    couleur: [f32; 3],
    matrice: [f32; 6],
}

/// Les modes de fusion_modes.ORDER
const MODES: u32 = 32;
/// Le plus grand côté d'une image : au-delà, Vello la laisserait de côté sans le dire
const PLAQUE: u32 = 8192;
/// STENCIL_ALPHA et STENCIL_LUMA
const DEHORS: [u32; 2] = [28, 29];

struct Forme {
    trace: BezPath,
    boite: Rect,
    regle: Fill,
    /// une image à la place de la couleur unie du calque
    image: Option<ImageBrush>,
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
    texture: wgpu::Texture,
    vue: wgpu::TextureView,
    retour: Retour,
}

fn ecran(v: f32) -> u8 {
    let v = v.clamp(0.0, 1.0);
    let s = if v <= 0.003_130_8 { v * 12.92 } else { 1.055 * v.powf(1.0 / 2.4) - 0.055 };
    (s * 255.0).round() as u8
}

/// Le rang du mode voyage dans les deux octets du mode de Vello ; `nemo_mode` le relit dans fine.wgsl
fn melange(mode: u32) -> BlendMode {
    const HAUT: [Mix; 4] = [Mix::Multiply, Mix::Screen, Mix::Overlay, Mix::Darken];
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
        let texture = carte.create_texture(&wgpu::TextureDescriptor {
            label: Some("nemo-2d-image"),
            size: wgpu::Extent3d { width: largeur, height: hauteur, depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba8Unorm,
            usage: wgpu::TextureUsages::STORAGE_BINDING | wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        let vue = texture.create_view(&Default::default());
        let retour = Retour::nouveau(&carte, largeur, hauteur);
        Ok(Self { fond: [0.0; 4], largeur, hauteur, adaptateur, carte, file, rendu, scene: Scene::new(), formes: HashMap::new(), texture, vue, retour })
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
        let regle = if regle == 1 { Fill::EvenOdd } else { Fill::NonZero };
        self.formes.insert(numero, Forme { trace, boite, regle, image: None });
        Ok(())
    }

    /// Un calque fait de pixels : couleurs multipliées par l'opacité en linéaire puis codées en sRGB, première ligne en haut
    pub fn plaque(&mut self, numero: u32, largeur: u32, hauteur: u32, pixels: Vec<u8>) -> Result<(), String> {
        if largeur == 0 || hauteur == 0 || largeur > PLAQUE || hauteur > PLAQUE {
            return Err(format!("image {numero} : taille impossible, {largeur} × {hauteur}"));
        }
        let boite = Rect::new(0.0, 0.0, f64::from(largeur), f64::from(hauteur));
        let image = ImageData { data: Blob::from(pixels), format: ImageFormat::Rgba8, alpha_type: ImageAlphaType::AlphaPremultiplied, width: largeur, height: hauteur };
        self.formes.insert(numero, Forme { trace: boite.to_path(0.1), boite, regle: Fill::NonZero, image: Some(ImageBrush::new(image)) });
        Ok(())
    }

    fn empile(&mut self, calques: &[Calque]) -> Result<(), String> {
        self.scene.reset();
        let partout = Rect::new(0.0, 0.0, f64::from(self.largeur), f64::from(self.hauteur));
        for c in calques {
            let f = self.formes.get(&c.forme).ok_or_else(|| format!("forme {} jamais envoyée", c.forme))?;
            if c.mode >= MODES {
                return Err(format!("mode de fusion {} inconnu", c.mode));
            }
            if !c.matrice.iter().all(|v| v.is_finite()) {
                return Err("position impossible".into());
            }
            let place = Affine::new(c.matrice.map(f64::from));
            let [r, v, b] = c.couleur.map(ecran);
            // une image posée pixel sur pixel se relit telle quelle ; tournée ou agrandie, elle se lisse
            let droite = c.matrice[..4] == [1.0, 0.0, 0.0, 1.0] && c.matrice[4].fract() == 0.0 && c.matrice[5].fract() == 0.0;
            let couleur: Brush = match &f.image {
                Some(i) => i.clone().with_quality(if droite { ImageQuality::Low } else { ImageQuality::Medium }).into(),
                None => Color::from_rgb8(r, v, b).into(),
            };
            if c.mode == 0 && c.opacite >= 1.0 {
                self.scene.fill(f.regle, place, &couleur, None, &f.trace);
                continue;
            }
            // « Alpha métrique » et « Luminance métrique » effacent aussi ce qui est hors du calque : toute l'image est concernée
            if DEHORS.contains(&c.mode) {
                self.scene.push_layer(Fill::NonZero, melange(c.mode), c.opacite.clamp(0.0, 1.0), Affine::IDENTITY, &partout);
                self.scene.fill(f.regle, place, &couleur, None, &f.trace);
                self.scene.pop_layer();
                continue;
            }
            // la forme découpe un aplat un peu plus grand qu'elle : ses bords ne comptent qu'une fois
            let l = if f.image.is_some() { 0.0 } else { 1.0 } * (f.boite.width() + f.boite.height()).max(1e-3);
            self.scene.push_layer(f.regle, melange(c.mode), c.opacite.clamp(0.0, 1.0), place, &f.trace);
            self.scene.fill(Fill::NonZero, place, &couleur, None, &f.boite.inflate(l, l));
            self.scene.pop_layer();
        }
        Ok(())
    }

    /// → préparation, dessin, retour, total, en secondes. On attend la carte entre deux, pour les séparer
    pub fn image(&mut self, calques: &[Calque], sortie: Option<&mut [u8]>) -> Result<[f64; 4], String> {
        let debut = Instant::now();
        self.empile(calques)?;
        let prepare = debut.elapsed().as_secs_f64();
        let [r, v, b, a] = self.fond;
        let fond = Color::from_rgba8(ecran(r), ecran(v), ecran(b), (a.clamp(0.0, 1.0) * 255.0).round() as u8);
        self.rendu
            .render_to_texture(&self.carte, &self.file, &self.scene, &self.vue, &RenderParams { base_color: fond, width: self.largeur, height: self.hauteur, antialiasing_method: AaConfig::Area })
            .map_err(|e| format!("dessin : {e}"))?;
        self.carte.poll(wgpu::PollType::wait_indefinitely()).map_err(|e| format!("attente du dessin : {e}"))?;
        let dessine = debut.elapsed().as_secs_f64();
        if let Some(s) = sortie {
            self.retour.rapporte(&self.carte, &self.file, &self.texture, s)?;
        }
        let total = debut.elapsed().as_secs_f64();
        Ok([prepare, dessine - prepare, total - dessine, total])
    }
}
