use std::{fs, process::Command};

#[test]
fn check_before_inference() {
    let root = std::env::temp_dir().join(format!("soho-test-{}", std::process::id()));
    fs::create_dir(&root).unwrap();
    fs::write(root.join("editable.py"), "value = 1").unwrap();
    fs::write(root.join("ref.py"), "value = 2").unwrap();
    fs::write(root.join("private"), "excluded").unwrap();
    fs::write(
        root.join("check.py"),
        r#"
import os, editable, ref
assert editable.value + ref.value == 3
assert not os.path.exists("private")
assert not os.path.exists(".soho")
assert "SECRET" not in os.environ
try:
    open("editable.py", "w")
except OSError:
    pass
else:
    raise AssertionError("write succeeded")
"#,
    )
    .unwrap();
    for (check, expected) in [
        (&["python3", "check.py"][..], "Baseline already passes"),
        (&["false"][..], "without diagnostics"),
        (&["missing-executable"][..], "unavailable"),
    ] {
        let result = Command::new(env!("CARGO_BIN_EXE_soho"))
            .current_dir(&root)
            .env("SECRET", "excluded")
            .args([
                "repair",
                "--support",
                "check.py",
                "--reference",
                "ref.py",
                "fix",
                "editable.py",
                "--",
            ])
            .args(check)
            .output()
            .unwrap();
        let err = String::from_utf8_lossy(&result.stderr);
        assert!(!result.status.success() && result.stdout.is_empty());
        assert!(err.contains(expected), "{err}");
        assert!(!err.contains("Run .soho"));
    }
    assert_eq!(
        fs::read_to_string(root.join("editable.py")).unwrap(),
        "value = 1"
    );
    fs::remove_dir_all(root).unwrap();
}
