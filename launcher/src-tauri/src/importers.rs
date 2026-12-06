//! Tryby A i B: przekazanie paczki do Dawn albo Lunar Client.
//!
//! Sprawdzone (grudzień 2026):
//! - Dawn (dawniej Feather) importuje .mrpack przez „Import” na stronie Profiles albo przeciągnięcie pliku na okno.
//!   Z linii poleceń przyjmuje tylko linki `dawn://share/…` (kody udostępniania z serwerów Dawn), więc pliku
//!   nie da się mu przekazać automatycznie. Profile trzyma w swojej bazie SQLite – nie piszemy do niej.
//! - Lunar Client importuje .mrpack z NeoForge (loader „NeoForge – Minecraft 1.20 i 1.21”) przez zakładkę
//!   Modpacks → Import albo przeciągnięcie pliku. Z linii poleceń przyjmuje tylko .lcpack i .dawnpack.
//! W obu przypadkach zapisujemy .mrpack, uruchamiamy launcher i pokazujemy plik w Eksploratorze.

use anyhow::{Context, Result};
use serde::Serialize;
use std::path::{Path, PathBuf};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ImportResult {
    pub file: String,
    pub launcher_found: bool,
    pub launcher_started: bool,
}

#[derive(Clone, Copy)]
pub enum Target {
    Dawn,
    Lunar,
}

fn local_appdata() -> PathBuf {
    std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_default()
}

/// Odczytuje ścieżkę programu z rejestracji protokołu URL (HKCU\Software\Classes\<proto>\shell\open\command).
fn exe_from_protocol(proto: &str) -> Option<PathBuf> {
    let key = format!(r"HKCU\Software\Classes\{proto}\shell\open\command");
    let mut cmd = std::process::Command::new("reg");
    cmd.args(["query", &key, "/ve"]);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000);
    }
    let out = cmd.output().ok()?;
    let text = String::from_utf8_lossy(&out.stdout);
    let line = text.lines().find(|l| l.contains("REG_SZ"))?;
    let value = line.split("REG_SZ").nth(1)?.trim();
    let exe = match value.strip_prefix('"') {
        Some(rest) => rest.split('"').next()?,
        None => value.split(".exe").next().map(|s| &value[..s.len() + 4])?,
    };
    let p = PathBuf::from(exe);
    p.is_file().then_some(p)
}

pub fn find_exe(t: Target) -> Option<PathBuf> {
    let (proto, guess) = match t {
        Target::Dawn => ("dawn", local_appdata().join("Dawn").join("Dawn (Feather)").join("Dawn (Feather).exe")),
        Target::Lunar => ("lunarclient", local_appdata().join("Programs").join("Lunar Client").join("Lunar Client.exe")),
    };
    exe_from_protocol(proto).or_else(|| guess.is_file().then_some(guess))
}

fn downloads_dir() -> PathBuf {
    std::env::var_os("USERPROFILE")
        .map(|h| PathBuf::from(h).join("Downloads"))
        .filter(|p| p.is_dir())
        .unwrap_or_else(std::env::temp_dir)
}

pub fn reveal(path: &Path) {
    let _ = std::process::Command::new("explorer").arg(format!("/select,{}", path.display())).spawn();
}

pub fn export_and_open(t: Target, pack_bytes: &[u8], version: &str) -> Result<ImportResult> {
    let file = downloads_dir().join(format!("SnowSMP-{version}.mrpack"));
    std::fs::write(&file, pack_bytes)
        .with_context(|| format!("Nie udało się zapisać paczki do {}", file.display()))?;
    let exe = find_exe(t);
    let started = exe
        .as_ref()
        .map(|e| std::process::Command::new(e).current_dir(e.parent().unwrap_or(Path::new("."))).spawn().is_ok())
        .unwrap_or(false);
    reveal(&file);
    Ok(ImportResult { file: file.display().to_string(), launcher_found: exe.is_some(), launcher_started: started })
}
