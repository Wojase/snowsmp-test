//! Pobieranie plików z weryfikacją sum i równoległością.

use crate::hash::{hash_file, same_hash, Algo, Hasher};
use anyhow::{anyhow, bail, Context, Result};
use futures_util::{stream, StreamExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Arc;
use std::time::Duration;
use tokio::io::AsyncWriteExt;

pub const USER_AGENT: &str = concat!("SnowSMP-Launcher/", env!("CARGO_PKG_VERSION"));

pub fn http_client() -> reqwest::Client {
    reqwest::Client::builder()
        .user_agent(USER_AGENT)
        .connect_timeout(Duration::from_secs(20))
        .read_timeout(Duration::from_secs(60))
        .build()
        .expect("klient HTTP")
}

/// Wywoływane po każdym ukończonym pliku: (ukończone, wszystkie).
pub type Progress = Arc<dyn Fn(u64, u64) + Send + Sync>;

#[derive(Debug, Clone)]
pub struct Job {
    pub urls: Vec<String>,
    pub dest: PathBuf,
    pub hash: Option<(Algo, String)>,
    pub size: Option<u64>,
}

impl Job {
    pub fn new(url: impl Into<String>, dest: PathBuf, hash: Option<(Algo, String)>, size: Option<u64>) -> Job {
        Job { urls: vec![url.into()], dest, hash, size }
    }

    /// Czy plik na dysku jest aktualny. `full` = liczenie sumy; inaczej wystarczy rozmiar (szybki start).
    pub fn is_satisfied(&self, full: bool) -> bool {
        let Ok(meta) = std::fs::metadata(&self.dest) else { return false };
        if !meta.is_file() {
            return false;
        }
        if let Some(size) = self.size {
            if meta.len() != size {
                return false;
            }
            if !full {
                return true;
            }
        }
        match &self.hash {
            Some((algo, expected)) => {
                hash_file(*algo, &self.dest).map(|h| same_hash(&h, expected)).unwrap_or(false)
            }
            None => true,
        }
    }
}

async fn fetch_once(client: &reqwest::Client, url: &str, job: &Job) -> Result<()> {
    let resp = client.get(url).send().await.with_context(|| format!("Brak połączenia z {}", host(url)))?;
    let status = resp.status();
    if !status.is_success() {
        bail!("Serwer {} odpowiedział kodem {}", host(url), status.as_u16());
    }
    if let Some(dir) = job.dest.parent() {
        tokio::fs::create_dir_all(dir).await?;
    }
    let mut tmp_name = job.dest.clone().into_os_string();
    tmp_name.push(".part");
    let tmp = PathBuf::from(tmp_name);
    let mut file = tokio::fs::File::create(&tmp)
        .await
        .with_context(|| format!("Nie można zapisać pliku {}", tmp.display()))?;
    let mut hasher = job.hash.as_ref().map(|(a, _)| Hasher::new(*a));
    let mut written = 0u64;
    let mut body = resp.bytes_stream();
    while let Some(chunk) = body.next().await {
        let chunk = chunk.context("Przerwane pobieranie")?;
        if let Some(h) = hasher.as_mut() {
            h.update(&chunk);
        }
        written += chunk.len() as u64;
        file.write_all(&chunk).await?;
    }
    file.flush().await?;
    drop(file);
    if let Some(size) = job.size {
        if size != written {
            let _ = tokio::fs::remove_file(&tmp).await;
            bail!("Niepełny plik (pobrano {written} z {size} bajtów)");
        }
    }
    if let (Some(h), Some((_, expected))) = (hasher, &job.hash) {
        let got = h.finish_hex();
        if !same_hash(&got, expected) {
            let _ = tokio::fs::remove_file(&tmp).await;
            bail!("Suma kontrolna się nie zgadza (plik uszkodzony lub podmieniony)");
        }
    }
    let _ = tokio::fs::remove_file(&job.dest).await;
    tokio::fs::rename(&tmp, &job.dest).await?;
    Ok(())
}

fn host(url: &str) -> &str {
    url.split("://").nth(1).and_then(|r| r.split('/').next()).unwrap_or(url)
}

/// Pobiera jeden plik (3 próby na każdy adres), o ile nie jest już aktualny.
pub async fn fetch(client: &reqwest::Client, job: &Job, full_check: bool) -> Result<()> {
    if job.is_satisfied(full_check) {
        return Ok(());
    }
    let mut last = anyhow!("brak adresu");
    for url in &job.urls {
        for attempt in 0..3 {
            match fetch_once(client, url, job).await {
                Ok(()) => return Ok(()),
                Err(e) => {
                    last = e;
                    tokio::time::sleep(Duration::from_millis(500 * (attempt + 1))).await;
                }
            }
        }
    }
    Err(last).with_context(|| format!("Nie udało się pobrać {}", file_name(&job.dest)))
}

fn file_name(p: &Path) -> String {
    p.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default()
}

/// Pobiera wiele plików równolegle. Zwraca pierwszy błąd po zakończeniu wszystkich prób.
pub async fn fetch_all(
    client: &reqwest::Client,
    jobs: Vec<Job>,
    concurrency: usize,
    full_check: bool,
    progress: Progress,
) -> Result<()> {
    let total = jobs.len() as u64;
    let done = Arc::new(AtomicU64::new(0));
    progress(0, total);
    let results: Vec<Result<()>> = stream::iter(jobs)
        .map(|job| {
            let client = client.clone();
            let done = done.clone();
            let progress = progress.clone();
            async move {
                // liczenie sum to praca CPU – poza wątkiem asynchronicznym
                let j = job.clone();
                let ok = tokio::task::spawn_blocking(move || j.is_satisfied(full_check)).await.unwrap_or(false);
                let r = if ok { Ok(()) } else { fetch(&client, &job, true).await };
                let n = done.fetch_add(1, Ordering::SeqCst) + 1;
                progress(n, total);
                r
            }
        })
        .buffer_unordered(concurrency)
        .collect()
        .await;
    let errors: Vec<_> = results.into_iter().filter_map(|r| r.err()).collect();
    if let Some(first) = errors.into_iter().next() {
        return Err(first);
    }
    Ok(())
}

pub async fn get_bytes(client: &reqwest::Client, url: &str) -> Result<Vec<u8>> {
    let resp = client.get(url).send().await.with_context(|| format!("Brak połączenia z {}", host(url)))?;
    if !resp.status().is_success() {
        bail!("Serwer {} odpowiedział kodem {}", host(url), resp.status().as_u16());
    }
    Ok(resp.bytes().await?.to_vec())
}

pub async fn get_json<T: serde::de::DeserializeOwned>(client: &reqwest::Client, url: &str) -> Result<T> {
    let bytes = get_bytes(client, url).await?;
    serde_json::from_slice(&bytes).with_context(|| format!("Niepoprawna odpowiedź JSON z {}", host(url)))
}
