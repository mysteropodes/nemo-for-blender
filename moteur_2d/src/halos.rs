//! Flous, ombres et lueurs : un petit calcul à part, avant le dessin de la pile. Le résultat est une image que Vello lit sans qu'elle quitte la carte.
//! Un halo est flou : il se calcule en petit et s'agrandit sans que cela se voie. Les réglages de la cloche sont ceux de `nemo_kit/fx_flou.py`.

use std::collections::HashMap;
use vello::kurbo::Rect;
use vello::wgpu;

pub const FLOU: u32 = 1;
pub const LUEUR: u32 = 2;
/// Le bord progressif d'un masque : une rampe, sans cloche. Dans le contrat, puis dans le nuanceur
pub const DOUX: u32 = 6;
const RAMPE: u32 = 3;
/// Le fondu d'un bord sans largeur, comme dans `nemo_kit/plume_masque.py`, et combien de points tiennent dans un fondu
const LISERE: f32 = 0.012;
const MARCHES: f32 = 12.0;
/// L'écart de la cloche pour un rayon de 1, et jusqu'où va le halo
const REGLES: [(f32, f32); 2] = [(0.447, 1.5), (0.125, 1.2)];
/// Une cloche tient au moins sur ce nombre de points
const FINESSE: f32 = 4.0;
const COTE: u32 = 4096;

#[repr(C)]
#[derive(Clone, Copy, PartialEq)]
struct Case {
    coin: [u32; 2],
    taille: [u32; 2],
    origine: [f32; 2],
    pas: f32,
    rayon: f32,
    couleur: [f32; 4],
    debut: u32,
    nombre: u32,
    genre: u32,
    regle: u32,
    cloche: f32,
    large: u32,
    vide: [u32; 2],
}

const PAS_CASE: usize = 256;

fn octets<T: Copy>(v: &[T]) -> &[u8] {
    // SAFETY: des nombres côte à côte, sans trou (les types sont repr(C) et font un multiple de 4)
    unsafe { std::slice::from_raw_parts(v.as_ptr().cast(), std::mem::size_of_val(v)) }
}

struct Place {
    texture: wgpu::Texture,
    lien: wgpu::BindGroup,
    cases: wgpu::Buffer,
    taille: [u32; 2],
    combien: usize,
}

pub struct Halos {
    passes: Vec<wgpu::ComputePipeline>,
    forme: wgpu::BindGroupLayout,
    formes: HashMap<u32, Vec<Cote>>,
    cotes: Vec<Cote>,
    ou: HashMap<u32, (u32, u32)>,
    envoyes: Option<wgpu::Buffer>,
    place: Option<Place>,
    faites: Vec<Case>,
    demandes: Vec<Case>,
}

/// Un côté d'une forme, et la largeur de son bord progressif aux deux bouts
#[repr(C)]
#[derive(Clone, Copy)]
struct Cote {
    bouts: [f32; 4],
    larges: [f32; 2],
    vide: [f32; 2],
}

/// Un halo prêt : sa case dans la grande image, en points, puis du point au calque
pub struct Pret {
    pub case: Rect,
    pub origine: [f64; 2],
    pub pas: f64,
}

