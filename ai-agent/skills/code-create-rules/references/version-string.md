# Version String Rules

Apply these rules when a program reports its own version (`--version`, `--help`, about text, logs) or when a package version must match it. The format below is language-agnostic; the reference implementation uses Cargo with `build.rs`, and the PKGBUILD side is in `pkgbuild.md`.

## Format

The version string is `<version>.<build id>`, for example `0.1.0.r3c01e4e`. The build id has three states:

| State | Detected by | Example |
| --- | --- | --- |
| clean | `git rev-parse` works and `git status --porcelain` prints nothing | `0.1.0.r3c01e4e` |
| dirty | revision known, but `git status --porcelain` prints lines or fails | `0.1.0.r3c01e4e.dirty.20261219T071705Z` |
| no git | `git rev-parse` fails (tarball, no `.git`) | `0.1.0.20261219T071705Z` |

- Take the base version from the project's single source of truth (for Cargo, `Cargo.toml` / `CARGO_PKG_VERSION`). It is the only hand-maintained number.
- Take the revision from `git rev-parse --short HEAD` at build time. Never write it into a source file.
- Format the UTC build time as `YYYYMMDDTHHMMSSZ` using standard library time utilities without extra date dependencies.
- Separate the parts with `.r` and `.dirty.`, never a hyphen. `pkgver` cannot contain a hyphen, and the binary and the package must report the same string.
- Untracked files count as dirty because `git status --porcelain` lists them. Exclude build outputs (such as `target/`) in `.gitignore`, and commit lockfiles for binaries (such as `Cargo.lock`); otherwise every build is dirty.
- A failing `git status` counts as dirty. Only a missing revision falls back to the time stamp, so a broken repository never masquerades as a release.

## Rust / Cargo reference implementation

Replace `<CRATE>` with the binary crate name in `UPPER_SNAKE_CASE`.

### build.rs

```rust
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::{SystemTime, UNIX_EPOCH};

fn main() {
    let manifest_dir =
        PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").expect("CARGO_MANIFEST_DIR"));
    let stamp = build_stamp();
    let build_id = match short_rev(&manifest_dir) {
        Some(rev) if is_dirty(&manifest_dir) => format!("r{rev}.dirty.{stamp}"),
        Some(rev) => format!("r{rev}"),
        None => stamp,
    };
    println!("cargo:rustc-env=<CRATE>_BUILD_ID={build_id}");
    println!("cargo:rerun-if-env-changed=<CRATE>_BUILD_TIME");
    watch(&manifest_dir);
}

fn short_rev(dir: &Path) -> Option<String> {
    let output = Command::new("git")
        .args(["rev-parse", "--short", "HEAD"])
        .current_dir(dir)
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    let rev = String::from_utf8(output.stdout).ok()?;
    let rev = rev.trim();
    if rev.is_empty() || !rev.chars().all(|c| c.is_ascii_hexdigit()) {
        return None;
    }
    Some(rev.to_string())
}

/// Tracked changes, untracked files, and git status failures all count as dirty.
fn is_dirty(dir: &Path) -> bool {
    Command::new("git")
        .args(["status", "--porcelain"])
        .current_dir(dir)
        .output()
        .map(|o| !o.status.success() || !o.stdout.is_empty())
        .unwrap_or(true)
}

/// UTC time as `YYYYMMDDTHHMMSSZ`. `<CRATE>_BUILD_TIME` overrides the clock so a
/// packager can stamp the binary and the package with the same value.
fn build_stamp() -> String {
    if let Ok(value) = std::env::var("<CRATE>_BUILD_TIME") {
        if !value.is_empty() {
            return value;
        }
    }
    let secs = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0);
    let (year, month, day) = civil_from_days((secs / 86_400) as i64);
    let clock = secs % 86_400;
    format!(
        "{year:04}{month:02}{day:02}T{:02}{:02}{:02}Z",
        clock / 3_600,
        clock % 3_600 / 60,
        clock % 60
    )
}

/// Days since 1970-01-01 to (year, month, day).
/// Howard Hinnant, "chrono-Compatible Low-Level Date Algorithms".
fn civil_from_days(days: i64) -> (i64, u32, u32) {
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let year = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = (doy - (153 * mp + 2) / 5 + 1) as u32;
    let month = if mp < 10 { mp + 3 } else { mp - 9 } as u32;
    (if month <= 2 { year + 1 } else { year }, month, day)
}

/// Cargo reruns a build script only for the paths it printed last time. Watch the git
/// HEAD, the branch ref (or packed-refs), and the package sources, so that a commit,
/// a checkout, or a local edit each refreshes the build id.
fn watch(dir: &Path) {
    for path in ["Cargo.toml", "build.rs", "src"] {
        let full = dir.join(path);
        if full.exists() {
            println!("cargo:rerun-if-changed={}", full.display());
        }
    }
    let Some(git_dir) = git_path(dir, "--absolute-git-dir") else {
        return;
    };
    let head = git_dir.join("HEAD");
    if head.exists() {
        println!("cargo:rerun-if-changed={}", head.display());
    }
    let Ok(head_text) = std::fs::read_to_string(&head) else {
        return;
    };
    if let Some(reference) = head_text.trim().strip_prefix("ref: ") {
        let common_dir = git_path(dir, "--git-common-dir").unwrap_or(git_dir);
        let ref_path = common_dir.join(reference);
        if ref_path.exists() {
            println!("cargo:rerun-if-changed={}", ref_path.display());
        } else {
            let packed_refs = common_dir.join("packed-refs");
            if packed_refs.exists() {
                println!("cargo:rerun-if-changed={}", packed_refs.display());
            }
        }
    }
}

fn git_path(dir: &Path, flag: &str) -> Option<PathBuf> {
    let output = Command::new("git")
        .args(["rev-parse", flag])
        .current_dir(dir)
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    let text = String::from_utf8(output.stdout).ok()?;
    let path = text.trim();
    if path.is_empty() {
        return None;
    }
    Some(dir.join(path))
}
```

