//! Les matières du kit, calculées par la carte : un effet de couleur, un grain ou des nuages se refont à chaque image sans repasser par Blender.
//! Le côté Blender écrit le calcul (nemo_kit/recettes_2d.py) ; ici il devient un nuanceur, gardé tant que ses nombres seuls changent.

use crate::photos;
use std::collections::HashMap;
use vello::kurbo::Affine;
use vello::peniko::{ImageAlphaType, ImageBrush, ImageQuality};
use vello::{wgpu, Renderer};

const LIN: wgpu::TextureFormat = wgpu::TextureFormat::Rgba16Float;
const CODE: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8Unorm;
/// Images lues par une matière, au plus
pub const SOURCES: usize = 4;
/// Nombres par sommet : LARGE dans recettes.wgsl
pub const LARGE: usize = 22;
/// Une cloche tient au moins sur ce nombre de points
const FINESSE: f64 = 4.0;

/// Une réduction prête pour le moteur : sa texture, et si elle est à jour
struct Rendue {
    texture: wgpu::Texture,
    pinceau: ImageBrush,
    propre: bool,
}

struct Calculee {
    /// lumière linéaire, multipliée par l'opacité ; ses réductions suivent
    lin: wgpu::Texture,
    taille: [u32; 2],
    /// d'un de ses points au repère de la forme
    place: Affine,
    /// jusqu'où les réductions sont à jour
    reduite: u32,
    rendues: HashMap<u32, Rendue>,
}

/// Une image lue par une matière
pub struct Lue {
    pub numero: u32,
    /// vrai : une matière déjà calculée ; faux : des pixels envoyés
    pub calculee: bool,
}

pub struct Calcul<'a> {
    pub taille: [u32; 2],
    pub place: Affine,
    pub code: &'a str,
    pub valeurs: &'a [f32],
    pub lues: &'a [Lue],
    pub sommets: &'a [f32],
    pub finesse: u32,
    pub fixe: bool,
    pub bouche: bool,
    /// Là où des faces se recouvrent, garder celle qui se voit ; sinon la dernière
    pub vue: bool,
}

pub struct Recettes {
    commun: wgpu::BindGroupLayout,
    une: wgpu::BindGroupLayout,
    quatre: wgpu::BindGroupLayout,
    cloche: wgpu::BindGroupLayout,
    faites: HashMap<(String, bool), wgpu::RenderPipeline>,
    bouche: wgpu::RenderPipeline,
    rassemble: wgpu::RenderPipeline,
    moitie: wgpu::RenderPipeline,
    code: wgpu::RenderPipeline,
    floue: wgpu::RenderPipeline,
    /// image, taille, et si c'est un calque que le moteur a dessiné à part
    pixels: HashMap<u32, (wgpu::Texture, [u32; 2], bool)>,
    calculees: HashMap<u32, Calculee>,
    rien: wgpu::TextureView,
    /// ce qui reste à confier à la carte : tout part d'un coup, juste avant de dessiner
    ordres: Option<wgpu::CommandEncoder>,
}

fn entree(binding: u32, ty: wgpu::BindingType) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry { binding, visibility: wgpu::ShaderStages::VERTEX_FRAGMENT, ty, count: None }
}

fn tampon(ty: wgpu::BufferBindingType) -> wgpu::BindingType {
    wgpu::BindingType::Buffer { ty, has_dynamic_offset: false, min_binding_size: None }
}

const LUE: wgpu::BindingType = wgpu::BindingType::Texture { sample_type: wgpu::TextureSampleType::Float { filterable: false }, view_dimension: wgpu::TextureViewDimension::D2, multisampled: false };
const QUARTS: wgpu::BindingType = wgpu::BindingType::Texture { sample_type: wgpu::TextureSampleType::Float { filterable: false }, view_dimension: wgpu::TextureViewDimension::D2, multisampled: true };

fn octets(v: &[f32]) -> &[u8] {
    // SAFETY: des nombres de quatre octets côte à côte
    unsafe { std::slice::from_raw_parts(v.as_ptr().cast(), std::mem::size_of_val(v)) }
}

