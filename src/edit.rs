use super::Files;
use anyhow::{Context, Result, ensure};
use serde_json::Value;

fn indentation_match<'a>(file: &'a str, old: &str) -> Option<&'a str> {
    let body = old.trim_start_matches([' ', '\t']);
    if body.is_empty() || old.contains(['\n', '\r']) || old.len() > 512 {
        return None;
    }
    let mut candidates = file
        .lines()
        .filter(|line| line.trim_start_matches([' ', '\t']) == body);
    let line = candidates.next()?;
    (line.len() <= 512 && candidates.next().is_none()).then_some(line)
}

pub(super) fn edit(files: &mut Files, call: &Value, multi_call: bool) -> Result<String> {
    ensure!(
        call["function"]["name"] == "edit",
        "Unknown tool. Use edit."
    );
    let args: Value = serde_json::from_str(
        call["function"]["arguments"]
            .as_str()
            .context("Expected argument string")?,
    )?;
    let field = |k: &str| {
        args[k]
            .as_str()
            .with_context(|| format!("Missing string {k}"))
    };
    let path = field("path")?;
    let file = files.get_mut(path).context("Use an exact supplied path")?;
    let (old, new) = (field("old")?, field("new")?);
    ensure!(
        !old.is_empty() && (multi_call || old != new),
        "Provide a nonempty match and a real change"
    );
    let start = match file.find(old) {
        Some(start) => start,
        None if old.contains('\n')
            && file
                .replace("\r\n", "\n")
                .contains(&old.replace("\r\n", "\n")) =>
        {
            anyhow::bail!(
                "No exact match. Line endings differ. Retry using the file's CRLF (\\r\\n) or LF (\\n) bytes."
            );
        }
        None => {
            if let Some(line) = indentation_match(file, old) {
                anyhow::bail!(
                    "No exact match. Indentation differs. Copy this exact JSON string into old and preserve its indentation in new: {}",
                    Value::from(line)
                );
            }
            anyhow::bail!("No exact match. Check whitespace and previous edits.")
        }
    };
    ensure!(
        file.rfind(old) == Some(start),
        "Multiple matches. Include more context."
    );
    // A redundant sibling should not invalidate an otherwise useful batch.
    // The path and unique match must still be valid, even for an unchanged line.
    if old == new {
        return Ok(format!("Unchanged {path}"));
    }
    file.replace_range(start..start + old.len(), new);
    Ok(format!("Edited {path}"))
}

#[cfg(test)]
mod tests {
    use super::{Files, edit};
    use serde_json::{Value, json};

    fn fixture(pairs: &[(&str, &str)]) -> Files {
        pairs
            .iter()
            .map(|&(path, text)| (path.into(), text.into()))
            .collect()
    }

    fn call(args: Value) -> Value {
        json!({
            "function": {
                "name": "edit",
                "arguments": args.to_string(),
            }
        })
    }

    fn apply(args: Value, files: &mut Files) -> anyhow::Result<String> {
        edit(files, &call(args), false)
    }

    #[test]
    fn edits_multibyte_content() {
        let mut files = fixture(&[("notes/a.md", "café ☕ naïve")]);
        let out = apply(
            json!({"path": "notes/a.md", "old": "naïve", "new": "naïveté"}),
            &mut files,
        )
        .expect("unicode replacement should succeed");
        assert_eq!(out, "Edited notes/a.md");
        assert_eq!(files, fixture(&[("notes/a.md", "café ☕ naïveté")]));
    }

    #[test]
    fn rejects_empty_match_and_noop() {
        for args in [
            json!({"path": "src/main.rs", "old": "", "new": "x"}),
            json!({"path": "src/main.rs", "old": "fn main() {}", "new": "fn main() {}"}),
        ] {
            let mut files = fixture(&[("src/main.rs", "fn main() {}\n")]);
            let err = apply(args, &mut files).expect_err("empty match or no-op must fail");
            assert!(
                err.to_string().contains("nonempty match and a real change"),
                "{err}"
            );
            assert_eq!(files, fixture(&[("src/main.rs", "fn main() {}\n")]));
        }
    }

