//! Minecraft (manifest Mojanga, biblioteki, assety), NeoForge (oficjalny instalator, tryb klienta)
//! i budowanie linii poleceń gry.

use crate::download::{fetch, fetch_all, get_bytes, get_json, Job, Progress};
use crate::hash::{verify_file, Algo};
use crate::util::{hide_window, maven_path};
use anyhow::{anyhow, bail, Context, Result};
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::Arc;

const MANIFEST: &str = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json";
const NEOFORGE_MAVEN: &str = "https://maven.neoforged.net/releases/net/neoforged/neoforge";

/// Raport postępu etapu: (opis, ukończone, wszystkie).
pub type Reporter = Arc<dyn Fn(&str, u64, u64) + Send + Sync>;

fn progress_for(rep: &Reporter, label: &str) -> Progress {
    let rep = rep.clone();
    let label = label.to_string();
    Arc::new(move |d, t| rep(&label, d, t))
}

fn s<'a>(v: &'a Value, key: &str) -> &'a str {
    v.get(key).and_then(Value::as_str).unwrap_or_default()
}

// ---------- reguły (os / features) ----------

pub type Features = HashMap<String, bool>;

fn os_matches(os: &Value) -> bool {
    if let Some(name) = os.get("name").and_then(Value::as_str) {
        if name != "windows" {
            return false;
        }
    }
    if let Some(arch) = os.get("arch").and_then(Value::as_str) {
        let ours = if cfg!(target_arch = "x86") { "x86" } else { "x86_64" };
        if arch != ours {
            return false;
        }
    }
    true
}

pub fn rules_allow(rules: Option<&Value>, features: &Features) -> bool {
    let Some(rules) = rules.and_then(Value::as_array) else { return true };
    let mut allowed = false;
    for r in rules {
        let mut matches = r.get("os").map(os_matches).unwrap_or(true);
        if let Some(f) = r.get("features").and_then(Value::as_object) {
            for (k, v) in f {
                if features.get(k).copied().unwrap_or(false) != v.as_bool().unwrap_or(false) {
                    matches = false;
                }
            }
        }
        if matches {
            allowed = s(r, "action") == "allow";
        }
    }
    allowed
}

// ---------- biblioteki ----------

#[derive(Debug, Clone)]
pub struct Library {
    /// grupa:artefakt[:klasyfikator] – do usuwania duplikatów między NeoForge i vanilla
    pub key: String,
    pub path: PathBuf,
    pub url: Option<String>,
    pub sha1: Option<String>,
    pub size: Option<u64>,
}

pub fn libraries(version: &Value, libs_dir: &Path) -> Vec<Library> {
    let none = Features::new();
    let mut out = vec![];
    for lib in version.get("libraries").and_then(Value::as_array).into_iter().flatten() {
        if !rules_allow(lib.get("rules"), &none) {
            continue;
        }
        let name = s(lib, "name");
        let parts: Vec<&str> = name.split(['@']).next().unwrap_or_default().split(':').collect();
        let key = match parts.as_slice() {
            [g, a, _, c, ..] => format!("{g}:{a}:{c}"),
            [g, a, ..] => format!("{g}:{a}"),
            _ => name.to_string(),
        };
        if let Some(art) = lib.pointer("/downloads/artifact") {
            let rel = match art.get("path").and_then(Value::as_str) {
                Some(p) => p.to_string(),
                None => match maven_path(name) {
                    Some(p) => p,
                    None => continue,
                },
            };
            let url = s(art, "url");
            out.push(Library {
                key,
                path: libs_dir.join(&rel),
                url: (!url.is_empty()).then(|| url.to_string()),
                sha1: art.get("sha1").and_then(Value::as_str).map(String::from),
                size: art.get("size").and_then(Value::as_u64),
            });
        } else if let Some(rel) = maven_path(name) {
            let base = lib.get("url").and_then(Value::as_str).unwrap_or("https://libraries.minecraft.net/");
            out.push(Library {
                key,
                url: Some(format!("{}/{}", base.trim_end_matches('/'), rel)),
                path: libs_dir.join(rel),
                sha1: None,
                size: None,
            });
        }
    }
    out
}

