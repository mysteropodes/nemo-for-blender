//! Le moteur 3D de l'aperçu, appelé par `ctypes` depuis Blender. Voir CONTRAT.md.
mod carte;
mod ciel;
mod moteur;
mod tuyaux;

use moteur::{Moteur, Place, Scene, POINT};
use std::cell::RefCell;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::slice::{from_raw_parts, from_raw_parts_mut};

thread_local!(static ERREUR: RefCell<String> = const { RefCell::new(String::new()) });

fn garde(f: impl FnOnce() -> Result<(), String>) -> i32 {
    let (code, texte) = match catch_unwind(AssertUnwindSafe(f)) {
        Ok(Ok(())) => return 0,
        Ok(Err(e)) => (1, e),
        Err(e) => (2, e.downcast_ref::<String>().cloned().or(e.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_default()),
    };
    ERREUR.with(|e| *e.borrow_mut() = texte);
    code
}

/// Un tableau venu de Python ; vide, son adresse n'est pas lue
unsafe fn lis<'a, T>(p: *const T, n: usize) -> &'a [T] {
    if n == 0 {
        &[]
    } else {
        from_raw_parts(p, n)
    }
}

unsafe fn ecris(texte: &str, sortie: *mut u8, place: u32) -> u32 {
    let n = texte.len().min(place.saturating_sub(1) as usize);
    let s = from_raw_parts_mut(sortie, n + 1);
    s[..n].copy_from_slice(&texte.as_bytes()[..n]);
    s[n] = 0;
    n as u32
}

#[no_mangle]
pub extern "C" fn nm3_ouvre(l: u32, h: u32) -> *mut Moteur {
    let mut m = std::ptr::null_mut();
    garde(|| {
        m = Box::into_raw(Box::new(Moteur::ouvre(l, h)?));
        Ok(())
    });
    m
}

/// # Safety
/// `m` vient de `nm3_ouvre`, et ne sert plus ensuite.
#[no_mangle]
pub unsafe extern "C" fn nm3_ferme(m: *mut Moteur) {
    garde(|| {
        drop(Box::from_raw(m));
        Ok(())
    });
}

/// La dernière erreur de ce fil
/// # Safety
/// `sortie` : `place` octets.
#[no_mangle]
pub unsafe extern "C" fn nm3_erreur(sortie: *mut u8, place: u32) -> u32 {
    ERREUR.with(|e| ecris(&e.borrow(), sortie, place))
}

/// # Safety
/// `sortie` : `place` octets.
#[no_mangle]
pub unsafe extern "C" fn nm3_carte(m: *mut Moteur, sortie: *mut u8, place: u32) -> u32 {
    ecris((*m).carte(), sortie, place)
}

/// # Safety
/// Les tableaux ont les tailles dites.
#[no_mangle]
pub unsafe extern "C" fn nm3_maille(m: *mut Moteur, n: u32, points: u32, p: *const u8, faces: u32, f: *const u32) -> i32 {
    garde(|| {
        (*m).maille(n, lis(p, points as usize * POINT as usize), lis(f, faces as usize));
        Ok(())
    })
}

/// # Safety
/// `p` : 4 octets par point.
#[no_mangle]
pub unsafe extern "C" fn nm3_image(m: *mut Moteur, n: u32, l: u32, h: u32, p: *const u8, vraie: u32) -> i32 {
    garde(|| (*m).image(n, l, h, lis(p, l as usize * h as usize * 4), vraie != 0))
}

/// # Safety
/// `nombres` : 64, `images` : 6.
#[no_mangle]
pub unsafe extern "C" fn nm3_matiere(m: *mut Moteur, n: u32, nombres: *const [u32; 64], images: *const [u32; 6]) -> i32 {
    garde(|| {
        (*m).matiere(n, &*nombres, &*images);
        Ok(())
    })
}

/// # Safety
/// `m` vient de `nm3_ouvre`.
#[no_mangle]
pub unsafe extern "C" fn nm3_oublie(m: *mut Moteur, n: u32) -> i32 {
    garde(|| {
        (*m).oublie(n);
        Ok(())
    })
}

/// # Safety
/// `p` : 4 nombres par point, de haut en bas ; `soleil` : 8 nombres, à remplir.
#[no_mangle]
pub unsafe extern "C" fn nm3_ciel(m: *mut Moteur, l: u32, h: u32, p: *const f32, seuil: f32, soleil: *mut [f32; 8]) -> i32 {
    garde(|| {
        (*m).ciel(l, h, lis(p, l as usize * h as usize * 4), seuil);
        *soleil = (*m).soleil();
        Ok(())
    })
}

/// # Safety
/// `combien` : d'objets, d'os, de lampes, d'ombres et de plans, dont les tableaux ont ces tailles.
#[no_mangle]
pub unsafe extern "C" fn nm3_prepare(m: *mut Moteur, vue: *const [f32; 52], combien: *const [u32; 5], places: *const Place, quoi: *const [u32; 4], os: *const f32, lampes: *const f32, ombres: *const f32, plans: *const f32) -> i32 {
    garde(|| {
        let [n, o, l, b, p] = (*combien).map(|x| x as usize);
        (*m).prepare(&Scene { vue: *vue, places: lis(places, n), quoi: lis(quoi, n), os: lis(os, o * 16), lampes: lis(lampes, l * 24), ombres: lis(ombres, b * 16), plans: lis(plans, p * 4) });
        Ok(())
    })
}

/// # Safety
/// `sortie` : 4 octets par point du morceau demandé.
#[no_mangle]
pub unsafe extern "C" fn nm3_tranche(m: *mut Moteur, rang: i32, ou: *const [u32; 4], sortie: *mut u8) -> i32 {
    garde(|| {
        let q = *ou;
        (*m).tranche(rang, q, from_raw_parts_mut(sortie, q[2] as usize * q[3] as usize * 4))
    })
}

/// # Safety
/// `sortie` : 4 octets par point du morceau demandé.
#[no_mangle]
pub unsafe extern "C" fn nm3_lumiere(m: *mut Moteur, objet: u32, trop: u32, ou: *const [u32; 4], sortie: *mut u8) -> i32 {
    garde(|| {
        let q = *ou;
        (*m).lumiere(objet, trop != 0, q, from_raw_parts_mut(sortie, q[2] as usize * q[3] as usize * 4))
    })
}