fn texture(carte: &wgpu::Device, taille: [u32; 2], niveaux: u32, format: wgpu::TextureFormat, usage: wgpu::TextureUsages) -> wgpu::Texture {
    taillee(carte, taille, [niveaux, 1], format, usage)
}

/// Sa taille, ses réductions, et combien de valeurs garde chaque point
fn taillee(carte: &wgpu::Device, taille: [u32; 2], [niveaux, parts]: [u32; 2], format: wgpu::TextureFormat, usage: wgpu::TextureUsages) -> wgpu::Texture {
    carte.create_texture(&wgpu::TextureDescriptor {
        label: Some("nemo-2d-matiere"),
        size: wgpu::Extent3d { width: taille[0].max(1), height: taille[1].max(1), depth_or_array_layers: 1 },
        mip_level_count: niveaux,
        sample_count: parts,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage,
        view_formats: &[],
    })
}

fn niveau(t: &wgpu::Texture, n: u32) -> wgpu::TextureView {
    t.create_view(&wgpu::TextureViewDescriptor { base_mip_level: n, mip_level_count: Some(1), ..Default::default() })
}

fn passe(carte: &wgpu::Device, plans: &[&wgpu::BindGroupLayout], texte: &wgpu::ShaderModule, [sommet, point]: [&str; 2], format: wgpu::TextureFormat, vue: bool) -> wgpu::RenderPipeline {
    let plus = wgpu::BlendComponent { src_factor: wgpu::BlendFactor::One, dst_factor: wgpu::BlendFactor::One, operation: wgpu::BlendOperation::Max };
    let cible = wgpu::ColorTargetState { format, blend: vue.then_some(wgpu::BlendState { color: plus, alpha: plus }), write_mask: wgpu::ColorWrites::ALL };
    let plans: Vec<_> = plans.iter().map(|p| Some(*p)).collect();
    let plan = carte.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor { label: None, bind_group_layouts: &plans, immediate_size: 0 });
    carte.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
        label: Some("nemo-2d-matiere"),
        layout: Some(&plan),
        vertex: wgpu::VertexState { module: texte, entry_point: Some(sommet), compilation_options: Default::default(), buffers: &[] },
        primitive: Default::default(),
        depth_stencil: None,
        multisample: wgpu::MultisampleState { count: if vue { 4 } else { 1 }, ..Default::default() },
        fragment: Some(wgpu::FragmentState { module: texte, entry_point: Some(point), compilation_options: Default::default(), targets: &[Some(cible)] }),
        multiview_mask: None,
        cache: None,
    })
}

fn dessine(ordres: &mut wgpu::CommandEncoder, quoi: &wgpu::RenderPipeline, liens: &wgpu::BindGroup, vers: &wgpu::TextureView, sommets: u32) {
    // une opacité négative : la matière n'est pas passée là
    let vide = wgpu::Color { r: 0.0, g: 0.0, b: 0.0, a: -1.0 };
    let mut p = ordres.begin_render_pass(&wgpu::RenderPassDescriptor {
        label: None,
        color_attachments: &[Some(wgpu::RenderPassColorAttachment { view: vers, depth_slice: None, resolve_target: None, ops: wgpu::Operations { load: wgpu::LoadOp::Clear(vide), store: wgpu::StoreOp::Store } })],
        ..Default::default()
    });
    p.set_pipeline(quoi);
    p.set_bind_group(0, liens, &[]);
    p.draw(0..sommets, 0..1);
}

