//! Ce que tient la carte graphique d'une compo, et le dessin d'une image.
use crate::carte::{reduit, Carte};
use crate::ciel::{self, Ciel};
use std::collections::HashMap;
use wgpu::*;

const ECRAN: TextureFormat = TextureFormat::Rgba8UnormSrgb;
const FOND: TextureFormat = TextureFormat::Depth32Float;
const LISSE: u32 = 4;
const OMBRE: u32 = 2048;
pub const POINT: u64 = 40;

struct Maille {
    points: Buffer,
    faces: Buffer,
    nombre: u32,
}

/// Un objet à dessiner : sa forme, sa matière, son rang de place, et où commencent ses os
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Objet {
    pub matrice: [f32; 16],
    pub normale: [f32; 12],
    pub os: [u32; 4],
}

pub struct Moteur {
    q: Carte,
    taille: Extent3d,
    mailles: HashMap<u32, Maille>,
    images: HashMap<u32, TextureView>,
    matieres: HashMap<u32, BindGroup>,
    ciel: Ciel,
    table: TextureView,
    dessin: RenderPipeline,
    dessin_ombre: RenderPipeline,
    prises: [BindGroupLayout; 2],
    samplers: [Sampler; 3],
    vue: Buffer,
    groupe_ombre: BindGroup,
    ombre: TextureView,
    lisse: TextureView,
    fond: TextureView,
    sortie: Texture,
    retour: Buffer,
    blanc: TextureView,
}

fn octets<T>(x: &[T]) -> &[u8] {
    unsafe { std::slice::from_raw_parts(x.as_ptr().cast(), std::mem::size_of_val(x)) }
}

fn prise(n: u32, ty: BindingType) -> BindGroupLayoutEntry {
    BindGroupLayoutEntry { binding: n, visibility: ShaderStages::VERTEX_FRAGMENT, ty, count: None }
}

impl Moteur {
    pub fn carte(&self) -> &str {
        &self.q.nom
    }

    pub fn ouvre(l: u32, h: u32) -> Result<Self, String> {
        let q = Carte::ouvre()?;
        let taille = Extent3d { width: l, height: h, depth_or_array_layers: 1 };
        let tampon = |b| BindingType::Buffer { ty: b, has_dynamic_offset: false, min_binding_size: None };
        let (uni, lu) = (tampon(BufferBindingType::Uniform), tampon(BufferBindingType::Storage { read_only: true }));
        let img = BindingType::Texture { sample_type: TextureSampleType::Float { filterable: true }, view_dimension: TextureViewDimension::D2, multisampled: false };
        let sam = BindingType::Sampler(SamplerBindingType::Filtering);
        let pl = |e: &[BindGroupLayoutEntry]| q.c.create_bind_group_layout(&BindGroupLayoutDescriptor { label: None, entries: e });
        let p0 = pl(&[prise(0, uni), prise(1, lu), prise(2, lu), prise(3, img), prise(4, img), prise(5, sam), prise(6, sam)]);
        let p1 = pl(&[prise(0, uni), prise(1, img), prise(2, img), prise(3, img), prise(4, img), prise(5, sam)]);
        let prof = BindingType::Texture { sample_type: TextureSampleType::Depth, view_dimension: TextureViewDimension::D2, multisampled: false };
        let p2 = pl(&[prise(0, prof), prise(1, BindingType::Sampler(SamplerBindingType::Comparison))]);
        let m = q.c.create_shader_module(ShaderModuleDescriptor { label: None, source: ShaderSource::Wgsl(include_str!("modele.wgsl").into()) });
        let attributs = vertex_attr_array![0 => Float32x3, 1 => Float32x3, 2 => Float32x2, 3 => Uint8x4, 4 => Unorm8x4];
        let fais = |entree: &str, groupes: &[Option<&BindGroupLayout>], ecran: bool| {
            let l = q.c.create_pipeline_layout(&PipelineLayoutDescriptor { label: None, bind_group_layouts: groupes, immediate_size: 0 });
            q.c.create_render_pipeline(&RenderPipelineDescriptor {
                label: None,
                layout: Some(&l),
                vertex: VertexState { module: &m, entry_point: Some(entree), compilation_options: Default::default(), buffers: &[VertexBufferLayout { array_stride: POINT, step_mode: VertexStepMode::Vertex, attributes: &attributs }] },
                primitive: Default::default(),
                depth_stencil: Some(DepthStencilState { format: FOND, depth_write_enabled: Some(true), depth_compare: Some(CompareFunction::LessEqual), stencil: Default::default(), bias: DepthBiasState { constant: 0, slope_scale: if ecran { 0.0 } else { 1.5 }, clamp: 0.0 } }),
                multisample: MultisampleState { count: if ecran { LISSE } else { 1 }, ..Default::default() },
                fragment: ecran.then(|| FragmentState { module: &m, entry_point: Some("teinte"), compilation_options: Default::default(), targets: TEINTE }),
                multiview_mask: None,
                cache: None,
            })
        };
        const TEINTE: &[Option<ColorTargetState>] = &[Some(ColorTargetState { format: ECRAN, blend: None, write_mask: ColorWrites::ALL })];
        let dessin = fais("sommet", &[Some(&p0), Some(&p1), Some(&p2)], true);
        let dessin_ombre = fais("sommet_ombre", &[Some(&p0)], false);
        let cible = |t, format, n, usage| q.c.create_texture(&TextureDescriptor { label: None, size: t, mip_level_count: 1, sample_count: n, dimension: TextureDimension::D2, format, usage, view_formats: &[] });
        let att = TextureUsages::RENDER_ATTACHMENT;
        let carre = Extent3d { width: OMBRE, height: OMBRE, depth_or_array_layers: 1 };
        let ombre = cible(carre, FOND, 1, att | TextureUsages::TEXTURE_BINDING).create_view(&Default::default());
        let compare = q.c.create_sampler(&SamplerDescriptor { compare: Some(CompareFunction::LessEqual), mag_filter: FilterMode::Linear, min_filter: FilterMode::Linear, ..Default::default() });
        let groupe_ombre = q.c.create_bind_group(&BindGroupDescriptor { label: None, layout: &p2, entries: &[BindGroupEntry { binding: 0, resource: BindingResource::TextureView(&ombre) }, BindGroupEntry { binding: 1, resource: BindingResource::Sampler(&compare) }] });
        let lin = |m, a| SamplerDescriptor { address_mode_u: m, address_mode_v: m, mag_filter: FilterMode::Linear, min_filter: FilterMode::Linear, mipmap_filter: MipmapFilterMode::Linear, anisotropy_clamp: a, ..Default::default() };
        let samplers = [ciel::tourne(&q), q.c.create_sampler(&lin(AddressMode::ClampToEdge, 1)), q.c.create_sampler(&lin(AddressMode::Repeat, 8))];
        let pas = (l * 4).next_multiple_of(256);
        Ok(Self {
            vue: q.c.create_buffer(&BufferDescriptor { label: None, size: 512, usage: BufferUsages::UNIFORM | BufferUsages::COPY_DST, mapped_at_creation: false }),
            lisse: cible(taille, ECRAN, LISSE, att).create_view(&Default::default()),
            fond: cible(taille, FOND, LISSE, att).create_view(&Default::default()),
            sortie: cible(taille, ECRAN, 1, att | TextureUsages::COPY_SRC),
            retour: q.c.create_buffer(&BufferDescriptor { label: None, size: u64::from(pas * h), usage: BufferUsages::COPY_DST | BufferUsages::MAP_READ, mapped_at_creation: false }),
            blanc: q.image(1, 1, &[vec![255; 4]], TextureFormat::Rgba8Unorm),
            ciel: ciel::fait(&q, 2, 1, &[0.0; 8]),
            table: ciel::table(&q),
            mailles: HashMap::new(),
            images: HashMap::new(),
            matieres: HashMap::new(),
            prises: [p0, p1],
            samplers, groupe_ombre, ombre, dessin, dessin_ombre, taille, q,
        })
    }