    #[test]
    fn rejects_missing_match() {
        let mut files = fixture(&[("src/main.rs", "fn main() {}\n")]);
        let err = apply(
            json!({"path": "src/main.rs", "old": "fn main!() {}", "new": "fn main!() {}\n"}),
            &mut files,
        )
        .expect_err("unmatched text must fail");
        assert!(err.to_string().contains("No exact match"), "{err}");
        assert_eq!(files, fixture(&[("src/main.rs", "fn main() {}\n")]));
    }

    #[test]
    fn rejects_overlapping_matches() {
        let mut files = fixture(&[("src/lib.rs", "aaa")]);
        let err = apply(
            json!({"path": "src/lib.rs", "old": "aa", "new": "b"}),
            &mut files,
        )
        .expect_err("ambiguous match must fail");
        assert!(err.to_string().contains("Multiple matches"), "{err}");
        assert_eq!(files, fixture(&[("src/lib.rs", "aaa")]));
    }

    #[test]
    fn rejects_unknown_path() {
        let mut files = fixture(&[("docs/keep.md", "unchanged"), ("docs/edit.md", "before")]);
        let err = apply(
            json!({"path": "docs/missing.md", "old": "before", "new": "after"}),
            &mut files,
        )
        .expect_err("unknown path must fail");
        assert!(
            err.to_string().contains("Use an exact supplied path"),
            "{err}"
        );
        assert_eq!(
            files,
            fixture(&[("docs/keep.md", "unchanged"), ("docs/edit.md", "before")])
        );
    }
    #[test]
    fn rejects_malformed_json_arguments_without_touching_files() {
        let mut files = Files::new();
        files.insert("src/edit.rs".to_string(), "fn f() {}\n".to_string());
        let before = files.clone();
        let call = serde_json::json!({
            "function": {
                "name": "edit",
                "arguments": "{\"path\": \"src/edit.rs\", \"old\": "
            }
        });
        let result = edit(&mut files, &call, false);
        assert!(result.is_err());
        assert_eq!(files, before);
    }

    #[test]
    fn line_ending_guidance_preserves_files_and_handles_both_directions() {
        for (text, old, related) in [
            ("header\r\none\ntwo", "one\r\ntwo", true),
            ("one\ntwo", "one\r\ntwo", true),
            ("one\r\ntwo", "one\ntwo", true),
            ("one\r\ntwo", "one\nthree", false),
        ] {
            let mut files = Files::from([("file".into(), text.into())]);
            let args = json!({"path":"file","old":old,"new":"edited"});
            let error = apply(args, &mut files).unwrap_err().to_string();
            assert_eq!(files["file"], text);
            assert!(error.contains("No exact match"));
            assert_eq!(error.contains("CRLF"), related);
            if text.contains("one\ntwo") {
                assert!(
                    !error.to_lowercase().contains("file uses crlf"),
                    "Incorrect diagnostic for LF file and CRLF search text: {error}"
                );
            }
        }
    }

    #[test]
    fn indentation_hint_requires_a_unique_line_and_never_mutates() {
        for (source, hint) in [
            ("    return x", true),
            ("    return x\n  return x", false),
            ("    return y", false),
        ] {
            let mut files = fixture(&[("f", source)]);
            let error = apply(
                json!({"path":"f","old":"\treturn x","new":"return z"}),
                &mut files,
            )
            .unwrap_err()
            .to_string();
            assert_eq!(error.contains("\"    return x\""), hint);
            assert_eq!(files["f"], source);
        }
    }

    #[test]
    fn redundant_sibling_preserves_the_real_edit_and_validates_its_match() {
        let mut files = fixture(&[("a", "x"), ("b", "repeat repeat")]);
        let change = call(json!({"path":"a","old":"x","new":"y"}));
        edit(&mut files, &change, true).unwrap();
        let same = |path: &str, text: &str| call(json!({"path":path,"old":text,"new":text}));
        assert_eq!(
            edit(&mut files, &same("b", "repeat repeat"), true).unwrap(),
            "Unchanged b"
        );
        for invalid in [
            same("a", "x"),
            same("b", "repeat"),
            same("b", ""),
            same("read-only", "text"),
        ] {
            assert!(edit(&mut files, &invalid, true).is_err());
        }
        assert_eq!(files, fixture(&[("a", "y"), ("b", "repeat repeat")]));
    }
}
