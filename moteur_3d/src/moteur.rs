//! Ce que tient la carte graphique d'une compo, et le dessin de ses tranches.
use crate::carte::{reduit, Carte};
use crate::ciel::{self, Ciel};
use crate::tuyaux::{Tuyaux, ECRAN, FOND, LISSE};
use std::collections::HashMap;
use wgpu::*;

const OMBRE: u32 = 2048;
pub const POINT: u64 = 48;
/// la taille, en mémoire, d'un réglage de passe : la plus petite que toutes les cartes acceptent
const CRAN: u64 = 256;
/// La sorte d'un objet qui ne sert qu'à `lumiere`
const RECOIT: u32 = 1;

struct Maille {
    points: Buffer,
    faces: Buffer,
    nombre: u32,
}

/// Une matière : ses images, et si elle est trouée ou à moitié transparente
struct Matiere {
    groupe: BindGroup,
    trouee: bool,
    voile: bool,
}

/// La place d'un objet, et ses os
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Place {
    pub matrice: [f32; 16],
    pub normale: [f32; 12],
    pub os: [u32; 4],
}

/// Tout ce qui change d'une image à l'autre
pub struct Scene<'a> {
    /// la structure Vue du nuanceur ; les lumières de l'ambiance y sont laissées vides
    pub vue: [f32; 52],
    pub places: &'a [Place],
    /// la forme, la matière, la sorte (0 : plein ; 1 : reçoit la lumière pour un calque à plat ; 2 : ne fait que de l'ombre ; 3 et plus : à moitié effacé, un numéro par matière de chaque calque) et si l'objet fait de l'ombre
    pub quoi: &'a [[u32; 4]],
    pub os: &'a [f32],
    pub lampes: &'a [f32],
    pub ombres: &'a [f32],
    pub plans: &'a [f32],
}

pub struct Moteur {
    q: Carte,
    t: Tuyaux,
    taille: Extent3d,
    mailles: HashMap<u32, Maille>,
    images: HashMap<u32, TextureView>,
    matieres: HashMap<u32, Matiere>,
    ciel: Ciel,
    table: TextureView,
    reflets: TextureView,
    samplers: [Sampler; 4],
    ombres: Vec<TextureView>,
    groupe_ombre: BindGroup,
    lisse: TextureView,
    fond: TextureView,
    sortie: Texture,
    retour: Buffer,
    blanc: TextureView,
    scene: Option<(BindGroup, Vec<[u32; 4]>, [f32; 16])>,
}

pub fn octets<T>(x: &[T]) -> &[u8] {
    unsafe { std::slice::from_raw_parts(x.as_ptr().cast(), std::mem::size_of_val(x)) }
}

fn ou_vide(x: &[f32]) -> &[u8] {
    if x.is_empty() {
        &[0; 128]
    } else {
        octets(x)
    }
}

impl Moteur {
    pub fn carte(&self) -> &str {
        &self.q.nom
    }