fn lib_job(l: &Library) -> Option<Job> {
    l.url.as_ref().map(|u| {
        Job::new(u.clone(), l.path.clone(), l.sha1.clone().map(|h| (Algo::Sha1, h)), l.size)
    })
}

// ---------- vanilla ----------

pub async fn install_vanilla(
    client: &reqwest::Client,
    mc_dir: &Path,
    version: &str,
    repair: bool,
    rep: &Reporter,
) -> Result<Value> {
    rep(&format!("Minecraft {version}: lista wersji"), 0, 1);
    let vdir = mc_dir.join("versions").join(version);
    let json_path = vdir.join(format!("{version}.json"));
    match get_json::<Value>(client, MANIFEST).await {
        Ok(manifest) => {
            let entry = manifest["versions"]
                .as_array()
                .and_then(|v| v.iter().find(|e| s(e, "id") == version))
                .ok_or_else(|| anyhow!("Mojang nie zna wersji Minecrafta {version}"))?;
            let job = Job::new(s(entry, "url"), json_path.clone(), Some((Algo::Sha1, s(entry, "sha1").into())), None);
            fetch(client, &job, true).await?;
        }
        Err(e) if json_path.is_file() => {
            eprintln!("manifest niedostępny, używam lokalnego pliku: {e:#}");
        }
        Err(e) => return Err(e).context("Nie udało się pobrać listy wersji Minecrafta"),
    }
    let vjson: Value = serde_json::from_slice(&std::fs::read(&json_path)?)
        .context("Plik wersji Minecrafta jest uszkodzony – użyj „Napraw instalację”")?;

    // klient, biblioteki, indeks assetów, konfiguracja logów
    let mut jobs = vec![];
    let c = &vjson["downloads"]["client"];
    jobs.push(Job::new(
        s(c, "url"),
        vdir.join(format!("{version}.jar")),
        Some((Algo::Sha1, s(c, "sha1").into())),
        c["size"].as_u64(),
    ));
    jobs.extend(libraries(&vjson, &mc_dir.join("libraries")).iter().filter_map(lib_job));
    let ai = &vjson["assetIndex"];
    let index_path = mc_dir.join("assets").join("indexes").join(format!("{}.json", s(ai, "id")));
    jobs.push(Job::new(s(ai, "url"), index_path.clone(), Some((Algo::Sha1, s(ai, "sha1").into())), ai["size"].as_u64()));
    if let Some(lc) = vjson.pointer("/logging/client/file") {
        jobs.push(Job::new(
            s(lc, "url"),
            mc_dir.join("assets").join("log_configs").join(s(lc, "id")),
            Some((Algo::Sha1, s(lc, "sha1").into())),
            lc["size"].as_u64(),
        ));
    }
    fetch_all(client, jobs, 8, repair, progress_for(rep, "Minecraft: gra i biblioteki"))
        .await
        .context("Pobieranie plików Minecrafta nie powiodło się")?;

    // assety
    let index: Value = serde_json::from_slice(&std::fs::read(&index_path)?)?;
    let objects_dir = mc_dir.join("assets").join("objects");
    let mut seen = HashSet::new();
    let jobs: Vec<Job> = index["objects"]
        .as_object()
        .into_iter()
        .flatten()
        .filter_map(|(_, o)| {
            let h = s(o, "hash").to_string();
            if h.len() < 2 || !seen.insert(h.clone()) {
                return None;
            }
            let url = format!("https://resources.download.minecraft.net/{}/{}", &h[..2], h);
            Some(Job::new(url, objects_dir.join(&h[..2]).join(&h), Some((Algo::Sha1, h)), o["size"].as_u64()))
        })
        .collect();
    fetch_all(client, jobs, 24, repair, progress_for(rep, "Assety (dźwięki, języki, tekstury)"))
        .await
        .context("Pobieranie assetów nie powiodło się")?;
    Ok(vjson)
}