impl Halos {
    pub fn nouveau(carte: &wgpu::Device) -> Self {
        let tampon = |binding, ty, dynamique| wgpu::BindGroupLayoutEntry {
            binding,
            visibility: wgpu::ShaderStages::COMPUTE,
            ty: wgpu::BindingType::Buffer { ty, has_dynamic_offset: dynamique, min_binding_size: None },
            count: None,
        };
        let ecrit = wgpu::BufferBindingType::Storage { read_only: false };
        let forme = carte.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("nemo-2d-halos"),
            entries: &[
                tampon(0, wgpu::BufferBindingType::Uniform, true),
                tampon(1, wgpu::BufferBindingType::Storage { read_only: true }, false),
                tampon(2, ecrit, false),
                tampon(3, ecrit, false),
                wgpu::BindGroupLayoutEntry {
                    binding: 4,
                    visibility: wgpu::ShaderStages::COMPUTE,
                    ty: wgpu::BindingType::StorageTexture { access: wgpu::StorageTextureAccess::WriteOnly, format: wgpu::TextureFormat::Rgba8Unorm, view_dimension: wgpu::TextureViewDimension::D2 },
                    count: None,
                },
            ],
        });
        let texte = carte.create_shader_module(wgpu::ShaderModuleDescriptor { label: Some("halos.wgsl"), source: wgpu::ShaderSource::Wgsl(include_str!("halos.wgsl").into()) });
        let plan = carte.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor { label: None, bind_group_layouts: &[Some(&forme)], immediate_size: 0 });
        let passes = ["silhouette", "en_largeur", "en_hauteur"]
            .iter()
            .map(|nom| {
                carte.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
                    label: Some(nom),
                    layout: Some(&plan),
                    module: &texte,
                    entry_point: Some(nom),
                    compilation_options: Default::default(),
                    cache: None,
                })
            })
            .collect();
        Self { passes, forme, formes: HashMap::new(), cotes: vec![], ou: HashMap::new(), envoyes: None, place: None, faites: vec![], demandes: vec![] }
    }

    /// Les côtés d'une forme. Ils ne partent vers la carte que si un halo s'en sert
    pub fn forme(&mut self, numero: u32, tailles: &[u32], points: &[f32]) {
        let mut cotes = vec![];
        let mut reste = points;
        for n in tailles {
            let (ici, suite) = reste.split_at(*n as usize * 2);
            reste = suite;
            let p: Vec<_> = ici.chunks_exact(2).collect();
            for (i, a) in p.iter().enumerate() {
                let b = p[(i + 1) % p.len()];
                cotes.push(Cote { bouts: [a[0], a[1], b[0], b[1]], larges: [0.0; 2], vide: [0.0; 2] });
            }
        }
        self.formes.insert(numero, cotes);
        self.oublie(numero);
    }

    /// Une largeur par point, dans l'ordre des points de la forme. Chaque contour se referme sur son premier point
    pub fn largeurs(&mut self, numero: u32, valeurs: &[f32]) -> Result<(), String> {
        let c = self.formes.get_mut(&numero).ok_or_else(|| format!("forme {numero} jamais envoyée"))?;
        if c.len() != valeurs.len() || valeurs.iter().any(|v| !v.is_finite()) {
            return Err(format!("forme {numero} : il faut une largeur par point"));
        }
        let mut debut = 0;
        for i in 0..c.len() {
            let fin = i + 1 == c.len() || c[i].bouts[2..] != c[i + 1].bouts[..2];
            c[i].larges = [valeurs[i], valeurs[if fin { debut } else { i + 1 }]];
            if fin {
                debut = i + 1;
            }
        }
        self.oublie(numero);
        Ok(())
    }

    fn oublie(&mut self, numero: u32) {
        if self.ou.contains_key(&numero) {
            self.ou.clear();
            self.cotes.clear();
        }
    }

    /// Où sont les côtés de cette forme dans le tampon de la carte
    fn cotes_de(&mut self, numero: u32) -> Option<(u32, u32)> {
        if let Some(&q) = self.ou.get(&numero) {
            return Some(q);
        }
        let c = self.formes.get(&numero)?;
        let q = (self.cotes.len() as u32, c.len() as u32);
        self.cotes.extend_from_slice(c);
        self.ou.insert(numero, q);
        self.envoyes = None;
        self.faites.clear();
        Some(q)
    }

    pub fn commence(&mut self) {
        self.demandes.clear();
    }

    /// Réserve un halo. `echelle` : combien de pixels fait une unité du calque
    pub fn demande(&mut self, numero: u32, boite: Rect, pair: bool, genre: u32, rayon: f32, echelle: f32, couleur: [f32; 4]) -> Result<Pret, String> {
        let (debut, nombre) = self.cotes_de(numero).ok_or_else(|| format!("forme {numero} jamais envoyée"))?;
        // la taille des points ne change que par paliers : un calque qui grandit ne fait pas trembler son halo
        let fin = (echelle.max(1e-6).log2() * 4.0).ceil() / 4.0;
        let (plus, jeu, cloche) = if genre == DOUX {
            let larges = || self.cotes[debut as usize..(debut + nombre) as usize].iter().map(|c| c.larges[0].abs());
            let (mince, large) = larges().fold((f32::MAX, 0.0f32), |(a, b), w| (a.min(w), b.max(w)));
            (MARCHES / (2.0 * (rayon + LISERE) + mince), rayon + large + LISERE, 0.0)
        } else {
            let &(ecart, jeu) = REGLES.get(genre as usize - 1).ok_or("sorte de halo inconnue")?;
            (FINESSE / (ecart * rayon).max(1e-6), jeu * rayon, ecart * rayon)
        };
        let (plus, jeu) = (plus.min(fin.exp2()), f64::from(jeu));
        let (w, h) = (boite.width() + 2.0 * jeu, boite.height() + 2.0 * jeu);
        let mut pas = 1.0 / plus;
        let grand = (w.max(h) / f64::from(COTE - 8)) as f32;
        pas = pas.max(grand);
        let taille = [(w / f64::from(pas)).ceil() as u32 + 3, (h / f64::from(pas)).ceil() as u32 + 3];
        let origine = [(boite.x0 - jeu) as f32 - pas, (boite.y0 - jeu) as f32 - pas];
        self.demandes.push(Case { coin: [0; 2], taille, origine, pas, rayon, couleur, debut, nombre, genre: if genre == DOUX { RAMPE } else { genre }, regle: pair.into(), cloche: cloche / pas, large: 0, vide: [0; 2] });
        self.range()?;
        let c = self.demandes.last().unwrap();
        let p = f64::from(pas);
        let coin = c.coin.map(f64::from);
        Ok(Pret { case: Rect::new(coin[0], coin[1], coin[0] + f64::from(taille[0]), coin[1] + f64::from(taille[1])), origine: [f64::from(origine[0]) - 0.5 * p, f64::from(origine[1]) - 0.5 * p], pas: p })
    }

    /// La dernière case prend la suite de la rangée, ou en commence une autre. Une case posée ne bouge plus
    fn range(&mut self) -> Result<(), String> {
        let n = self.demandes.len() - 1;
        let (mut x, mut y, mut haut) = (0, 0, 0);
        for c in &self.demandes[..n] {
            if c.coin[1] != y {
                (y, haut) = (c.coin[1], 0);
            }
            x = c.coin[0] + c.taille[0];
            haut = haut.max(c.taille[1]);
        }
        let c = &mut self.demandes[n];
        if x + c.taille[0] > COTE {
            (x, y) = (0, y + haut);
        }
        c.coin = [x, y];
        if y + c.taille[1] > COTE * 2 {
            return Err("trop de flous à la fois".into());
        }
        Ok(())
    }

    /// Calcule les halos demandés. → la grande image si elle a changé, et si elle est neuve
    pub fn calcule(&mut self, carte: &wgpu::Device, file: &wgpu::Queue) -> Option<(&wgpu::Texture, bool)> {
        if self.demandes.is_empty() {
            return None;
        }
        let mut faut = [64, 64];
        for c in &self.demandes {
            faut = [faut[0].max(c.coin[0] + c.taille[0]), faut[1].max(c.coin[1] + c.taille[1])];
        }
        let combien = self.demandes.len();
        let neuve = self.place.as_ref().is_none_or(|p| p.taille[0] < faut[0] || p.taille[1] < faut[1] || p.combien < combien);
        let refaite = self.envoyes.is_none() || neuve;
        if refaite {
            let b = carte.create_buffer(&wgpu::BufferDescriptor { label: Some("cotes"), size: (self.cotes.len().max(1) * std::mem::size_of::<Cote>()) as u64, usage: wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST, mapped_at_creation: false });
            file.write_buffer(&b, 0, octets(&self.cotes));
            self.envoyes = Some(b);
            let avant = self.place.as_ref().map_or([0, 0], |p| p.taille);
            let taille = if neuve { [faut[0].next_multiple_of(256).max(avant[0]).min(COTE), faut[1].next_multiple_of(256).max(avant[1])] } else { avant };
            self.place = Some(self.batit(carte, taille, combien.next_multiple_of(32)));
            self.faites.clear();
        }
        let place = self.place.as_ref()?;
        for c in &mut self.demandes {
            c.large = place.taille[0];
        }
        if self.faites == self.demandes {
            return None;
        }
        let mut bloc = vec![0u8; combien * PAS_CASE];
        for (c, b) in self.demandes.iter().zip(bloc.chunks_exact_mut(PAS_CASE)) {
            b[..std::mem::size_of::<Case>()].copy_from_slice(octets(std::slice::from_ref(c)));
        }
        file.write_buffer(&place.cases, 0, &bloc);
        let mut ordres = carte.create_command_encoder(&Default::default());
        for passe in &self.passes {                     // toutes les silhouettes, puis toutes les cloches : la carte n'attend que deux fois
            let mut p = ordres.begin_compute_pass(&Default::default());
            p.set_pipeline(passe);
            for (i, c) in self.demandes.iter().enumerate() {
                p.set_bind_group(0, &place.lien, &[(i * PAS_CASE) as u32]);
                p.dispatch_workgroups(c.taille[0].div_ceil(8), c.taille[1].div_ceil(8), 1);
            }
        }
        file.submit(Some(ordres.finish()));
        self.faites.clone_from(&self.demandes);
        Some((&place.texture, refaite))
    }

    fn batit(&self, carte: &wgpu::Device, taille: [u32; 2], combien: usize) -> Place {
        let texture = carte.create_texture(&wgpu::TextureDescriptor {
            label: Some("nemo-2d-halos"),
            size: wgpu::Extent3d { width: taille[0], height: taille[1], depth_or_array_layers: 1 },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba8Unorm,
            usage: wgpu::TextureUsages::STORAGE_BINDING | wgpu::TextureUsages::COPY_SRC,
            view_formats: &[],
        });
        let tampon = |taille: u64, usage| carte.create_buffer(&wgpu::BufferDescriptor { label: Some("halos"), size: taille, usage, mapped_at_creation: false });
        let points = u64::from(taille[0]) * u64::from(taille[1]) * 4;
        let (un, deux) = (tampon(points, wgpu::BufferUsages::STORAGE), tampon(points, wgpu::BufferUsages::STORAGE));
        let cases = tampon((combien * PAS_CASE) as u64, wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST);
        let vue = texture.create_view(&Default::default());
        let entrees = [
            wgpu::BindingResource::Buffer(wgpu::BufferBinding { buffer: &cases, offset: 0, size: std::num::NonZeroU64::new(std::mem::size_of::<Case>() as u64) }),
            self.envoyes.as_ref().unwrap().as_entire_binding(),
            un.as_entire_binding(),
            deux.as_entire_binding(),
            wgpu::BindingResource::TextureView(&vue),
        ];
        let entrees: Vec<_> = entrees.into_iter().enumerate().map(|(i, resource)| wgpu::BindGroupEntry { binding: i as u32, resource }).collect();
        let lien = carte.create_bind_group(&wgpu::BindGroupDescriptor { label: None, layout: &self.forme, entries: &entrees });
        Place { texture, lien, cases, taille, combien }
    }
}
