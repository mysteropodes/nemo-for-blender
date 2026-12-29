//! Le flou d'une photo, calculé sur la carte : elle n'a pas à revenir de Blender quand seule la force du flou change.
//! Un flou large se calcule sur une réduction de l'image, puis s'agrandit sans que cela se voie.

use crate::peintures::Peinture;
use std::collections::{HashMap, HashSet};
use vello::kurbo::Affine;
use vello::peniko::{ImageAlphaType, ImageBrush, ImageQuality};
use vello::{wgpu, Renderer};

/// Une cloche tient au moins sur ce nombre de points
const FINESSE: f64 = 4.0;
/// Ce qui dépasse de l'image de chaque côté : son bord se lit juste, même tourné
const MARGE: u32 = 2;

/// Les deux cloches qui imitent ensemble le flou d'image du kit, et celle de ses bords. Il lit l'image en 32 endroits, et la
/// carte prend une version d'autant plus réduite que l'endroit est loin : le milieu reste plus net qu'une cloche, les côtés
/// vont plus loin. `ecart` : la moitié du rayon, en pixels de l'image. Mesuré de 6 à 90 pixels de rayon, sur la carte d'un Mac
/// et sur la simulation qui donne les mêmes nombres ; les parts (0,8 et 0,2) sont dans photos.wgsl.
pub fn lectures(ecart: f64) -> (f64, f64, f64) {
    (0.88 * ecart, 1.62 * ecart, 1.12 * ecart)
}

/// Ce que garde la couleur, en plus de la transparence, là où l'image s'arrête : les versions réduites y contiennent déjà du noir, moins quand le flou est fort
pub fn teinte(ecart: f64) -> f32 {
    (0.79 + 0.0126 * (ecart - 20.0).max(0.0)).min(1.0) as f32
}

/// Un écart, sur une image réduite de `pas` : réduire puis agrandir adoucit déjà un peu
pub fn reduit(ecart: f64, pas: f64) -> f32 {
    let r = ((ecart * ecart - (pas * pas - 1.0) / 4.0).max(0.0).sqrt() / pas) as f32;
    if r < 0.05 {
        0.0
    } else {
        r
    }
}

#[repr(C)]
#[derive(Clone, Copy, PartialEq)]
struct Reglage {
    sortie: [u32; 2],
    source: [u32; 2],
    marge: u32,
    cloche: f32,
    tendu: u32,
    large: f32,
    bord: f32,
    teinte: f32,
    vide: [f32; 2],
}

struct Photo {
    fait: Reglage,
    niveau: usize,
    source: wgpu::Texture,
    reglage: wgpu::Buffer,
    lien: wgpu::BindGroup,
    pinceau: ImageBrush,
}

pub struct Photos {
    passes: Vec<wgpu::ComputePipeline>,
    forme: wgpu::BindGroupLayout,
    /// (image, combientième emploi dans la pile) → son flou
    pretes: HashMap<(u32, u32), Photo>,
    /// les images remplacées depuis leur dernier flou
    changees: HashSet<(u32, u32)>,
}

fn entree(binding: u32, ty: wgpu::BindingType) -> wgpu::BindGroupLayoutEntry {
    wgpu::BindGroupLayoutEntry { binding, visibility: wgpu::ShaderStages::COMPUTE, ty, count: None }
}

fn tampon(ty: wgpu::BufferBindingType) -> wgpu::BindingType {
    wgpu::BindingType::Buffer { ty, has_dynamic_offset: false, min_binding_size: None }
}

fn octets(r: &Reglage) -> &[u8] {
    // SAFETY: huit nombres de quatre octets côte à côte
    unsafe { std::slice::from_raw_parts((r as *const Reglage).cast(), std::mem::size_of::<Reglage>()) }
}