    pub fn ouvre(l: u32, h: u32) -> Result<Self, String> {
        let q = Carte::ouvre()?;
        let t = Tuyaux::monte(&q.c, include_str!("modele.wgsl"), POINT);
        let taille = Extent3d { width: l, height: h, depth_or_array_layers: 1 };
        let cible = |format, n, usage| q.c.create_texture(&TextureDescriptor { label: None, size: taille, mip_level_count: 1, sample_count: n, dimension: TextureDimension::D2, format, usage, view_formats: &[] });
        let att = TextureUsages::RENDER_ATTACHMENT;
        let compare = q.c.create_sampler(&SamplerDescriptor { compare: Some(CompareFunction::LessEqual), mag_filter: FilterMode::Linear, min_filter: FilterMode::Linear, ..Default::default() });
        let lin = |m, a| SamplerDescriptor { address_mode_u: m, address_mode_v: m, mag_filter: FilterMode::Linear, min_filter: FilterMode::Linear, mipmap_filter: MipmapFilterMode::Linear, anisotropy_clamp: a, ..Default::default() };
        let samplers = [ciel::tourne(&q), q.c.create_sampler(&lin(AddressMode::ClampToEdge, 1)), q.c.create_sampler(&lin(AddressMode::Repeat, 8)), compare];
        let (ombres, groupe_ombre) = Self::ombres(&q, &t, &samplers[3], 1);
        let pas = (l * 4).next_multiple_of(256);
        Ok(Self {
            lisse: cible(ECRAN, LISSE, att).create_view(&Default::default()),
            fond: cible(FOND, LISSE, att).create_view(&Default::default()),
            sortie: cible(ECRAN, 1, att | TextureUsages::COPY_SRC),
            retour: q.c.create_buffer(&BufferDescriptor { label: None, size: u64::from(pas * h), usage: BufferUsages::COPY_DST | BufferUsages::MAP_READ, mapped_at_creation: false }),
            blanc: q.image(1, 1, &[vec![255; 4]], TextureFormat::Rgba8Unorm),
            ciel: ciel::fait(&q, 2, 1, &[0.0; 8], 10.0),
            table: ciel::table(&q),
            reflets: q.image(64, 64, &[include_bytes!("reflets.bin").to_vec()], TextureFormat::Rgba16Float),
            mailles: HashMap::new(),
            images: HashMap::new(),
            matieres: HashMap::new(),
            scene: None,
            samplers, ombres, groupe_ombre, taille, t, q,
        })
    }

    /// Les images où chaque lampe range ce qu'elle voit
    fn ombres(q: &Carte, t: &Tuyaux, compare: &Sampler, n: u32) -> (Vec<TextureView>, BindGroup) {
        let n = n.max(2);                               // une seule ne ferait pas une pile d'images
        let o = q.c.create_texture(&TextureDescriptor { label: None, size: Extent3d { width: OMBRE, height: OMBRE, depth_or_array_layers: n }, mip_level_count: 1, sample_count: 1, dimension: TextureDimension::D2, format: FOND, usage: TextureUsages::RENDER_ATTACHMENT | TextureUsages::TEXTURE_BINDING, view_formats: &[] });
        let v = (0..n).map(|i| o.create_view(&TextureViewDescriptor { dimension: Some(TextureViewDimension::D2), base_array_layer: i, array_layer_count: Some(1), ..Default::default() })).collect();
        let tout = o.create_view(&TextureViewDescriptor { dimension: Some(TextureViewDimension::D2Array), ..Default::default() });
        let g = q.c.create_bind_group(&BindGroupDescriptor { label: None, layout: &t.prises[3], entries: &[BindGroupEntry { binding: 0, resource: BindingResource::TextureView(&tout) }, BindGroupEntry { binding: 1, resource: BindingResource::Sampler(compare) }] });
        (v, g)
    }

    pub fn soleil(&self) -> [f32; 8] {
        self.ciel.soleil
    }

    pub fn maille(&mut self, n: u32, points: &[u8], faces: &[u32]) {
        let m = Maille { points: self.q.tampon(points, BufferUsages::VERTEX), faces: self.q.tampon(octets(faces), BufferUsages::INDEX), nombre: faces.len() as u32 };
        self.mailles.insert(n, m);
    }

    pub fn oublie(&mut self, n: u32) {
        self.mailles.remove(&n);
        self.images.remove(&n);
        self.matieres.remove(&n);
    }