    pub fn soleil(&self) -> [f32; 8] {
        self.ciel.soleil
    }

    pub fn maille(&mut self, n: u32, points: &[u8], faces: &[u32]) {
        let m = Maille { points: self.q.tampon(points, BufferUsages::VERTEX), faces: self.q.tampon(octets(faces), BufferUsages::INDEX), nombre: faces.len() as u32 };
        self.mailles.insert(n, m);
    }

    /// vraie : des couleurs, à rendre linéaires ; sinon des nombres
    pub fn image(&mut self, n: u32, l: u32, h: u32, p: &[u8], vraie: bool) {
        let niveaux = reduit(l as usize, h as usize, p.iter().enumerate().map(|(i, v)| { let x = f32::from(*v) / 255.0; if vraie && i % 4 < 3 { x * x } else { x } }).collect());
        let o: Vec<Vec<u8>> = niveaux.iter().enumerate().map(|(k, q)| if k == 0 { p.to_vec() } else { q.iter().enumerate().map(|(i, x)| ((if vraie && i % 4 < 3 { x.sqrt() } else { *x }) * 255.0 + 0.5) as u8).collect() }).collect();
        let v = self.q.image(l, h, &o, if vraie { ECRAN } else { TextureFormat::Rgba8Unorm });
        self.images.insert(n, v);
    }

    /// nombres : couleur, émission, rugosité, métal, relief ; images : 0 s'il n'y en a pas
    pub fn matiere(&mut self, n: u32, nombres: &[f32; 11], images: &[u32; 4]) {
        let drapeaux: u32 = images.iter().enumerate().map(|(i, k)| u32::from(self.images.contains_key(k)) << i).sum();
        let mut o: Vec<u8> = octets(nombres).to_vec();
        o.extend(drapeaux.to_ne_bytes());
        let b = self.q.tampon(&o, BufferUsages::UNIFORM);
        let t = |i: usize| BindingResource::TextureView(self.images.get(&images[i]).unwrap_or(&self.blanc));
        let g = self.q.c.create_bind_group(&BindGroupDescriptor {
            label: None,
            layout: &self.prises[1],
            entries: &[
                BindGroupEntry { binding: 0, resource: b.as_entire_binding() },
                BindGroupEntry { binding: 1, resource: t(0) },
                BindGroupEntry { binding: 2, resource: t(1) },
                BindGroupEntry { binding: 3, resource: t(2) },
                BindGroupEntry { binding: 4, resource: t(3) },
                BindGroupEntry { binding: 5, resource: BindingResource::Sampler(&self.samplers[2]) },
            ],
        });
        self.matieres.insert(n, g);
    }

