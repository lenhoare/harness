//! Restore a single batch, only if its edits match today's inputs.
use super::{Files, SYSTEM, edit, request};
use anyhow::{Context, Result, ensure};
use serde_json::{Value, json};

pub fn restore(trace: &str, files: &Files, model: &str, feedback: &str) -> Result<Vec<Value>> {
    let events: Vec<Value> = trace
        .lines()
        .map(serde_json::from_str)
        .collect::<Result<_, _>>()?;
    ensure!(events.len() >= 3, "Incomplete batch trace");
    let initial = &events[0]["request"];
    let limit = initial["max_tokens"]
        .as_u64()
        .filter(|n| (1..=4096).contains(n))
        .context("Invalid original generation limit")? as u32;
    let mut messages = initial["messages"]
        .as_array()
        .context("Missing messages")?
        .clone();
    ensure!(
        messages.len() == 2
            && messages[0] == json!({"role":"system","content":SYSTEM})
            && messages[1]["role"] == "user"
            && initial == &request(model, &messages, limit),
        "Expected a matching Soho single-batch trace"
    );
    let input: Value =
        serde_json::from_str(messages[1]["content"].as_str().context("Missing input")?)?;
    let mut staged: Files = serde_json::from_value(input["files"].clone())?;
    let assistant = &events[1]["response"]["choices"][0]["message"];
    let calls = assistant["tool_calls"]
        .as_array()
        .context("Missing calls")?;
    ensure!(
        assistant["role"] == "assistant" && calls.len() + 2 == events.len(),
        "Expected one complete batch"
    );
    messages.push(assistant.clone());
    let mut feedback = feedback.to_string();
    for (call, event) in calls.iter().zip(&events[2..]) {
        let result = match edit(&mut staged, call, calls.len() > 1) {
            Ok(result) => result,
            Err(err) if calls.len() == 1 => {
                let recorded = event["message"]["content"]
                    .as_str()
                    .context("Missing rejection")?;
                let updated = format!("Rejected: {err}");
                ensure!(
                    recorded == updated
                        || (recorded
                            == "Rejected: No exact match. Check whitespace and previous edits."
                            && updated
                                .starts_with("Rejected: No exact match. Indentation differs.")),
                    "Mismatched rejection"
                );
                if recorded != updated {
                    feedback.push_str(&format!("\nReplay diagnostic: {updated}"));
                }
                recorded.to_owned()
            }
            Err(err) => return Err(err),
        };
        let id = call["id"].as_str().context("Missing call id")?;
        ensure!(
            event["message"] == json!({"role":"tool","tool_call_id":id,"content":result}),
            "Mismatched tool result"
        );
        messages.push(event["message"].clone());
    }
    ensure!(
        files == &staged,
        "Current files differ from the recorded patch"
    );
    messages.push(json!({"role":"user","content":feedback}));
    Ok(messages)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn trace() -> String {
        let input = json!({"files":{"f":"before"},"read_only":{},"task":"change f"});
        let messages = [
            json!({"role":"system","content":SYSTEM}),
            json!({"role":"user","content":input.to_string()}),
        ];
        let args = json!({"path":"f","old":"before","new":"after"});
        let assistant = json!({"role":"assistant","reasoning_content":"saved",
            "tool_calls":[{"id":"c","function":{"name":"edit","arguments":args.to_string()}}]});
        [
            json!({"request":request("model",&messages,512)}),
            json!({"response":{"choices":[{"message":assistant}]}}),
            json!({"message":{"role":"tool","tool_call_id":"c","content":"Edited f"}}),
        ]
        .map(|v| v.to_string())
        .join("\n")
    }

    #[test]
    fn preserves_conversation_and_appends_feedback() {
        let files = Files::from([("f".into(), "after".into())]);
        let messages = restore(&trace(), &files, "model", "feedback").unwrap();
        assert_eq!(messages.len(), 5);
        assert_eq!(messages[2]["reasoning_content"], "saved");
        assert_eq!(messages[3]["tool_call_id"], "c");
        assert_eq!(messages[4], json!({"role":"user","content":"feedback"}));
    }

    #[test]
    fn rejects_stale_files_and_inconsistent_history() {
        let files = Files::from([("f".into(), "after".into())]);
        let stale = Files::from([("f".into(), "different".into())]);
        assert!(restore(&trace(), &stale, "model", "feedback").is_err());
        assert!(
            restore(
                &trace().replace("Edited f", "Edited g"),
                &files,
                "model",
                "feedback"
            )
            .is_err()
        );
        assert!(restore(&trace(), &files, "other", "feedback").is_err());
        assert!(restore("", &files, "model", "feedback").is_err());
    }

    #[test]
    fn rejected_edit_can_be_retried_without_changing_history() {
        let files = Files::from([("f".into(), "    before".into())]);
        let mut rows: Vec<Value> = trace()
            .lines()
            .map(|s| serde_json::from_str(s).unwrap())
            .collect();
        rows[0]["request"]["messages"][1]["content"] =
            json!(json!({"files":files,"task":"change f"}).to_string());
        rows[1]["response"]["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] =
            json!(json!({"path":"f","old":"\tbefore","new":"after"}).to_string());
        let prior = "Rejected: No exact match. Check whitespace and previous edits.";
        rows[2]["message"]["content"] = json!(prior);
        let text = rows
            .iter()
            .map(Value::to_string)
            .collect::<Vec<_>>()
            .join("\n");
        let messages = restore(&text, &files, "model", "Retry").unwrap();
        assert_eq!(messages[3]["content"], prior);
        assert!(
            messages[4]["content"]
                .as_str()
                .unwrap()
                .contains("    before")
        );
        assert!(
            restore(
                &text.replace(prior, "Rejected: unrelated"),
                &files,
                "model",
                "Retry"
            )
            .is_err()
        );
    }
}