    /// vraie : des couleurs, à rendre linéaires ; sinon des nombres
    pub fn image(&mut self, n: u32, l: u32, h: u32, p: &[u8], vraie: bool) -> Result<(), String> {
        let large = self.q.c.limits().max_texture_dimension_2d;
        if l > large || h > large {
            return Err(format!("image de {l} x {h} points, trop grande pour cette carte"));
        }
        let lin = |(i, v): (usize, &u8)| { let x = f32::from(*v) / 255.0; if vraie && i % 4 < 3 { x * x } else { x } };
        let niveaux = reduit(l as usize, h as usize, p.iter().enumerate().map(lin).collect());
        let code = |(i, x): (usize, &f32)| ((if vraie && i % 4 < 3 { x.sqrt() } else { *x }) * 255.0 + 0.5) as u8;
        let o: Vec<Vec<u8>> = niveaux.iter().enumerate().map(|(k, q)| if k == 0 { p.to_vec() } else { q.iter().enumerate().map(code).collect() }).collect();
        let v = self.q.image(l, h, &o, if vraie { ECRAN } else { TextureFormat::Rgba8Unorm });
        self.images.insert(n, v);
        Ok(())
    }

    /// nombres : la structure Matiere du nuanceur ; images : 0 s'il n'y en a pas
    pub fn matiere(&mut self, n: u32, nombres: &[u32; 64], images: &[u32; 6]) {
        let mut o = *nombres;
        o[12] = images.iter().enumerate().map(|(i, k)| u32::from(self.images.contains_key(k)) << i).sum();
        let b = self.q.tampon(octets(&o), BufferUsages::UNIFORM);
        let t = |i: usize| BindingResource::TextureView(self.images.get(&images[i]).unwrap_or(&self.blanc));
        let mut e = vec![BindGroupEntry { binding: 0, resource: b.as_entire_binding() }];
        e.extend((0..6).map(|i| BindGroupEntry { binding: i as u32 + 1, resource: t(i) }));
        e.push(BindGroupEntry { binding: 7, resource: BindingResource::Sampler(&self.samplers[2]) });
        let groupe = self.q.c.create_bind_group(&BindGroupDescriptor { label: None, layout: &self.t.prises[1], entries: &e });
        let (seuil, plein) = (f32::from_bits(o[14]), f32::from_bits(o[3]) >= 1.0 && o[12] & 32 == 0);
        self.matieres.insert(n, Matiere { groupe, trouee: !plein, voile: !plein && seuil < 0.0 });
    }

    pub fn ciel(&mut self, l: u32, h: u32, p: &[f32], seuil: f32) {
        self.ciel = ciel::fait(&self.q, l, h, p, seuil);
    }

    /// Envoie ce qui change, et calcule les ombres
    pub fn prepare(&mut self, s: &Scene) {
        let mut vue = s.vue;
        for (i, x) in self.ciel.sh.iter().enumerate() {
            vue[32 + i * 4..36 + i * 4].copy_from_slice(x);
        }
        let n = (s.ombres.len() / 16) as u32;
        if n as usize > self.ombres.len() {
            (self.ombres, self.groupe_ombre) = Self::ombres(&self.q, &self.t, &self.samplers[3], n);
        }
        let q = &self.q;
        let st = BufferUsages::STORAGE;
        let places = if s.places.is_empty() { &[0; 128][..] } else { octets(s.places) };
        let b = [q.tampon(octets(&vue), BufferUsages::UNIFORM), q.tampon(places, st), q.tampon(ou_vide(s.os), st), q.tampon(ou_vide(s.lampes), st), q.tampon(ou_vide(s.ombres), st), q.tampon(ou_vide(s.plans), st)];
        let ent = |i, k: usize| BindGroupEntry { binding: i, resource: b[k].as_entire_binding() };
        let img = |i, v| BindGroupEntry { binding: i, resource: BindingResource::TextureView(v) };
        let sam = |i, k: usize| BindGroupEntry { binding: i, resource: BindingResource::Sampler(&self.samplers[k]) };
        let g = q.c.create_bind_group(&BindGroupDescriptor { label: None, layout: &self.t.prises[0], entries: &[ent(0, 0), ent(1, 1), ent(2, 2), img(3, &self.ciel.vue), img(4, &self.table), sam(5, 0), sam(6, 1), ent(7, 3), ent(8, 4), ent(9, 5), img(10, &self.reflets)] });
        if n > 0 {
            let passes: Vec<([f32; 16], [i32; 2])> = s.ombres.chunks_exact(16).map(|m| (m.try_into().unwrap(), [0, 0])).collect();
            let gp = self.passes(&passes);
            let mut e = q.c.create_command_encoder(&Default::default());
            for i in 0..n {
                let mut p = e.begin_render_pass(&RenderPassDescriptor { depth_stencil_attachment: profondeur(&self.ombres[i as usize]), ..Default::default() });
                p.set_bind_group(0, &g, &[]);
                p.set_bind_group(2, &gp, &[(u64::from(i) * CRAN) as u32]);
                for (rang, x) in s.quoi.iter().enumerate().filter(|(_, x)| x[3] > 0) {
                    let trouee = f32::from_bits(s.places[rang].os[3]) < 1.0 || self.matieres.get(&x[1]).is_some_and(|m| m.trouee);
                    p.set_pipeline(if trouee { &self.t.ombre_trouee } else { &self.t.ombre });
                    self.objet(&mut p, rang, x);
                }
            }
            q.f.submit(Some(e.finish()));
        }
        self.scene = Some((g, s.quoi.to_vec(), s.vue[..16].try_into().unwrap()));
    }