impl Photos {
    pub fn nouveau(carte: &wgpu::Device) -> Self {
        let forme = carte.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("nemo-2d-photos"),
            entries: &[
                entree(0, tampon(wgpu::BufferBindingType::Uniform)),
                entree(1, wgpu::BindingType::Texture { sample_type: wgpu::TextureSampleType::Float { filterable: false }, view_dimension: wgpu::TextureViewDimension::D2, multisampled: false }),
                entree(2, tampon(wgpu::BufferBindingType::Storage { read_only: false })),
                entree(3, wgpu::BindingType::StorageTexture { access: wgpu::StorageTextureAccess::WriteOnly, format: wgpu::TextureFormat::Rgba8Unorm, view_dimension: wgpu::TextureViewDimension::D2 }),
            ],
        });
        let texte = carte.create_shader_module(wgpu::ShaderModuleDescriptor { label: Some("photos.wgsl"), source: wgpu::ShaderSource::Wgsl(include_str!("photos.wgsl").into()) });
        let plan = carte.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor { label: None, bind_group_layouts: &[Some(&forme)], immediate_size: 0 });
        let passes = ["en_largeur", "en_hauteur"]
            .iter()
            .map(|nom| carte.create_compute_pipeline(&wgpu::ComputePipelineDescriptor { label: Some(nom), layout: Some(&plan), module: &texte, entry_point: Some(nom), compilation_options: Default::default(), cache: None }))
            .collect();
        Self { passes, forme, pretes: HashMap::new(), changees: HashSet::new() }
    }

    /// Cette image a été remplacée
    pub fn change(&mut self, numero: u32) {
        self.changees.extend(self.pretes.keys().filter(|c| c.0 == numero));
    }

    /// L'image adoucie et sa place dans la forme. `ecart` : en pixels de l'image ; `ecran` : la place de la forme à l'écran
    pub fn floue(&mut self, carte: &wgpu::Device, file: &wgpu::Queue, rendu: &mut Renderer, cle: (u32, u32), p: &Peinture, ecart: f32, tendu: bool, ecran: Affine) -> Result<(ImageBrush, Affine), String> {
        let ecart = f64::from(ecart);
        if !ecart.is_finite() || ecart < 0.0 {
            return Err("flou de photo impossible".into());
        }
        let niveau = p.niveau(ecran).max((ecart / FINESSE).max(1.0).log2().floor() as usize).min(p.niveaux() - 1);
        let (pixels, w, h) = p.pixels(niveau);
        let pas = f64::from(1u32 << niveau);
        let (fine, large, bord) = lectures(ecart);
        let cloche = reduit(fine, pas);
        let r = Reglage { sortie: [w + 2 * MARGE, h + 2 * MARGE], source: [w, h], marge: MARGE, cloche, tendu: tendu.into(), large: if cloche > 0.0 { reduit(large, pas) } else { 0.0 }, bord: reduit(bord, pas), teinte: teinte(ecart), vide: [0.0; 2] };
        if self.pretes.get(&cle).is_none_or(|q| q.fait.source != r.source) {
            if let Some(q) = self.pretes.remove(&cle) {
                rendu.unregister_texture(q.pinceau.image);
            }
            let q = self.batit(carte, rendu, r, niveau);
            self.pretes.insert(cle, q);
            self.changees.insert(cle);
        }
        let neuve = self.changees.remove(&cle);
        let q = self.pretes.get_mut(&cle).ok_or("photo perdue")?;
        if neuve || q.niveau != niveau {
            file.write_texture(q.source.as_image_copy(), pixels, wgpu::TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(w * 4), rows_per_image: None }, wgpu::Extent3d { width: w, height: h, depth_or_array_layers: 1 });
        }
        if neuve || q.niveau != niveau || q.fait != r {
            (q.fait, q.niveau) = (r, niveau);
            file.write_buffer(&q.reglage, 0, octets(&r));
            let mut ordres = carte.create_command_encoder(&Default::default());
            for (passe, haut) in self.passes.iter().zip([h, r.sortie[1]]) {
                let mut c = ordres.begin_compute_pass(&Default::default());
                c.set_pipeline(passe);
                c.set_bind_group(0, &q.lien, &[]);
                c.dispatch_workgroups(r.sortie[0].div_ceil(8), haut.div_ceil(8), 1);
            }
            file.submit(Some(ordres.finish()));
            rendu.mark_override_image_dirty(&q.pinceau.image);
        }
        let place = p.place(niveau) * Affine::translate((-f64::from(MARGE), -f64::from(MARGE)));
        Ok((q.pinceau.clone().with_quality(ImageQuality::Medium), place))
    }

    fn batit(&self, carte: &wgpu::Device, rendu: &mut Renderer, r: Reglage, niveau: usize) -> Photo {
        let texture = |taille: [u32; 2], usage| {
            carte.create_texture(&wgpu::TextureDescriptor {
                label: Some("nemo-2d-photo"),
                size: wgpu::Extent3d { width: taille[0], height: taille[1], depth_or_array_layers: 1 },
                mip_level_count: 1,
                sample_count: 1,
                dimension: wgpu::TextureDimension::D2,
                format: wgpu::TextureFormat::Rgba8Unorm,
                usage,
                view_formats: &[],
            })
        };
        let source = texture(r.source, wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST);
        let sortie = texture(r.sortie, wgpu::TextureUsages::STORAGE_BINDING | wgpu::TextureUsages::COPY_SRC);
        let tampon = |taille: u64, usage| carte.create_buffer(&wgpu::BufferDescriptor { label: Some("photo"), size: taille, usage, mapped_at_creation: false });
        let entre = tampon(u64::from(r.sortie[0]) * u64::from(r.source[1]) * 16, wgpu::BufferUsages::STORAGE);
        let reglage = tampon(std::mem::size_of::<Reglage>() as u64, wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST);
        let (vs, vd) = (source.create_view(&Default::default()), sortie.create_view(&Default::default()));
        let lien = carte.create_bind_group(&wgpu::BindGroupDescriptor {
            label: None,
            layout: &self.forme,
            entries: &[
                wgpu::BindGroupEntry { binding: 0, resource: reglage.as_entire_binding() },
                wgpu::BindGroupEntry { binding: 1, resource: wgpu::BindingResource::TextureView(&vs) },
                wgpu::BindGroupEntry { binding: 2, resource: entre.as_entire_binding() },
                wgpu::BindGroupEntry { binding: 3, resource: wgpu::BindingResource::TextureView(&vd) },
            ],
        });
        let mut image = rendu.register_texture(sortie);
        image.alpha_type = ImageAlphaType::AlphaPremultiplied;
        Photo { fait: r, niveau, source, reglage, lien, pinceau: image.into() }
    }
}