    pub fn ciel(&mut self, l: u32, h: u32, p: &[f32]) {
        self.ciel = ciel::fait(&self.q, l, h, p);
    }

    /// vue : la structure Vue du nuanceur, sans les lumières de l'ambiance (vides). quoi : (forme, matière) de chaque objet
    pub fn dessine(&mut self, vue: &mut [f32; 76], fond: [f32; 4], objets: &[Objet], quoi: &[[u32; 2]], os: &[f32], sortie: &mut [u8]) -> Result<(), String> {
        for (i, s) in self.ciel.sh.iter().enumerate() {
            vue[32 + i * 4..36 + i * 4].copy_from_slice(s);
        }
        let q = &self.q;
        q.f.write_buffer(&self.vue, 0, octets(&vue[..]));
        let places = q.tampon(octets(objets), BufferUsages::STORAGE);
        let os = q.tampon(if os.is_empty() { &[0; 64] } else { octets(os) }, BufferUsages::STORAGE);
        let g = q.c.create_bind_group(&BindGroupDescriptor {
            label: None,
            layout: &self.prises[0],
            entries: &[
                BindGroupEntry { binding: 0, resource: self.vue.as_entire_binding() },
                BindGroupEntry { binding: 1, resource: places.as_entire_binding() },
                BindGroupEntry { binding: 2, resource: os.as_entire_binding() },
                BindGroupEntry { binding: 3, resource: BindingResource::TextureView(&self.ciel.vue) },
                BindGroupEntry { binding: 4, resource: BindingResource::TextureView(&self.table) },
                BindGroupEntry { binding: 5, resource: BindingResource::Sampler(&self.samplers[0]) },
                BindGroupEntry { binding: 6, resource: BindingResource::Sampler(&self.samplers[1]) },
            ],
        });
        let mut e = q.c.create_command_encoder(&Default::default());
        let prof = |v| Some(RenderPassDepthStencilAttachment { view: v, depth_ops: Some(Operations { load: LoadOp::Clear(1.0), store: StoreOp::Store }), stencil_ops: None });
        let tous = |p: &mut RenderPass, ecran: bool| {
            for (i, [forme, mat]) in quoi.iter().enumerate() {
                let (Some(m), Some(t)) = (self.mailles.get(forme), self.matieres.get(mat)) else { continue };
                if ecran {
                    p.set_bind_group(1, t, &[]);
                }
                p.set_vertex_buffer(0, m.points.slice(..));
                p.set_index_buffer(m.faces.slice(..), IndexFormat::Uint32);
                p.draw_indexed(0..m.nombre, 0, i as u32..i as u32 + 1);
            }
        };
        {
            let mut p = e.begin_render_pass(&RenderPassDescriptor { depth_stencil_attachment: prof(&self.ombre), ..Default::default() });
            p.set_pipeline(&self.dessin_ombre);
            p.set_bind_group(0, &g, &[]);
            if vue[73] > 0.0 {
                tous(&mut p, false);
            }
        }
        {
            let but = self.sortie.create_view(&Default::default());
            let c = Color { r: fond[0].into(), g: fond[1].into(), b: fond[2].into(), a: fond[3].into() };
            let mut p = e.begin_render_pass(&RenderPassDescriptor {
                color_attachments: &[Some(RenderPassColorAttachment { view: &self.lisse, depth_slice: None, resolve_target: Some(&but), ops: Operations { load: LoadOp::Clear(c), store: StoreOp::Discard } })],
                depth_stencil_attachment: prof(&self.fond),
                ..Default::default()
            });
            p.set_pipeline(&self.dessin);
            p.set_bind_group(0, &g, &[]);
            p.set_bind_group(2, &self.groupe_ombre, &[]);
            tous(&mut p, true);
        }
        let (l, h) = (self.taille.width as usize * 4, self.taille.height as usize);
        let pas = l.next_multiple_of(256);
        e.copy_texture_to_buffer(self.sortie.as_image_copy(), TexelCopyBufferInfo { buffer: &self.retour, layout: TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(pas as u32), rows_per_image: None } }, self.taille);
        q.f.submit(Some(e.finish()));
        self.retour.slice(..).map_async(MapMode::Read, |_| {});
        q.c.poll(PollType::wait_indefinitely()).map_err(|e| e.to_string())?;
        {
            let d = self.retour.slice(..).get_mapped_range();
            for y in 0..h {
                sortie[y * l..(y + 1) * l].copy_from_slice(&d[y * pas..y * pas + l]);
            }
        }
        self.retour.unmap();
        Ok(())
    }
}
