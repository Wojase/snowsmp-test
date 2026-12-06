//! Paczka SnowSMP: wybór aktywnej wersji, aktualizacje, synchronizacja modów i overrides, shadery.

use crate::config::Paths;
use crate::download::{fetch, fetch_all, get_bytes, get_json, Job, Progress};
use crate::hash::Algo;
use crate::mrpack::{compare_versions, parse_index, read_pack, Pack};
use anyhow::{bail, Context, Result};
use serde::Serialize;
use serde_json::Value;
use std::cmp::Ordering;
use std::collections::BTreeSet;
use std::io::{Cursor, Write};
use std::path::Path;

pub struct ActivePack {
    pub pack: Pack,
    pub bytes: Vec<u8>,
}

/// Wybiera nowszą z: paczki wbudowanej w launcher i pobranej aktualizacji.
pub fn active_pack(bundled: Option<&Path>, paths: &Paths) -> Result<ActivePack> {
    let mut best: Option<ActivePack> = None;
    for p in [paths.pack_file().as_path()].into_iter().chain(bundled) {
        let Ok(bytes) = std::fs::read(p) else { continue };
        let pack = match read_pack(&bytes) {
            Ok(pack) => pack,
            Err(e) => {
                eprintln!("pomijam uszkodzoną paczkę {}: {e:#}", p.display());
                continue;
            }
        };
        let newer = best
            .as_ref()
            .map(|b| compare_versions(&pack.index.version_id, &b.pack.index.version_id) == Ordering::Greater)
            .unwrap_or(true);
        if newer {
            best = Some(ActivePack { pack, bytes });
        }
    }
    best.context("Brak paczki SnowSMP – launcher jest uszkodzony, pobierz go ponownie")
}

#[derive(Serialize, Debug)]
#[serde(rename_all = "camelCase")]
pub struct UpdateInfo {
    pub current: String,
    pub remote: Option<String>,
    pub updated: bool,
}

/// Pobiera najnowszą paczkę z adresu z konfiguracji (plik .mrpack albo sam modrinth.index.json).
pub async fn check_update(http: &reqwest::Client, url: &str, paths: &Paths, current: &ActivePack) -> Result<UpdateInfo> {
    let cur = current.pack.index.version_id.clone();
    if url.trim().is_empty() {
        return Ok(UpdateInfo { current: cur, remote: None, updated: false });
    }
    let bytes = get_bytes(http, url).await.context("Nie udało się sprawdzić aktualizacji paczki")?;
    let new_bytes = if bytes.starts_with(b"PK") {
        read_pack(&bytes)?;
        bytes
    } else {
        // sam indeks: dokładamy overrides z obecnej paczki
        let json = String::from_utf8_lossy(&bytes).to_string();
        parse_index(&json)?;
        rebuild_with_index(&current.pack, &json)?
    };
    let remote = read_pack(&new_bytes)?;
    let rv = remote.index.version_id.clone();
    let updated = compare_versions(&rv, &cur) == Ordering::Greater;
    if updated {
        let dest = paths.pack_file();
        std::fs::create_dir_all(dest.parent().unwrap())?;
        std::fs::write(&dest, &new_bytes).context("Nie udało się zapisać nowej wersji paczki")?;
    }
    Ok(UpdateInfo { current: cur, remote: Some(rv), updated })
}

fn rebuild_with_index(pack: &Pack, json: &str) -> Result<Vec<u8>> {
    let mut buf = Cursor::new(Vec::new());
    {
        let mut z = zip::ZipWriter::new(&mut buf);
        let o = zip::write::SimpleFileOptions::default();
        z.start_file("modrinth.index.json", o)?;
        z.write_all(json.as_bytes())?;
        for (rel, data) in &pack.overrides {
            z.start_file(format!("overrides/{rel}"), o)?;
            z.write_all(data)?;
        }
        z.finish()?;
    }
    Ok(buf.into_inner())
}

const MANAGED: &str = ".snowsmp/managed.json";