    /// Les réglages de chaque passe : sa matrice, le rang de sa tranche, et ce qu'on en veut
    fn passes(&self, x: &[([f32; 16], [i32; 2])]) -> BindGroup {
        let mut o = vec![0u8; x.len() * CRAN as usize];
        for (i, (m, rang)) in x.iter().enumerate() {
            let d = i * CRAN as usize;
            o[d..d + 64].copy_from_slice(octets(m));
            o[d + 64..d + 72].copy_from_slice(octets(rang));
        }
        let b = self.q.tampon(&o, BufferUsages::UNIFORM);
        self.q.c.create_bind_group(&BindGroupDescriptor { label: None, layout: &self.t.prises[2], entries: &[BindGroupEntry { binding: 0, resource: BindingResource::Buffer(BufferBinding { buffer: &b, offset: 0, size: BufferSize::new(80) }) }] })
    }

    fn objet(&self, p: &mut RenderPass, rang: usize, x: &[u32; 4]) {
        let (Some(m), Some(t)) = (self.mailles.get(&x[0]), self.matieres.get(&x[1])) else { return };
        p.set_bind_group(1, &t.groupe, &[]);
        p.set_vertex_buffer(0, m.points.slice(..));
        p.set_index_buffer(m.faces.slice(..), IndexFormat::Uint32);
        p.draw_indexed(0..m.nombre, 0, rang as u32..rang as u32 + 1);
    }

    /// Les objets dans cet ordre : d'abord ceux qui cachent ce qui est derrière eux, puis les autres
    fn objets(&self, p: &mut RenderPass, quoi: &[[u32; 4]]) {
        let voile = |x: &[u32; 4]| self.matieres.get(&x[1]).is_some_and(|m| m.voile);
        p.set_pipeline(&self.t.plein);
        for (i, x) in quoi.iter().enumerate().filter(|(_, x)| x[2] == 0 && !voile(x)) {
            self.objet(p, i, x);
        }
        let mut i = 0;
        while i < quoi.len() {
            // les morceaux à moitié effacés d'une même matière se suivent : on n'en voit que le devant
            let fin = (i..quoi.len()).find(|k| quoi[*k][2] != quoi[i][2]).unwrap_or(quoi.len());
            if quoi[i][2] > 2 {
                p.set_pipeline(&self.t.silhouette);
                for (k, x) in quoi[i..fin].iter().enumerate().filter(|(_, x)| !voile(x)) {
                    self.objet(p, i + k, x);
                }
            }
            if !matches!(quoi[i][2], RECOIT | 2) {
                p.set_pipeline(&self.t.voile);
                for (k, x) in quoi[i..fin].iter().enumerate().filter(|(_, x)| x[2] > 2 || voile(x)) {
                    self.objet(p, i + k, x);
                }
            }
            i = fin;
        }
    }

