use super::Files;
use anyhow::{Result, ensure};
use std::{fs, path::Path};

const MAX_BYTES: u64 = 16384;

/// Only simple top-level Python imports of sibling source files.
pub fn imports(inputs: &Files) -> Result<Files> {
    let root = std::env::current_dir()?;
    let mut result = Files::new();
    let mut remaining = MAX_BYTES;
    for (name, source) in inputs {
        if !name.ends_with(".py") {
            continue;
        }
        let parent = Path::new(name).parent().unwrap();
        for line in source.lines() {
            let Some(module) = module_name(line) else {
                continue;
            };
            let relative = parent.join(format!("{module}.py"));
            let key = relative.to_str().unwrap();
            if inputs.contains_key(key) || result.contains_key(key) || !relative.is_file() {
                continue;
            }
            ensure!(
                relative.canonicalize()? == root.join(&relative),
                "Refusing symlink import {key}"
            );
            let size = relative.metadata()?.len();
            if size > remaining {
                continue;
            }
            let text = fs::read_to_string(&relative)?;
            remaining -= size;
            eprintln!("Read-only context: {key}");
            result.insert(key.to_owned(), text);
        }
    }
    Ok(result)
}

fn module_name(line: &str) -> Option<&str> {
    let module = if let Some(rest) = line.strip_prefix("from ") {
        let (name, _) = rest.split_once(" import ")?;
        name.strip_prefix('.').unwrap_or(name)
    } else {
        line.strip_prefix("import ")?.split_whitespace().next()?
    };
    (!module.is_empty()
        && module
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'_'))
    .then_some(module)
}

#[cfg(test)]
mod tests {
    use super::module_name;

    #[test]
    fn simple_imports() {
        assert_eq!(module_name("import os"), Some("os"));
        assert_eq!(module_name("from pkg import name"), Some("pkg"));
        assert_eq!(module_name("import _private_1"), Some("_private_1"));
    }

    #[test]
    fn relative_imports() {
        assert_eq!(module_name("from .mod import name"), Some("mod"));
    }

    #[test]
    fn aliases_and_multiple_names() {
        assert_eq!(module_name("import os as o"), Some("os"));
        assert_eq!(module_name("from pkg import a, b"), Some("pkg"));
        assert_eq!(module_name("from pkg import a as b"), Some("pkg"));
    }

    #[test]
    fn dotted_paths_rejected() {
        assert_eq!(module_name("import pkg.sub"), None);
        assert_eq!(module_name("from pkg.sub import name"), None);
    }

    #[test]
    fn traversal_rejected() {
        assert_eq!(module_name("from . import name"), None);
        assert_eq!(module_name("from .. import name"), None);
        assert_eq!(module_name("from ... import name"), None);
    }

    #[test]
    fn indented_or_unrelated_lines_rejected() {
        assert_eq!(module_name("    import os"), None);
        assert_eq!(module_name("\tfrom pkg import name"), None);
        assert_eq!(module_name("imported = 1"), None);
        assert_eq!(module_name("import"), None);
        assert_eq!(module_name(""), None);
    }
}
