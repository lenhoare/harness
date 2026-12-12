//! Conservative extracts for simple type definitions in read-only files.
use super::Files;
use std::collections::HashSet;

pub fn compact(inputs: &Files, references: &mut Files) {
    for (path, text) in references {
        let Some(source) = extract(inputs, path, text) else {
            continue;
        };
        if source.len() < text.len() {
            eprintln!("Extracted {path}: {} -> {} bytes", text.len(), source.len());
            *text = source;
        }
    }
}

fn extract(inputs: &Files, path: &str, text: &str) -> Option<String> {
    let mut names = HashSet::new();
    let python = path.ends_with(".py");
    let stem = std::path::Path::new(path).file_stem()?.to_str()?;
    for (file, input) in inputs {
        if python && file.ends_with(".py") {
            for line in input.lines() {
                if let Some(rest) = line.trim_start().strip_prefix("from ") {
                    let (module, symbols) = rest.split_once(" import ")?;
                    if module.trim_start_matches('.') == stem {
                        for symbol in symbols.split(',') {
                            names.insert(symbol.split_whitespace().next()?);
                        }
                    }
                } else if line.trim_start().starts_with("import ") {
                    return None;
                }
            }
        } else if path.ends_with(".rs") && file.ends_with(".rs") {
            for line in input.lines() {
                if let Some(name) = line.strip_prefix("use super::") {
                    names.insert(name.strip_suffix(';')?);
                }
            }
        }
    }
    if names.is_empty() {
        return None;
    }
    let mut selected = Vec::new();
    if python {
        let body = text.trim_start();
        for delimiter in ["\"\"\"", "\x27\x27\x27"] {
            if let Some(rest) = body.strip_prefix(delimiter) {
                let (doc, _) = rest.split_once(delimiter)?;
                selected.push(format!("{delimiter}{doc}{delimiter}"));
            }
        }
    }
    let lines: Vec<_> = text.lines().collect();
    for (i, line) in lines.iter().enumerate() {
        if python {
            let Some(name) = line
                .strip_prefix("class ")
                .and_then(|s| s.strip_suffix("(NamedTuple):"))
            else {
                continue;
            };
            if !names.remove(name) {
                continue;
            }
            let mut end = i + 1;
            while end < lines.len() && (lines[end].is_empty() || lines[end].starts_with(' ')) {
                end += 1;
            }
            let mut start = i;
            while start > 0 && lines[start - 1].starts_with('#') {
                start -= 1;
            }
            selected.push(lines[start..end].join("\n"));
        } else if let Some((name, _)) = line.strip_prefix("type ").and_then(|s| s.split_once(" = "))
            && line.ends_with(';')
            && names.remove(name)
        {
            selected.push(line.to_string());
        }
    }
    if !names.is_empty() {
        return None;
    }
    Some(format!(
        "{} Selected definitions only\n{}",
        if python { "#" } else { "//" },
        selected.join("\n")
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keeps_module_rules_and_field_comments() {
        let inputs = Files::from([(
            "worker.py".into(),
            "from .protocol import Item as Row".into(),
        )]);
        let text = "\"\"\"Preserve case.\"\"\"\nclass Other(NamedTuple):\n    ignored: str\n# wire format\nclass Item(NamedTuple):\n    name: str # canonical\n";
        let excerpt = extract(&inputs, "protocol.py", text).unwrap();
        for expected in ["Preserve case.", "# wire format", "name: str # canonical"] {
            assert!(excerpt.contains(expected));
        }
        assert!(!excerpt.contains("Other"));
    }

    #[test]
    fn missing_symbol_retains_full_reference() {
        let inputs = Files::from([(
            "worker.py".into(),
            "from protocol import Item, Flags".into(),
        )]);
        let text = "class Item(NamedTuple):\n    n: int\nFlags = int";
        assert!(extract(&inputs, "protocol.py", text).is_none());
    }

    #[test]
    fn extracts_parent_alias_only() {
        let inputs = Files::from([("src/edit.rs".into(), "use super::Files;".into())]);
        let text = "type Files = BTreeMap<String, String>;\nfn main() {}";
        let excerpt = extract(&inputs, "src/main.rs", text).unwrap();
        assert!(excerpt.contains("type Files = BTreeMap<String, String>;"));
        assert!(!excerpt.contains("fn main"));
    }
}