/// Pobiera mody (tylko env.client != "unsupported") i rozpakowuje overrides do instancji.
pub async fn sync(http: &reqwest::Client, pack: &Pack, instance: &Path, repair: bool, progress: Progress) -> Result<()> {
    let files = pack.client_files();
    let jobs: Vec<Job> = files
        .iter()
        .map(|f| Job {
            urls: f.downloads.clone(),
            dest: instance.join(&f.path),
            hash: Some((Algo::Sha512, f.sha512().to_string())),
            size: f.file_size,
        })
        .collect();
    // mody zawsze sprawdzamy po SHA-512 (jest ich mało, a podmiana byłaby groźna)
    let _ = repair;
    fetch_all(http, jobs, 8, true, progress).await.context("Pobieranie modów nie powiodło się")?;

    let mut current: BTreeSet<String> = files.iter().map(|f| f.path.clone()).collect();
    for (rel, data) in &pack.overrides {
        let dest = instance.join(rel);
        // mody z paczki zawsze nadpisujemy; konfiguracje tylko gdy ich brak (nie kasujemy ustawień gracza)
        let force = rel.starts_with("mods/");
        if force || !dest.exists() {
            if std::fs::read(&dest).ok().as_deref() != Some(data.as_slice()) {
                std::fs::create_dir_all(dest.parent().unwrap())?;
                std::fs::write(&dest, data).with_context(|| format!("Nie można zapisać {rel}"))?;
            }
        }
        if force {
            current.insert(rel.clone());
        }
    }

    // usuń pliki, które były w poprzedniej wersji paczki, a zniknęły z obecnej
    let managed_path = instance.join(MANAGED);
    let previous: BTreeSet<String> = std::fs::read(&managed_path)
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default();
    for old in previous.difference(&current) {
        if crate::mrpack::is_safe_relative_path(old) {
            let _ = std::fs::remove_file(instance.join(old));
        }
    }
    std::fs::create_dir_all(managed_path.parent().unwrap())?;
    std::fs::write(&managed_path, serde_json::to_vec_pretty(&current)?)?;
    Ok(())
}

// ---------- shadery ----------

/// Pobiera shader pack z Modrinth (wersja dla Iris i MC z paczki) z kontrolą SHA-512. Zwraca nazwę pliku.
pub async fn install_shader(http: &reqwest::Client, project: &str, mc: &str, instance: &Path) -> Result<String> {
    if project.trim().is_empty() {
        bail!("W konfiguracji nie wskazano shader packa (shaderPackProject)");
    }
    let url = format!(
        "https://api.modrinth.com/v2/project/{project}/version?game_versions=%5B%22{mc}%22%5D&loaders=%5B%22iris%22%5D"
    );
    let versions: Vec<Value> = get_json(http, &url).await.context("Nie udało się znaleźć shader packa na Modrinth")?;
    let v = versions
        .iter()
        .find(|v| v["version_type"] == "release")
        .or(versions.first())
        .context("Brak wersji shader packa dla tej wersji Minecrafta")?;
    let files = v["files"].as_array().context("Brak plików shader packa")?;
    let f = files.iter().find(|f| f["primary"] == true).or(files.first()).context("Brak plików shader packa")?;
    let name = f["filename"].as_str().unwrap_or("shader.zip").to_string();
    if !crate::mrpack::is_safe_relative_path(&name) || name.contains('/') {
        bail!("Niepoprawna nazwa pliku shader packa");
    }
    let job = Job::new(
        f["url"].as_str().unwrap_or_default(),
        instance.join("shaderpacks").join(&name),
        Some((Algo::Sha512, f["hashes"]["sha512"].as_str().unwrap_or_default().to_string())),
        f["size"].as_u64(),
    );
    fetch(http, &job, true).await.context("Pobieranie shader packa nie powiodło się")?;
    Ok(name)
}

/// Ustawia shader pack w konfiguracji Iris (config/iris.properties).
pub fn set_iris(instance: &Path, shader: Option<&str>, enabled: bool) -> Result<()> {
    let path = instance.join("config").join("iris.properties");
    let text = std::fs::read_to_string(&path).unwrap_or_default();
    let mut lines: Vec<String> = text
        .lines()
        .filter(|l| !l.starts_with("enableShaders=") && !(shader.is_some() && l.starts_with("shaderPack=")))
        .map(String::from)
        .collect();
    lines.push(format!("enableShaders={enabled}"));
    if let Some(s) = shader {
        lines.push(format!("shaderPack={s}"));
    }
    std::fs::create_dir_all(path.parent().unwrap())?;
    std::fs::write(&path, lines.join("\n") + "\n").context("Nie udało się zapisać ustawień Iris")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn iris_properties() {
        let d = tempfile::tempdir().unwrap();
        std::fs::create_dir_all(d.path().join("config")).unwrap();
        std::fs::write(d.path().join("config/iris.properties"), "maxShadowRenderDistance=32\nenableShaders=false\n").unwrap();
        set_iris(d.path(), Some("Complementary.zip"), true).unwrap();
        let t = std::fs::read_to_string(d.path().join("config/iris.properties")).unwrap();
        assert!(t.contains("maxShadowRenderDistance=32"));
        assert!(t.contains("enableShaders=true"));
        assert!(t.contains("shaderPack=Complementary.zip"));
        assert_eq!(t.matches("enableShaders").count(), 1);
        set_iris(d.path(), None, false).unwrap();
        let t = std::fs::read_to_string(d.path().join("config/iris.properties")).unwrap();
        assert!(t.contains("enableShaders=false") && t.contains("shaderPack=Complementary.zip"));
    }
}
