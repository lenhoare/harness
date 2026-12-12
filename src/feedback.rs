//! Extract diagnostic lines without interpreting them as instructions.

const MAX_CHARS: usize = 1200;

pub fn extract(log: &str) -> String {
    let mut lines = Vec::new();
    for raw in log.lines() {
        let line = raw.trim();
        if line.is_empty() || lines.last() == Some(&line) {
            continue;
        }
        lines.push(line);
    }
    let mut keep = Vec::new();
    let mut frame = None;
    let mut location = false;
    for (i, &line) in lines.iter().enumerate() {
        if line.starts_with("File \"") {
            frame = Some(line);
        }
        if line.starts_with("-->") && location {
            keep.push(line);
            location = false;
        } else if line.starts_with("error[")
            || line.starts_with("error: ")
                && !line.starts_with("error: aborting")
                && !line.starts_with("error: could not compile")
        {
            keep.push(line);
            location = true;
        } else if line.contains(": error:")
            || line.contains(": error TS")
            || line.contains(": fatal error:")
            || line.contains(": note: declared here")
            || line.contains(".go:")
            || line.starts_with("have (")
            || line.starts_with("want (")
            || line.contains(". Expected ")
        {
            keep.push(line);
        } else if line
            .split_once(':')
            .is_some_and(|(kind, _)| kind.ends_with("Error") || kind.ends_with("Exception"))
        {
            if let Some(source) = frame.take() {
                keep.push(source);
            }
            keep.push(line);
        } else if line.contains(" panicked at ") {
            keep.push(line);
            keep.extend(
                lines
                    .iter()
                    .skip(i + 1)
                    .take_while(|s| !s.starts_with("note:") && !s.starts_with("failures:"))
                    .take(3)
                    .copied(),
            );
        }
    }
    if keep.is_empty() {
        keep = lines;
    }
    let text = keep.join("\n");
    if text.chars().count() <= MAX_CHARS {
        return text;
    }
    let mut result: String = text.chars().take(MAX_CHARS - 1).collect();
    result.push('…');
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keeps_both_rust_locations_for_the_same_error() {
        let msg = "error[E0277]: trait missing";
        let log = format!(
            "Compiling lib\n{msg}\n --> fees.rs:6:41\n  |\n{msg}\n --> fees.rs:8:17\nerror: aborting due to 2 errors"
        );
        assert_eq!(
            extract(&log),
            format!("{msg}\n--> fees.rs:6:41\n{msg}\n--> fees.rs:8:17")
        );
    }

    #[test]
    fn preserves_last_python_frame_and_exception() {
        let log = "Traceback:\n File \"test.py\", line 11\n f()\n File \"app.py\", line 8\n g()\nTypeError: missing parameter";
        assert_eq!(
            extract(log),
            "File \"app.py\", line 8\nTypeError: missing parameter"
        );
    }

    #[test]
    fn keeps_compiler_details_and_simple_test_results() {
        for line in [
            "fee.ts(2,1): error TS2554: missing argument",
            "./app.go:3:5: argument mismatch\nhave (int)\nwant (int,int)",
            "fee.hpp:4:1: error: unknown name",
            "net(1) returned 1. Expected -2.",
        ] {
            assert_eq!(extract(&format!("noise\n{line}\nnoise")), line);
        }
        assert_eq!(
            extract(
                "thread 'test' panicked at a.rs:2:1\nassertion failed\nleft: 1\nright: 2\nnote: backtrace"
            ),
            "thread 'test' panicked at a.rs:2:1\nassertion failed\nleft: 1\nright: 2"
        );
    }

    #[test]
    fn unknown_log_is_bounded_and_utf8_safe() {
        let output = extract(&"🐞".repeat(2000));
        assert!(output.ends_with('…'));
        assert_eq!(output.chars().count(), MAX_CHARS);
        assert_eq!(extract(" \n unknown \n unknown\n"), "unknown");
    }
}
