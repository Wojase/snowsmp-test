//! Java 21 (Eclipse Temurin JRE) w katalogu launchera.

use crate::download::{fetch, get_json, Job};
use crate::hash::Algo;
use anyhow::{bail, Context, Result};
use serde::Deserialize;
use std::io::Cursor;
use std::path::{Path, PathBuf};

const ADOPTIUM: &str = "https://api.adoptium.net/v3/assets/latest/21/hotspot?architecture=x64&image_type=jre&os=windows&vendor=eclipse";

#[derive(Deserialize)]
struct Asset {
    binary: Binary,
    release_name: String,
}
#[derive(Deserialize)]
struct Binary {
    package: Package,
}
#[derive(Deserialize)]
struct Package {
    link: String,
    checksum: String,
    size: u64,
}

pub fn java_exe(java_dir: &Path) -> PathBuf {
    java_dir.join("bin").join("java.exe")
}

fn marker(java_dir: &Path) -> PathBuf {
    java_dir.join(".snowsmp-release")
}

pub fn is_installed(java_dir: &Path) -> bool {
    java_exe(java_dir).is_file() && marker(java_dir).is_file()
}

/// Sprawdza, czy Java się uruchamia (używane przy naprawie).
pub async fn works(java_dir: &Path) -> bool {
    let mut cmd = tokio::process::Command::new(java_exe(java_dir));
    cmd.arg("-version");
    crate::util::hide_window(&mut cmd);
    matches!(cmd.output().await, Ok(o) if o.status.success())
}

pub async fn ensure(client: &reqwest::Client, java_dir: &Path, tmp: &Path, repair: bool) -> Result<PathBuf> {
    if is_installed(java_dir) && (!repair || works(java_dir).await) {
        return Ok(java_exe(java_dir));
    }
    let assets: Vec<Asset> = get_json(client, ADOPTIUM).await.context("Nie udało się sprawdzić najnowszej Javy 21 (Adoptium)")?;
    let Some(asset) = assets.into_iter().next() else {
        bail!("Adoptium nie zwróciło żadnej Javy 21 dla Windows x64");
    };
    let zip_path = tmp.join("temurin-21-jre.zip");
    let job = Job::new(
        asset.binary.package.link.clone(),
        zip_path.clone(),
        Some((Algo::Sha256, asset.binary.package.checksum.clone())),
        Some(asset.binary.package.size),
    );
    fetch(client, &job, true).await.context("Pobieranie Javy 21 nie powiodło się")?;

    let dir = java_dir.to_path_buf();
    let zp = zip_path.clone();
    let release = asset.release_name.clone();
    tokio::task::spawn_blocking(move || -> Result<()> {
        if dir.exists() {
            std::fs::remove_dir_all(&dir).context("Nie można usunąć starej Javy (czy gra jest uruchomiona?)")?;
        }
        let data = std::fs::read(&zp)?;
        extract_strip_top(&data, &dir)?;
        std::fs::write(marker(&dir), release)?;
        Ok(())
    })
    .await??;
    let _ = std::fs::remove_file(&zip_path);
    if !java_exe(java_dir).is_file() {
        bail!("Po rozpakowaniu brakuje java.exe");
    }
    Ok(java_exe(java_dir))
}

/// Rozpakowuje zip, pomijając pierwszy katalog (np. "jdk-21.0.5+11-jre/").
pub fn extract_strip_top(data: &[u8], dest: &Path) -> Result<()> {
    let mut zip = zip::ZipArchive::new(Cursor::new(data)).context("Archiwum Javy jest uszkodzone")?;
    for i in 0..zip.len() {
        let mut entry = zip.by_index(i)?;
        let Some(path) = entry.enclosed_name() else { continue };
        let rel: PathBuf = path.components().skip(1).collect();
        if rel.as_os_str().is_empty() {
            continue;
        }
        let out = dest.join(rel);
        if entry.is_dir() {
            std::fs::create_dir_all(&out)?;
        } else {
            if let Some(p) = out.parent() {
                std::fs::create_dir_all(p)?;
            }
            let mut f = std::fs::File::create(&out)?;
            std::io::copy(&mut entry, &mut f)?;
        }
    }
    Ok(())
}
