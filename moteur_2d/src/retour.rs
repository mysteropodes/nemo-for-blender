//! Ramener les images de la carte. Plusieurs peuvent être en route : pendant que la carte finit l'une, Blender prépare la suivante.
//! D'après `compositor_readback.rs` de Nemo, sans son compte de la mémoire.

use crate::charge::{Charge, TEMOINS};
use std::collections::VecDeque;
use std::sync::mpsc;
use vello::wgpu;

/// Images en route, au plus
const PLUS: usize = 8;

type Dit = mpsc::Receiver<Result<(), wgpu::BufferAsyncError>>;

struct EnRoute {
    tampon: wgpu::Buffer,
    envoi: wgpu::SubmissionIndex,
    dit: Dit,
    /// dessins à vérifier, dont les points témoins suivent l'image
    temoins: usize,
}

pub struct Retour {
    libres: Vec<wgpu::Buffer>,
    route: VecDeque<EnRoute>,
    ligne: usize,
    pas: u32,
    taille: wgpu::Extent3d,
}

impl Retour {
    pub fn nouveau(largeur: u32, hauteur: u32) -> Self {
        let ligne = largeur * 4;
        let pas = ligne.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
        Self { libres: vec![], route: VecDeque::new(), ligne: ligne as usize, pas, taille: wgpu::Extent3d { width: largeur, height: hauteur, depth_or_array_layers: 1 } }
    }

    fn octets(&self) -> u64 {
        u64::from(self.pas) * u64::from(self.taille.height)
    }

    /// Demande une copie de l'image telle qu'elle sera une fois dessinée, sans l'attendre
    pub fn part(&mut self, carte: &wgpu::Device, file: &wgpu::Queue, texture: &wgpu::Texture, charge: &mut Charge) -> Result<(), String> {
        if self.route.len() >= PLUS {
            return Err("trop d'images en route".into());
        }
        let tampon = self.libres.pop().unwrap_or_else(|| {
            carte.create_buffer(&wgpu::BufferDescriptor {
                label: Some("nemo-2d-retour"),
                size: self.octets() + TEMOINS as u64 * 4,
                usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
                mapped_at_creation: false,
            })
        });
        let mut ordres = carte.create_command_encoder(&Default::default());
        let vers = wgpu::TexelCopyBufferInfo { buffer: &tampon, layout: wgpu::TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(self.pas), rows_per_image: None } };
        ordres.copy_texture_to_buffer(texture.as_image_copy(), vers, self.taille);
        let (points, temoins) = charge.temoins();
        if temoins > 0 {
            ordres.copy_buffer_to_buffer(points, 0, &tampon, self.octets(), temoins as u64 * 4);
        }
        let envoi = file.submit(Some(ordres.finish()));
        let (dire, dit) = mpsc::channel();
        tampon.slice(..).map_async(wgpu::MapMode::Read, move |r| {
            let _ = dire.send(r);
        });
        self.route.push_back(EnRoute { tampon, envoi, dit, temoins });
        Ok(())
    }

    /// Attend la plus ancienne des images en route
    pub fn arrive(&mut self, carte: &wgpu::Device, charge: &mut Charge, sortie: &mut [u8]) -> Result<(), String> {
        let q = self.route.pop_front().ok_or("aucune image en route")?;
        carte.poll(wgpu::PollType::Wait { submission_index: Some(q.envoi), timeout: None }).map_err(|e| format!("attente de l'image : {e}"))?;
        q.dit.recv().map_err(|e| format!("image perdue : {e}"))?.map_err(|e| format!("image illisible : {e}"))?;
        let bien = {
            let lu = q.tampon.slice(..).get_mapped_range();
            let (lu, points) = lu.split_at(self.octets() as usize);
            if self.pas as usize == self.ligne {
                sortie.copy_from_slice(lu);
            } else {
                for (l, s) in lu.chunks_exact(self.pas as usize).zip(sortie.chunks_exact_mut(self.ligne)) {
                    s.copy_from_slice(&l[..self.ligne]);
                }
            }
            charge.verifie(&points[..q.temoins * 4])
        };
        q.tampon.unmap();
        self.libres.push(q.tampon);
        bien
    }

    /// Une image tout de suite. Refusé s'il en reste en route : l'ordre serait perdu
    pub fn rapporte(&mut self, carte: &wgpu::Device, file: &wgpu::Queue, texture: &wgpu::Texture, charge: &mut Charge, sortie: &mut [u8]) -> Result<(), String> {
        if !self.route.is_empty() {
            return Err("des images sont encore en route".into());
        }
        self.part(carte, file, texture, charge)?;
        self.arrive(carte, charge, sortie)
    }
}
