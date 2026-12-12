use std::path::Path;

/// Classify source paths for trace metadata.
pub fn language(path: &str) -> &'static str {
    let ext = Path::new(path)
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or_default()
        .to_lowercase();
    match ext.as_str() {
        "rs" => "Rust",
        "py" | "pyi" | "pyw" => "Python",
        "js" | "jsx" | "mjs" | "cjs" => "JavaScript",
        "ts" | "tsx" | "mts" | "cts" => "TypeScript",
        "go" => "Go",
        "cpp" | "cc" | "cxx" | "c++" | "hpp" | "hh" | "hxx" => "C++",
        "c" => "C",
        "java" => "Java",
        "rb" | "rbi" => "Ruby",
        "cs" | "csx" => "C#",
        "kt" | "kts" => "Kotlin",
        "swift" => "Swift",
        "php" | "php3" | "php4" | "php5" | "phtml" => "PHP",
        "sh" | "bash" | "zsh" | "ksh" | "fish" => "Shell",
        _ => "Unknown",
    }
}

#[cfg(test)]
mod tests {
    use super::language;

    #[test]
    fn recognizes_source_extensions() {
        for (file, expected) in [
            ("folder/test.RS", "Rust"),
            ("file.py", "Python"),
            ("script.mjs", "JavaScript"),
            ("file.tsx", "TypeScript"),
            ("impl.cc", "C++"),
            ("x.go", "Go"),
            ("header.h", "Unknown"),
            ("no.extension/README", "Unknown"),
        ] {
            assert_eq!(language(file), expected);
        }
    }
}
