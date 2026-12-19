# PKGBUILD Rules

Add `!debug` to the `options` array by default.

Preserve existing option values and avoid duplicate `!debug` entries.

Keep debug packages only when the user requests them or package requirements need them.

If a Makefile exists, reuse suitable targets in `build()`, `check()`, and `package()`.

Pass the packaging variables that each target supports.

Set the installation prefix to `/usr`.

In `package()`, use `make DESTDIR="$pkgdir" install` only when the target supports staged installation.

Do not run an unstaged `make install` from `package()`.

If the install target cannot stage files, install package files explicitly.

For non-obvious setup commands, consider a package `.install` file.

Set the PKGBUILD `install` variable to that file.

When the file provides setup guidance, print a short usage guide from `post_install()`.

Print upgrade guidance from `post_upgrade()` only when the required steps change.

If guidance applies to one transition, guard it with `$2` and `vercmp`.

Do not execute user-specific setup commands from package hooks.

Do not print generic commands or long documentation during installation.

Generate `.SRCINFO` from `PKGBUILD` after package metadata changes.

Do not edit `.SRCINFO` by hand.

## pkgver

For a Cargo project, build `pkgver` from the crate version, the short git revision, and the build time so it equals the version the binary prints. See `version-string.md` for the binary side and the meaning of the three states.

```bash
# Adjust relative paths to match the repository layout (for example,
# `${_repo_root}/Cargo.toml` for a single-crate repository).
_repo_root="$(cd "${startdir}/../.." && pwd)"
_basever="$(sed -n 's/^version = "\([^"]*\)".*/\1/p' "${_repo_root}/crates/<crate>/Cargo.toml" | head -n 1)"
_rev="$(git -C "${_repo_root}" rev-parse --short HEAD 2>/dev/null || printf '')"
_time="$(date -u +%Y%m%dT%H%M%SZ)"
if [ -z "${_rev}" ]; then
    pkgver="${_basever}.${_time}"
elif [ -n "$(git -C "${_repo_root}" status --porcelain 2>/dev/null)" ]; then
    pkgver="${_basever}.r${_rev}.dirty.${_time}"
else
    pkgver="${_basever}.r${_rev}"
fi
export <CRATE>_BUILD_TIME="${_time}"
```

Read the version from the `Cargo.toml` of the crate that produces the main binary, and adjust `${startdir}/../..` and the `Cargo.toml` path to the project layout. Replace `<CRATE>` with the binary crate name in `UPPER_SNAKE_CASE`.

`pkgver` cannot contain a hyphen; separate the parts with `.r` and `.dirty.`.

A missing revision means there is no git repository: fall back to the time stamp instead of failing. Untracked files count as dirty, so build from a tree with `target/` ignored and `Cargo.lock` committed.

`pkgver` is fixed before `build()` runs, so the binary cannot be queried for its version. Export the time instead: makepkg runs all PKGBUILD functions in one shell, and the build script reads `<CRATE>_BUILD_TIME` (see `version-string.md`). The binary then carries the same stamp as the package in every state.

Run `git` and `cargo build` against the same tree (`${_repo_root}`). Building from a copy without `.git` yields the no-git version in the binary while `pkgver` reports a revision.

Optionally guard the equality in `package()`, after the binary exists:

```bash
[[ "$("${target_dir}/release/<crate>" --version)" == "${pkgver}" ]] \
    || { echo "version mismatch: binary vs pkgver" >&2; exit 1; }
```

Regenerate `.SRCINFO` from a clean tree, so it records `pkgver = <base>.r<rev>` and never a `.dirty.` stamp.

`pkgver` changes with every commit, so keep `pkgrel=1` unless the recipe changes without a new commit.