// ---------- NeoForge ----------

pub fn neoforge_id(nf: &str) -> String {
    format!("neoforge-{nf}")
}

fn neoforge_json_path(mc_dir: &Path, nf: &str) -> PathBuf {
    let id = neoforge_id(nf);
    mc_dir.join("versions").join(&id).join(format!("{id}.json"))
}

fn neoforge_ok(mc_dir: &Path, nf: &str, full: bool) -> Option<Value> {
    let v: Value = serde_json::from_slice(&std::fs::read(neoforge_json_path(mc_dir, nf)).ok()?).ok()?;
    let libs = libraries(&v, &mc_dir.join("libraries"));
    let all_ok = libs.iter().all(|l| match (&l.sha1, full) {
        (Some(h), true) => verify_file(&l.path, Algo::Sha1, h).unwrap_or(false),
        _ => l.path.is_file(),
    });
    all_ok.then_some(v)
}

pub async fn install_neoforge(
    client: &reqwest::Client,
    mc_dir: &Path,
    java: &Path,
    tmp: &Path,
    nf: &str,
    repair: bool,
    rep: &Reporter,
) -> Result<Value> {
    rep(&format!("NeoForge {nf}: sprawdzanie"), 0, 1);
    let (dir, nfc) = (mc_dir.to_path_buf(), nf.to_string());
    let existing = tokio::task::spawn_blocking(move || neoforge_ok(&dir, &nfc, repair)).await?;
    if let Some(v) = existing {
        rep(&format!("NeoForge {nf}: gotowe"), 1, 1);
        return Ok(v);
    }

    rep(&format!("NeoForge {nf}: pobieranie instalatora"), 0, 1);
    let url = format!("{NEOFORGE_MAVEN}/{nf}/neoforge-{nf}-installer.jar");
    let sha = String::from_utf8_lossy(&get_bytes(client, &format!("{url}.sha512")).await?)
        .split_whitespace()
        .next()
        .unwrap_or_default()
        .to_string();
    let installer = tmp.join(format!("neoforge-{nf}-installer.jar"));
    fetch(client, &Job::new(url, installer.clone(), Some((Algo::Sha512, sha)), None), true)
        .await
        .context("Nie udało się pobrać instalatora NeoForge")?;

    // instalator wymaga pliku launcher_profiles.json w katalogu gry
    let profiles = mc_dir.join("launcher_profiles.json");
    if !profiles.is_file() {
        std::fs::write(&profiles, r#"{"profiles":{},"selectedProfile":null}"#)?;
    }
    let _ = std::fs::remove_file(neoforge_json_path(mc_dir, nf));

    rep(&format!("NeoForge {nf}: instalacja (może potrwać kilka minut)"), 0, 1);
    let mut cmd = tokio::process::Command::new(java);
    cmd.arg("-jar").arg(&installer).arg("--installClient").arg(mc_dir).current_dir(tmp);
    hide_window(&mut cmd);
    let out = cmd.output().await.context("Nie udało się uruchomić instalatora NeoForge")?;
    let log = format!("{}{}", String::from_utf8_lossy(&out.stdout), String::from_utf8_lossy(&out.stderr));
    let _ = std::fs::write(tmp.join("neoforge-installer.log"), &log);
    if !out.status.success() || !neoforge_json_path(mc_dir, nf).is_file() {
        let tail: Vec<&str> = log.lines().rev().take(8).collect::<Vec<_>>().into_iter().rev().collect();
        bail!("Instalator NeoForge zakończył się błędem:\n{}", tail.join("\n"));
    }
    let v: Value = serde_json::from_slice(&std::fs::read(neoforge_json_path(mc_dir, nf))?)?;
    let jobs: Vec<Job> = libraries(&v, &mc_dir.join("libraries")).iter().filter_map(lib_job).collect();
    fetch_all(client, jobs, 8, true, progress_for(rep, "NeoForge: biblioteki")).await?;
    let _ = std::fs::remove_file(&installer);
    rep(&format!("NeoForge {nf}: gotowe"), 1, 1);
    Ok(v)
}

// ---------- uruchomienie ----------

pub struct LaunchParams {
    pub mc_dir: PathBuf,
    pub game_dir: PathBuf,
    pub ram_mb: u32,
    pub username: String,
    pub uuid: String,
    pub access_token: String,
    pub client_id: String,
    pub server: Option<String>,
}

fn substitute(arg: &str, vars: &HashMap<&str, String>) -> String {
    let mut out = arg.to_string();
    for (k, v) in vars {
        out = out.replace(&format!("${{{k}}}"), v);
    }
    out
}

fn collect_args(list: Option<&Value>, features: &Features, vars: &HashMap<&str, String>, out: &mut Vec<String>) {
    for a in list.and_then(Value::as_array).into_iter().flatten() {
        match a {
            Value::String(s) => out.push(substitute(s, vars)),
            Value::Object(_) => {
                if !rules_allow(a.get("rules"), features) {
                    continue;
                }
                match a.get("value") {
                    Some(Value::String(s)) => out.push(substitute(s, vars)),
                    Some(Value::Array(vs)) => {
                        out.extend(vs.iter().filter_map(Value::as_str).map(|s| substitute(s, vars)))
                    }
                    _ => {}
                }
            }
            _ => {}
        }
    }
}

/// Zwraca listę argumentów dla java.exe (bez samej ścieżki do Javy).
pub fn build_args(vanilla: &Value, neo: &Value, p: &LaunchParams) -> Result<Vec<String>> {
    let libs_dir = p.mc_dir.join("libraries");
    let vid = s(vanilla, "id");
    let mut seen = HashSet::new();
    let mut cp: Vec<PathBuf> = vec![];
    for l in libraries(neo, &libs_dir).into_iter().chain(libraries(vanilla, &libs_dir)) {
        if seen.insert(l.key.clone()) {
            cp.push(l.path);
        }
    }
    cp.push(p.mc_dir.join("versions").join(vid).join(format!("{vid}.jar")));
    if let Some(missing) = cp.iter().find(|f| !f.is_file()) {
        bail!("Brakuje pliku {} – użyj „Napraw instalację”", missing.display());
    }
    let natives = p.mc_dir.join("versions").join(vid).join("natives");
    std::fs::create_dir_all(&natives)?;

    let sep = ";";
    let mut vars: HashMap<&str, String> = HashMap::new();
    vars.insert("auth_player_name", p.username.clone());
    vars.insert("version_name", s(neo, "id").to_string());
    vars.insert("game_directory", p.game_dir.display().to_string());
    vars.insert("assets_root", p.mc_dir.join("assets").display().to_string());
    vars.insert("assets_index_name", s(&vanilla["assetIndex"], "id").to_string());
    vars.insert("auth_uuid", p.uuid.clone());
    vars.insert("auth_access_token", p.access_token.clone());
    vars.insert("clientid", p.client_id.clone());
    vars.insert("auth_xuid", "0".into());
    vars.insert("user_type", "msa".into());
    vars.insert("version_type", "release".into());
    vars.insert("natives_directory", natives.display().to_string());
    vars.insert("launcher_name", "SnowSMP".into());
    vars.insert("launcher_version", env!("CARGO_PKG_VERSION").into());
    vars.insert("classpath", cp.iter().map(|p| p.display().to_string()).collect::<Vec<_>>().join(sep));
    vars.insert("classpath_separator", sep.into());
    vars.insert("library_directory", libs_dir.display().to_string());
    vars.insert("quickPlayMultiplayer", p.server.clone().unwrap_or_default());

    let mut features = Features::new();
    features.insert("is_quick_play_multiplayer".into(), p.server.is_some());

    let mut args = vec![format!("-Xmx{}M", p.ram_mb), format!("-Xms{}M", (p.ram_mb / 2).max(512))];
    collect_args(vanilla.pointer("/arguments/jvm"), &features, &vars, &mut args);
    collect_args(neo.pointer("/arguments/jvm"), &features, &vars, &mut args);
    if let Some(lc) = vanilla.pointer("/logging/client") {
        let file = p.mc_dir.join("assets").join("log_configs").join(s(&lc["file"], "id"));
        if file.is_file() {
            let mut v = HashMap::new();
            v.insert("path", file.display().to_string());
            args.push(substitute(s(lc, "argument"), &v));
        }
    }
    let main = s(neo, "mainClass");
    if main.is_empty() {
        bail!("Plik wersji NeoForge nie podaje klasy startowej");
    }
    args.push(main.to_string());
    collect_args(vanilla.pointer("/arguments/game"), &features, &vars, &mut args);
    collect_args(neo.pointer("/arguments/game"), &features, &vars, &mut args);
    Ok(args)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn reguly_os_i_features() {
        let none = Features::new();
        assert!(rules_allow(None, &none));
        assert!(rules_allow(Some(&json!([{"action":"allow","os":{"name":"windows"}}])), &none));
        assert!(!rules_allow(Some(&json!([{"action":"allow","os":{"name":"osx"}}])), &none));
        assert!(!rules_allow(Some(&json!([{"action":"allow","os":{"arch":"x86"}}])), &none));
        assert!(!rules_allow(Some(&json!([{"action":"allow"},{"action":"disallow","os":{"name":"windows"}}])), &none));
        let qp = json!([{"action":"allow","features":{"is_quick_play_multiplayer":true}}]);
        assert!(!rules_allow(Some(&qp), &none));
        let mut f = Features::new();
        f.insert("is_quick_play_multiplayer".into(), true);
        assert!(rules_allow(Some(&qp), &f));
    }

    #[test]
    fn argumenty_z_podstawieniem() {
        let mut vars = HashMap::new();
        vars.insert("quickPlayMultiplayer", "mc.example.pl".to_string());
        vars.insert("auth_player_name", "Steve".to_string());
        let mut f = Features::new();
        f.insert("is_quick_play_multiplayer".into(), true);
        let list = json!(["--username", "${auth_player_name}",
            {"rules":[{"action":"allow","features":{"is_demo_user":true}}],"value":"--demo"},
            {"rules":[{"action":"allow","features":{"is_quick_play_multiplayer":true}}],"value":["--quickPlayMultiplayer","${quickPlayMultiplayer}"]}]);
        let mut out = vec![];
        collect_args(Some(&list), &f, &vars, &mut out);
        assert_eq!(out, ["--username", "Steve", "--quickPlayMultiplayer", "mc.example.pl"]);
    }

    #[test]
    fn biblioteki_z_regulami_i_kluczami() {
        let v = json!({"libraries":[
            {"name":"org.lwjgl:lwjgl:3.3.3","downloads":{"artifact":{"path":"org/lwjgl/lwjgl/3.3.3/lwjgl-3.3.3.jar","url":"https://x/l.jar","sha1":"a","size":1}}},
            {"name":"org.lwjgl:lwjgl:3.3.3:natives-windows","downloads":{"artifact":{"path":"p.jar","url":"https://x/n.jar"}},"rules":[{"action":"allow","os":{"name":"windows"}}]},
            {"name":"ca.weblite:java-objc-bridge:1.1","downloads":{"artifact":{"path":"o.jar","url":"https://x/o.jar"}},"rules":[{"action":"allow","os":{"name":"osx"}}]},
            {"name":"net.neoforged:neoforge:21.1.1:client","downloads":{"artifact":{"path":"nf.jar","url":""}}}
        ]});
        let libs = libraries(&v, Path::new("L"));
        let keys: Vec<_> = libs.iter().map(|l| l.key.as_str()).collect();
        assert_eq!(keys, ["org.lwjgl:lwjgl", "org.lwjgl:lwjgl:natives-windows", "net.neoforged:neoforge:client"]);
        assert!(libs[2].url.is_none());
    }
}