impl Recettes {
    pub fn nouveau(carte: &wgpu::Device) -> Self {
        let forme = |entrees: &[wgpu::BindGroupLayoutEntry]| carte.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor { label: Some("nemo-2d-matiere"), entries: entrees });
        let lus = wgpu::BufferBindingType::Storage { read_only: true };
        let mut e = vec![entree(0, tampon(wgpu::BufferBindingType::Uniform)), entree(1, tampon(lus)), entree(2, tampon(lus))];
        e.extend((0..SOURCES as u32).map(|i| entree(3 + i, LUE)));
        let (commun, une, quatre) = (forme(&e), forme(&[entree(0, LUE)]), forme(&[entree(0, QUARTS)]));
        let cloche = forme(&[entree(0, LUE), entree(1, tampon(wgpu::BufferBindingType::Uniform))]);
        let module = |nom, t: &str| carte.create_shader_module(wgpu::ShaderModuleDescriptor { label: Some(nom), source: wgpu::ShaderSource::Wgsl(t.to_owned().into()) });
        let q = module("quarts", include_str!("recettes_quarts.wgsl"));
        let (m, f) = (module("passes", include_str!("recettes_passes.wgsl")), module("cloche", include_str!("recettes_cloche.wgsl")));
        let rien = texture(carte, [1, 1], 1, LIN, wgpu::TextureUsages::TEXTURE_BINDING);
        Self {
            bouche: passe(carte, &[&une], &m, ["partout", "bouche"], LIN, false),
            rassemble: passe(carte, &[&quatre], &q, ["partout", "rassemble"], LIN, false),
            moitie: passe(carte, &[&une], &m, ["partout", "moitie"], LIN, false),
            code: passe(carte, &[&une], &m, ["partout", "code"], CODE, false),
            floue: passe(carte, &[&cloche], &f, ["partout", "cloche"], LIN, false),
            commun,
            une,
            quatre,
            cloche,
            faites: HashMap::new(),
            pixels: HashMap::new(),
            calculees: HashMap::new(),
            rien: rien.create_view(&Default::default()),
            ordres: None,
        }
    }

    /// Confie à la carte tout ce qui attend
    pub fn part(&mut self, file: &wgpu::Queue) {
        if let Some(o) = self.ordres.take() {
            file.submit(Some(o.finish()));
        }
    }

    fn prend(&mut self, carte: &wgpu::Device) -> wgpu::CommandEncoder {
        self.ordres.take().unwrap_or_else(|| carte.create_command_encoder(&Default::default()))
    }

    /// Une image dont une matière a besoin : sRGB, opacité non multipliée, première ligne en haut
    pub fn source(&mut self, carte: &wgpu::Device, file: &wgpu::Queue, numero: u32, taille: [u32; 2], pixels: &[u8]) -> Result<(), String> {
        let plus = carte.limits().max_texture_dimension_2d;
        if taille.contains(&0) || taille.iter().any(|t| *t > plus) {
            return Err(format!("image de taille impossible : {} × {}", taille[0], taille[1]));
        }
        if self.pixels.get(&numero).is_none_or(|q| q.1 != taille || q.2) {
            self.pixels.insert(numero, (texture(carte, taille, 1, CODE, wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST), taille, false));
        }
        self.part(file);                                    // ce qui attend lisait peut-être l'ancienne
        let t = &self.pixels[&numero].0;
        file.write_texture(t.as_image_copy(), pixels, wgpu::TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(taille[0] * 4), rows_per_image: None }, t.size());
        Ok(())
    }

    /// Où dessiner un calque à part, pour qu'une matière le lise ensuite
    pub fn a_part(&mut self, carte: &wgpu::Device, numero: u32, taille: [u32; 2]) -> (wgpu::Texture, wgpu::TextureView) {
        if self.pixels.get(&numero).is_none_or(|q| q.1 != taille || !q.2) {
            self.pixels.insert(numero, (texture(carte, taille, 1, CODE, wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::STORAGE_BINDING | wgpu::TextureUsages::COPY_SRC | wgpu::TextureUsages::COPY_DST), taille, true));
        }
        let q = &self.pixels[&numero].0;
        (q.clone(), niveau(q, 0))
    }

    fn lie_une(&self, carte: &wgpu::Device, vue: &wgpu::TextureView) -> wgpu::BindGroup {
        self.lie(carte, &self.une, vue)
    }

    fn lie(&self, carte: &wgpu::Device, plan: &wgpu::BindGroupLayout, vue: &wgpu::TextureView) -> wgpu::BindGroup {
        carte.create_bind_group(&wgpu::BindGroupDescriptor { label: None, layout: plan, entries: &[wgpu::BindGroupEntry { binding: 0, resource: wgpu::BindingResource::TextureView(vue) }] })
    }

    fn faite(&mut self, carte: &wgpu::Device, cle: &(String, bool)) -> Result<(), String> {
        let (code, vue) = cle;
        if self.faites.contains_key(cle) {
            return Ok(());
        }
        let garde = carte.push_error_scope(wgpu::ErrorFilter::Validation);
        let texte = format!("{}{code}", include_str!("recettes.wgsl"));
        let m = carte.create_shader_module(wgpu::ShaderModuleDescriptor { label: Some("recette"), source: wgpu::ShaderSource::Wgsl(texte.into()) });
        let p = passe(carte, &[&self.commun], &m, ["sommet", if *vue { "quart" } else { "point" }], LIN, *vue);
        if let Some(e) = pollster::block_on(garde.pop()) {
            return Err(format!("matière que la carte refuse : {e}"));
        }
        self.faites.insert(cle.clone(), p);
        Ok(())
    }

    /// Garde la place d'une matière, avec ses réductions
    fn place(&mut self, carte: &wgpu::Device, rendu: &mut Renderer, numero: u32, taille: [u32; 2], place: Affine) {
        if self.calculees.get(&numero).is_none_or(|q| q.taille != taille) {
            self.oublie(rendu, numero);
            let niveaux = 32 - taille[0].max(taille[1]).leading_zeros();
            let lin = texture(carte, taille, niveaux, LIN, wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::RENDER_ATTACHMENT);
            self.calculees.insert(numero, Calculee { lin, taille, place, reduite: 0, rendues: HashMap::new() });
        }
        if let Some(q) = self.calculees.get_mut(&numero) {
            q.place = place;
            q.reduite = 0;
            q.rendues.values_mut().for_each(|r| r.propre = false);
        }
    }

    pub fn oublie(&mut self, rendu: &mut Renderer, numero: u32) {
        for r in self.calculees.remove(&numero).into_iter().flat_map(|q| q.rendues.into_values()) {
            rendu.unregister_texture(r.pinceau.image);
        }
    }

    pub fn calcule(&mut self, carte: &wgpu::Device, file: &wgpu::Queue, rendu: &mut Renderer, numero: u32, c: &Calcul) -> Result<(), String> {
        if c.taille.contains(&0) || c.taille.iter().any(|t| *t > 8192) || c.lues.len() > SOURCES || c.sommets.is_empty() || c.sommets.len() % (3 * LARGE) != 0 {
            return Err("matière de taille impossible".into());
        }
        let cle = (c.code.to_owned(), c.vue);
        self.faite(carte, &cle)?;
        self.place(carte, rendu, numero, c.taille, c.place);
        let mut r = vec![c.taille[0] as f32, c.taille[1] as f32, c.finesse.max(1) as f32, u32::from(c.fixe) as f32];
        let mut vues = vec![];
        for l in c.lues {
            if l.calculee {
                let q = self.calculees.get(&l.numero).filter(|_| l.numero != numero).ok_or("matière lue avant d'être calculée")?;
                let [w, h] = q.taille.map(|v| v as f32);
                r.extend([w, h, w, h, 0.0, 0.0, 0.0, 1.0]);
                vues.push(niveau(&q.lin, 0));
            } else {
                let (t, taille, a_part) = self.pixels.get(&l.numero).ok_or("image lue avant d'être envoyée")?;
                let [w, h] = taille.map(|v| v as f32);
                r.extend([w, h, w, h, 0.0, 0.0, if *a_part { 2.0 } else { 1.0 }, 0.0]);
                vues.push(niveau(t, 0));
            }
        }
        r.resize(4 + 8 * SOURCES, 0.0);
        let garde = |v: &[f32], usage| {
            let b = carte.create_buffer(&wgpu::BufferDescriptor { label: None, size: (v.len().max(4) * 4) as u64, usage: usage | wgpu::BufferUsages::COPY_DST, mapped_at_creation: false });
            file.write_buffer(&b, 0, octets(v));
            b
        };
        let (r, v, s) = (garde(&r, wgpu::BufferUsages::UNIFORM), garde(c.valeurs, wgpu::BufferUsages::STORAGE), garde(c.sommets, wgpu::BufferUsages::STORAGE));
        let mut e = vec![r.as_entire_binding(), v.as_entire_binding(), s.as_entire_binding()];
        e.extend((0..SOURCES).map(|i| wgpu::BindingResource::TextureView(vues.get(i).unwrap_or(&self.rien))));
        let e: Vec<_> = e.into_iter().enumerate().map(|(i, resource)| wgpu::BindGroupEntry { binding: i as u32, resource }).collect();
        let liens = carte.create_bind_group(&wgpu::BindGroupDescriptor { label: None, layout: &self.commun, entries: &e });
        let vers = niveau(&self.calculees[&numero].lin, 0);
        let mut ordres = self.prend(carte);
        let n = (c.sommets.len() / LARGE) as u32;
        if c.bouche || c.vue {
            let t: [_; 2] = std::array::from_fn(|_| texture(carte, c.taille, 1, LIN, wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::RENDER_ATTACHMENT).create_view(&Default::default()));
            if c.vue {
                let q = taillee(carte, c.taille, [1, 4], LIN, wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::RENDER_ATTACHMENT).create_view(&Default::default());
                dessine(&mut ordres, &self.faites[&cle], &liens, &q, n);
                dessine(&mut ordres, &self.rassemble, &self.lie(carte, &self.quatre, &q), &t[0], 3);
            } else {
                dessine(&mut ordres, &self.faites[&cle], &liens, &t[0], n);
            }
            dessine(&mut ordres, &self.bouche, &self.lie_une(carte, &t[0]), &t[1], 3);
            dessine(&mut ordres, &self.bouche, &self.lie_une(carte, &t[1]), &vers, 3);
        } else {
            dessine(&mut ordres, &self.faites[&cle], &liens, &vers, n);
        }
        self.ordres = Some(ordres);
        Ok(())
    }

    /// Refait les réductions d'une matière jusqu'à celle-là
    fn reduit(&mut self, carte: &wgpu::Device, numero: u32, jusque: u32) -> Result<(), String> {
        let mut ordres = self.prend(carte);
        let Some(q) = self.calculees.get(&numero) else { return Err("matière jamais calculée".into()) };
        for n in q.reduite..jusque {
            dessine(&mut ordres, &self.moitie, &self.lie_une(carte, &niveau(&q.lin, n)), &niveau(&q.lin, n + 1), 3);
        }
        self.ordres = Some(ordres);
        if let Some(q) = self.calculees.get_mut(&numero) {
            q.reduite = q.reduite.max(jusque);
        }
        Ok(())
    }

    /// Adoucit une matière en cloche. `ecart` : en points de la matière ; `tendu` : ses bords se prolongent ; `lue` : comme une image que le kit adoucit
    pub fn floute(&mut self, carte: &wgpu::Device, file: &wgpu::Queue, rendu: &mut Renderer, [vers, de]: [u32; 2], ecart: f32, tendu: bool, lue: bool) -> Result<(), String> {
        let ecart = f64::from(ecart);
        if !ecart.is_finite() || ecart < 0.0 || vers == de {
            return Err("flou de matière impossible".into());
        }
        let q = self.calculees.get(&de).ok_or("matière jamais calculée")?;
        let (taille, place, plus) = (q.taille, q.place, q.lin.mip_level_count() - 1);
        let n = ((ecart / FINESSE).max(1.0).log2().floor() as u32).min(plus);
        self.reduit(carte, de, n)?;
        let pas = f64::from(1u32 << n);
        let (fine, large, bord) = if lue { photos::lectures(ecart) } else { (ecart, 0.0, 0.0) };
        let cloche = photos::reduit(fine, pas);
        let large = if cloche > 0.0 { photos::reduit(large, pas) } else { 0.0 };
        let petite = taille.map(|t| (t >> n).max(1));
        let place = place * Affine::scale_non_uniform(f64::from(taille[0]) / f64::from(petite[0]), f64::from(taille[1]) / f64::from(petite[1]));
        self.place(carte, rendu, vers, petite, place);
        let mut ordres = self.prend(carte);
        let entre = texture(carte, petite, 1, LIN, wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::RENDER_ATTACHMENT).create_view(&Default::default());
        let (a, b) = (niveau(&self.calculees[&de].lin, n), niveau(&self.calculees[&vers].lin, 0));
        for (lue, ecrite, sens) in [(&a, &entre, [1.0, 0.0]), (&entre, &b, [0.0, 1.0])] {
            let v = [sens[0], sens[1], cloche, u32::from(tendu) as f32, large, photos::reduit(bord, pas), photos::teinte(ecart), 0.0];
            let t = carte.create_buffer(&wgpu::BufferDescriptor { label: None, size: 32, usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST, mapped_at_creation: false });
            file.write_buffer(&t, 0, octets(&v));
            let e = [wgpu::BindGroupEntry { binding: 0, resource: wgpu::BindingResource::TextureView(lue) }, wgpu::BindGroupEntry { binding: 1, resource: t.as_entire_binding() }];
            let liens = carte.create_bind_group(&wgpu::BindGroupDescriptor { label: None, layout: &self.cloche, entries: &e });
            dessine(&mut ordres, &self.floue, &liens, ecrite, 3);
        }
        self.ordres = Some(ordres);
        Ok(())
    }

    pub fn connait(&self, numero: u32) -> bool {
        self.calculees.contains_key(&numero)
    }

    /// L'image à prendre pour cette place à l'écran, et où la mettre dans la forme
    pub fn pinceau(&mut self, carte: &wgpu::Device, rendu: &mut Renderer, numero: u32, ecran: Affine) -> Result<(ImageBrush, Affine), String> {
        let q = self.calculees.get(&numero).ok_or("matière jamais calculée")?;
        let m = (ecran * q.place).as_coeffs();
        let points = m[0].hypot(m[1]).max(m[2].hypot(m[3]));       // points de l'écran par point de la matière
        let droite = m[..4] == [1.0, 0.0, 0.0, 1.0] && m[4].fract() == 0.0 && m[5].fract() == 0.0;
        let n = ((1.0 / points.max(1e-6)).log2().round().max(0.0) as u32).min(q.lin.mip_level_count() - 1);
        self.reduit(carte, numero, n)?;
        let q = self.calculees.get(&numero).ok_or("matière jamais calculée")?;
        let petite = q.taille.map(|t| (t >> n).max(1));
        let place = q.place * Affine::scale_non_uniform(f64::from(q.taille[0]) / f64::from(petite[0]), f64::from(q.taille[1]) / f64::from(petite[1]));
        if q.rendues.get(&n).is_none_or(|r| !r.propre) {
            let lien = self.lie_une(carte, &niveau(&q.lin, n));
            let mut ordres = self.prend(carte);
            let q = self.calculees.get_mut(&numero).ok_or("matière jamais calculée")?;
            let r = q.rendues.entry(n).or_insert_with(|| {
                let texture = texture(carte, petite, 1, CODE, wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC);
                let mut image = rendu.register_texture(texture.clone());
                image.alpha_type = ImageAlphaType::AlphaPremultiplied;
                Rendue { texture, pinceau: image.into(), propre: false }
            });
            r.propre = true;
            dessine(&mut ordres, &self.code, &lien, &r.texture.create_view(&Default::default()), 3);
            self.ordres = Some(ordres);
            rendu.mark_override_image_dirty(&r.pinceau.image);
        }
        let r = &self.calculees[&numero].rendues[&n];
        Ok((r.pinceau.clone().with_quality(if droite { ImageQuality::Low } else { ImageQuality::Medium }), place))
    }
}