- Run git with `current_dir(CARGO_MANIFEST_DIR)` so the crate also works from a workspace subdirectory.
- Build the whole id, including the `r` prefix, in the build script and emit it as `cargo:rustc-env=<CRATE>_BUILD_ID=<id>` (name in `UPPER_SNAKE_CASE`). The binary then only joins the crate version and the id, because the no-git state has no revision to prefix.
- Never fail the build: a missing git, a non-zero exit, empty output, or non-hex output yields the time stamp; a clock before 1970 yields `19700101T000000Z`.
- `<CRATE>_BUILD_TIME` replaces the clock for one build. Use it in packaging (see `pkgbuild.md`); the value is used verbatim, so it must already be `YYYYMMDDTHHMMSSZ`.
- Pair the override with `cargo:rerun-if-env-changed=<CRATE>_BUILD_TIME`. Each packaging run exports a new stamp; without the directive Cargo reuses the previous build id when the sources did not change, so the binary and `pkgver` disagree from the second run on. The directive also reruns the script once when the variable is removed.
- Resolve `HEAD` from `git rev-parse --absolute-git-dir` and branch refs / `packed-refs` from `git rev-parse --git-common-dir` instead of assuming `.git`, so worktrees and submodules resolve correctly.

#### Rerun on commit and source changes

Once a build script prints any `cargo:rerun-if-changed`, Cargo reruns it only for the listed paths instead of any file in the package. Without the explicit watch, a `git checkout` recompiles the crate with the new sources but reuses the stale id from the previous build-script run. Watch:

- `Cargo.toml`, `build.rs`, and `src` of the package (relative to `CARGO_MANIFEST_DIR`; a directory is scanned recursively). Without `src`, a local edit recompiles the crate but leaves a stale clean id.
- `<git-dir>/HEAD`
- `<git-common-dir>/<ref>` when `HEAD` holds `ref: <ref>` and the loose ref exists, or `<git-common-dir>/packed-refs` when the branch ref is packed. A detached `HEAD` needs only `<git-dir>/HEAD`.

List only paths that exist. A `cargo:rerun-if-changed` path that does not exist makes Cargo rerun the build script on every build, which recompiles the crate each time. Skip the git watch silently when the git directory cannot be resolved.

With this watch a rebuild without changes prints the same version, so the time stamp only moves when the sources or the commit move.

### Binary

```rust
const VERSION: &str = concat!(env!("CARGO_PKG_VERSION"), ".", env!("<CRATE>_BUILD_ID"));

#[derive(Parser, Debug)]
#[command(version = VERSION)]
struct Arguments {
    // ...
}
```

- Compose with `concat!` so `VERSION` is a `&'static str` constant.
- Pass `version = VERSION` explicitly. Without it clap defaults to `CARGO_PKG_VERSION` and drops the build id.

### Test

Assert that the printed version equals the composed constant and that the build id has one of the three shapes:

```rust
#[cfg(test)]
mod tests {
    use super::Arguments;
    use clap::CommandFactory;

    fn is_stamp(s: &str) -> bool {
        s.len() == 16
            && s.ends_with('Z')
            && s.as_bytes()[8] == b'T'
            && s.bytes()
                .enumerate()
                .all(|(i, b)| i == 8 || i == 15 || b.is_ascii_digit())
    }

    #[test]
    fn help_version_has_the_cargo_version_and_a_build_id() {
        let command = Arguments::command();
        let version = command.get_version().unwrap();
        assert_eq!(version, super::VERSION);
        assert!(!version.contains('-'), "{version} must be usable as pkgver");
    }

    #[test]
    fn build_id_is_clean_dirty_or_a_stamp() {
        let id = env!("<CRATE>_BUILD_ID");
        if let Some(rest) = id.strip_prefix('r') {
            match rest.split_once(".dirty.") {
                None => assert!(rest.chars().all(|c| c.is_ascii_hexdigit()), "{id}"),
                Some((rev, stamp)) => {
                    assert!(
                        !rev.is_empty() && rev.chars().all(|c| c.is_ascii_hexdigit()),
                        "{id}"
                    );
                    assert!(is_stamp(stamp), "{id}");
                }
            }
        } else {
            assert!(is_stamp(id), "{id}");
        }
    }
}
```

- `Arguments::command()` needs `use clap::CommandFactory;` in scope, and the returned `Command` must be bound to a variable before `get_version()`, otherwise the borrowed `&str` outlives the temporary.
- The test checks the shape, not the exact value, so it passes in all three states.

## Packaging

Derive the package version from the same inputs in the same state so it equals the binary's `--version` output. For a PKGBUILD, follow the `pkgver` section in `pkgbuild.md`. Never hardcode a package version separately from the project version.
