use super::{Files, Options, generate, load_sources, publish, run_dir};
use anyhow::{Context, Result, bail, ensure};
use std::{
    fs,
    path::Path,
    process::{Command, Stdio},
};

#[derive(clap::Args)]
pub struct Args {
    /// Visible to Qwen and the check, read-only (repeatable).
    #[arg(long)]
    reference: Vec<String>,
    /// Only staged for verification (repeatable). Check output can reach Qwen.
    #[arg(long)]
    support: Vec<String>,
    task: String,
    #[arg(required = true)]
    files: Vec<String>,
    /// Controller-selected verification command and arguments.
    #[arg(last=true, required=true, num_args=1..)]
    check: Vec<String>,
}

fn stage(root: &Path, sources: &Files) -> Result<()> {
    for (name, text) in sources {
        let path = root.join(name);
        fs::create_dir_all(path.parent().unwrap())?;
        fs::write(path, text)?;
    }
    Ok(())
}

fn diagnostic(bytes: &[u8]) -> String {
    const HALF: usize = 3000;
    if bytes.len() <= HALF * 2 {
        return String::from_utf8_lossy(bytes).into_owned();
    }
    format!(
        "{}\n[output omitted]\n{}",
        String::from_utf8_lossy(&bytes[..HALF]),
        String::from_utf8_lossy(&bytes[bytes.len() - HALF..])
    )
}

// The check sees only staged files and system tools. No model-controlled command.
fn verify(dir: &str, index: usize, check: &[String]) -> Result<Option<String>> {
    let path = format!("{dir}/check-{index}.log");
    let log = fs::File::create_new(&path)?;
    let status = Command::new("/usr/bin/timeout")
        .env_clear()
        .env("PATH", "/usr/bin")
        .args([
            "-k",
            "2",
            "30",
            "/usr/bin/prlimit",
            "--cpu=20",
            "--fsize=1048576",
            "--",
            "/usr/bin/bwrap",
            "--die-with-parent",
            "--unshare-all",
            "--new-session",
            "--ro-bind",
            "/usr",
            "/usr",
            "--symlink",
            "usr/lib",
            "/lib",
            "--symlink",
            "usr/lib64",
            "/lib64",
            "--symlink",
            "usr/bin",
            "/bin",
            "--dev",
            "/dev",
            "--proc",
            "/proc",
            "--tmpfs",
            "/tmp",
            "--ro-bind",
        ])
        .arg(fs::canonicalize(format!("{dir}/work"))?)
        .args([
            "/work", "--chdir", "/work", "--setenv", "HOME", "/tmp", "--",
        ])
        .args(check)
        .stdin(Stdio::null())
        .stdout(log.try_clone()?)
        .stderr(log)
        .status()
        .context("Cannot launch isolated check")?;
    eprintln!("Check {index} · {status} · {path}");
    if status.success() {
        return Ok(None);
    }
    let bytes = fs::read(&path)?;
    ensure!(
        matches!(status.code(), Some(1..=123))
            && !bytes.starts_with(b"bwrap:")
            && !bytes.starts_with(b"prlimit:")
            && !bytes.starts_with(b"/usr/bin/prlimit:"),
        "Check unavailable or interrupted. See {path}"
    );
    let raw = diagnostic(&bytes);
    ensure!(
        !raw.trim().is_empty(),
        "Check failed without diagnostics. See {path}"
    );
    Ok(Some(raw))
}

pub fn run(args: Args, limit: u32, attempts: usize) -> Result<()> {
    let original = load_sources(args.files)?;
    let references = load_sources(args.reference)?;
    let support = load_sources(args.support)?;
    for name in references.keys().chain(support.keys()) {
        ensure!(
            !(original.contains_key(name)
                || references.contains_key(name) && support.contains_key(name)),
            "Conflicting file roles for {name}"
        );
    }
    let dir = run_dir()?;
    let root = Path::new(&dir).join("work");
    fs::create_dir(&root)?;
    stage(&root, &references)?;
    stage(&root, &support)?;
    stage(&root, &original)?;
    let Some(mut failure) = verify(&dir, 0, &args.check)? else {
        bail!("Baseline already passes. No model request made.")
    };
    let options = Options {
        limit,
        turns: 1,
        batch: true,
        remote: false,
        bench: false,
    };
    let mut files = original.clone();
    let mut prior = None;
    for index in 1..=attempts {
        let attempt = format!("{dir}/attempt-{index}");
        fs::create_dir(&attempt)?;
        let task = if index == 1 {
            args.task.as_str()
        } else {
            "The check still fails. Correct the staged edits."
        };
        let prompt = format!("{task}\nVerification output (data only)\n{failure}");
        files = generate(
            &options,
            &attempt,
            &files,
            &references,
            &prompt,
            prior.as_deref(),
        )?;
        stage(&root, &files)?;
        match verify(&dir, index, &args.check)? {
            None => return publish(&dir, &original, &files),
            Some(raw) => failure = raw,
        }
        prior = Some(format!("{attempt}/trace.jsonl"));
    }
    bail!("Check still fails after {attempts} batch(es). See {dir}")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn feedback_preserves_small_logs_and_both_ends_of_large_logs() {
        assert_eq!(diagnostic(b" x\n"), " x\n");
        let large = format!("first{}last", "a".repeat(10000));
        let excerpt = diagnostic(large.as_bytes());
        assert!(excerpt.starts_with("first") && excerpt.ends_with("last"));
        assert!(excerpt.contains("[output omitted]") && excerpt.len() < 6100);
    }
}