    /// Une tranche, sur un fond transparent. ou : le morceau de l'image à rendre (x, y, largeur, hauteur), depuis le haut
    pub fn tranche(&mut self, rang: i32, ou: [u32; 4], sortie: &mut [u8]) -> Result<(), String> {
        self.rend([rang, 0], None, ou, sortie)
    }

    /// Ce que cet objet reçoit de lumière, lui seul : jusqu'à sa pleine couleur, ou ce qui la dépasse
    pub fn lumiere(&mut self, objet: u32, trop: bool, ou: [u32; 4], sortie: &mut [u8]) -> Result<(), String> {
        self.rend([0, 1 + i32::from(trop)], Some(objet as usize), ou, sortie)
    }

    fn rend(&mut self, rang: [i32; 2], seul: Option<usize>, ou: [u32; 4], sortie: &mut [u8]) -> Result<(), String> {
        let (g, quoi, projection) = self.scene.as_ref().ok_or("rien n'est prêt")?;
        let [x, y, l, h] = ou;
        if l == 0 || h == 0 || x + l > self.taille.width || y + h > self.taille.height || sortie.len() != (l * h * 4) as usize {
            return Err("morceau d'image hors de l'image".into());
        }
        let q = &self.q;
        let gp = self.passes(&[(*projection, rang)]);
        let mut e = q.c.create_command_encoder(&Default::default());
        {
            let but = self.sortie.create_view(&Default::default());
            let mut p = e.begin_render_pass(&RenderPassDescriptor {
                color_attachments: &[Some(RenderPassColorAttachment { view: &self.lisse, depth_slice: None, resolve_target: Some(&but), ops: Operations { load: LoadOp::Clear(Color::TRANSPARENT), store: StoreOp::Discard } })],
                depth_stencil_attachment: profondeur(&self.fond),
                ..Default::default()
            });
            p.set_scissor_rect(x, y, l, h);
            p.set_bind_group(0, g, &[]);
            p.set_bind_group(2, &gp, &[0]);
            p.set_bind_group(3, &self.groupe_ombre, &[]);
            match seul {
                None => self.objets(&mut p, quoi),
                Some(i) => {
                    p.set_pipeline(&self.t.plein);
                    self.objet(&mut p, i, quoi.get(i).ok_or("cet objet n'existe pas")?);
                }
            }
        }
        let pas = (l * 4).next_multiple_of(256);
        let but = TexelCopyBufferInfo { buffer: &self.retour, layout: TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(pas), rows_per_image: None } };
        let source = TexelCopyTextureInfo { origin: Origin3d { x, y, z: 0 }, ..self.sortie.as_image_copy() };
        e.copy_texture_to_buffer(source, but, Extent3d { width: l, height: h, depth_or_array_layers: 1 });
        q.f.submit(Some(e.finish()));
        let (ligne, pas) = ((l * 4) as usize, pas as usize);
        let lu = self.retour.slice(..(pas * h as usize) as u64);
        lu.map_async(MapMode::Read, |_| {});
        q.c.poll(PollType::wait_indefinitely()).map_err(|e| e.to_string())?;
        {
            let d = lu.get_mapped_range();
            for (a, b) in sortie.chunks_exact_mut(ligne).zip(d.chunks(pas)) {
                a.copy_from_slice(&b[..ligne]);
            }
        }
        self.retour.unmap();
        Ok(())
    }
}

fn profondeur(v: &TextureView) -> Option<RenderPassDepthStencilAttachment<'_>> {
    Some(RenderPassDepthStencilAttachment { view: v, depth_ops: Some(Operations { load: LoadOp::Clear(1.0), store: StoreOp::Store }), stencil_ops: None })
}
