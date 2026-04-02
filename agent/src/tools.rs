use std::future::Future;
use std::pin::Pin;
use std::process::Stdio;
use std::sync::{Arc, OnceLock};

use tokio::process::Command as TokioCommand;

use crate::types::{FunctionDef, ToolDefinition};

// ── Trait & Registry ──────────────────────────────────────────────

pub trait Tool: Send + Sync {
    fn name(&self) -> &str;
    fn description(&self) -> &str;
    fn parameters_schema(&self) -> serde_json::Value;
    fn execute(
        &self,
        params: serde_json::Value,
    ) -> Pin<Box<dyn Future<Output = String> + Send + '_>>;
}

pub struct ToolRegistry {
    tools: Vec<Box<dyn Tool>>,
}

impl ToolRegistry {
    pub fn new() -> Self {
        Self { tools: Vec::new() }
    }

    pub fn register(&mut self, tool: Box<dyn Tool>) {
        self.tools.push(tool);
    }

    pub fn get(&self, name: &str) -> Option<&dyn Tool> {
        self.tools
            .iter()
            .find(|t| t.name() == name)
            .map(|t| t.as_ref())
    }

    pub fn to_openai_tools(&self) -> Vec<ToolDefinition> {
        self.tools
            .iter()
            .map(|t| ToolDefinition {
                tool_type: "function".into(),
                function: FunctionDef {
                    name: t.name().into(),
                    description: t.description().into(),
                    parameters: t.parameters_schema(),
                },
            })
            .collect()
    }
}

// ── Shell / Python detection (cached) ────────────────────────────

fn get_shell_config() -> &'static (String, Vec<&'static str>) {
    static SHELL: OnceLock<(String, Vec<&'static str>)> = OnceLock::new();
    SHELL.get_or_init(|| {
        if cfg!(target_os = "windows") {
            if std::env::var("MSYSTEM").is_ok() || std::env::var("MSYSTEM_PREFIX").is_ok() {
                return ("bash".into(), vec!["-c"]);
            }
            let paths = [
                r"C:\Program Files\Git\bin\bash.exe",
                r"C:\Program Files (x86)\Git\bin\bash.exe",
            ];
            for p in &paths {
                if std::path::Path::new(p).exists() {
                    return ((*p).into(), vec!["-c"]);
                }
            }
            ("cmd.exe".into(), vec!["/c"])
        } else {
            ("/bin/bash".into(), vec!["-c"])
        }
    })
}

fn find_python() -> &'static str {
    static PYTHON: OnceLock<String> = OnceLock::new();
    PYTHON.get_or_init(|| {
        let cmds = if cfg!(target_os = "windows") {
            vec!["python", "python3", "py"]
        } else {
            vec!["python3", "python"]
        };
        let check_cmd = if cfg!(target_os = "windows") {
            "where"
        } else {
            "which"
        };
        for c in &cmds {
            if std::process::Command::new(check_cmd)
                .arg(c)
                .output()
                .map(|o| o.status.success())
                .unwrap_or(false)
            {
                return (*c).into();
            }
        }
        "python".into()
    })
}

// ── Bash Tool ─────────────────────────────────────────────────────

pub fn bash_tool() -> Box<dyn Tool> {
    Box::new(BashTool)
}

struct BashTool;

impl Tool for BashTool {
    fn name(&self) -> &str {
        "bash"
    }
    fn description(&self) -> &str {
        "Execute a bash command. On Windows automatically uses Git Bash if available. Returns stdout and stderr."
    }

    fn parameters_schema(&self) -> serde_json::Value {
        serde_json::json!({
            "type": "object",
            "properties": {
                "command": { "type": "string", "description": "The bash command to execute" },
                "workingDirectory": { "type": "string", "description": "Working directory" },
                "timeout": { "type": "number", "description": "Timeout in milliseconds" }
            },
            "required": ["command"]
        })
    }

    fn execute(
        &self,
        params: serde_json::Value,
    ) -> Pin<Box<dyn Future<Output = String> + Send + '_>> {
        Box::pin(async move {
            let command = params["command"].as_str().unwrap_or("");
            let timeout_ms = params["timeout"].as_u64().unwrap_or(30_000);

            let (shell, shell_args) = get_shell_config();
            let mut args = shell_args.clone();
            args.push(command);

            let result = TokioCommand::new(shell)
                .args(&args)
                .stdout(Stdio::piped())
                .stderr(Stdio::piped())
                .output();

            match tokio::time::timeout(std::time::Duration::from_millis(timeout_ms), result).await {
                Ok(Ok(output)) => {
                    let stdout = decode_output(&output.stdout);
                    let stderr = decode_output(&output.stderr);
                    let mut out = String::new();
                    if !stdout.is_empty() {
                        out.push_str(&truncate(&stdout, 10_000));
                    }
                    if !stderr.is_empty() {
                        out.push_str(&format!("\n[stderr]\n{}", truncate(&stderr, 10_000)));
                    }
                    out.push_str(&format!(
                        "\n[exit code: {}]",
                        output.status.code().unwrap_or(-1)
                    ));
                    out
                }
                Ok(Err(e)) => format!("Error: {e}"),
                Err(_) => format!("[Process killed after {timeout_ms}ms timeout]"),
            }
        })
    }
}

// ── Python Tool ───────────────────────────────────────────────────

pub fn python_tool() -> Box<dyn Tool> {
    Box::new(PythonTool)
}

struct PythonTool;

impl Tool for PythonTool {
    fn name(&self) -> &str {
        "python"
    }
    fn description(&self) -> &str {
        "Execute Python code. Use for calculations, data analysis, or programming tasks."
    }

    fn parameters_schema(&self) -> serde_json::Value {
        serde_json::json!({
            "type": "object",
            "properties": {
                "code": { "type": "string", "description": "The Python code to execute" },
                "timeout": { "type": "number", "description": "Timeout in milliseconds" }
            },
            "required": ["code"]
        })
    }

    fn execute(
        &self,
        params: serde_json::Value,
    ) -> Pin<Box<dyn Future<Output = String> + Send + '_>> {
        Box::pin(async move {
            let code = match params["code"].as_str() {
                Some(c) => c,
                None => return "Error: 'code' parameter is required".into(),
            };
            let timeout_ms = params["timeout"].as_u64().unwrap_or(30_000);

            let temp_dir = std::env::temp_dir();
            let temp_file = temp_dir.join(format!("agentic_rag_{}.py", std::process::id()));
            if let Err(e) = tokio::fs::write(&temp_file, code).await {
                return format!("Error writing temp file: {e}");
            }

            let python = find_python();
            let result = TokioCommand::new(python)
                .arg(&temp_file)
                .env("PYTHONIOENCODING", "utf-8")
                .stdout(Stdio::piped())
                .stderr(Stdio::piped())
                .output();

            let output =
                match tokio::time::timeout(std::time::Duration::from_millis(timeout_ms), result)
                    .await
                {
                    Ok(Ok(o)) => o,
                    Ok(Err(e)) => {
                        let _ = tokio::fs::remove_file(&temp_file).await;
                        return format!("Error: {e}");
                    }
                    Err(_) => {
                        let _ = tokio::fs::remove_file(&temp_file).await;
                        return format!("[Process killed after {timeout_ms}ms timeout]");
                    }
                };

            let _ = tokio::fs::remove_file(&temp_file).await;

            let stdout = decode_output(&output.stdout);
            let stderr = decode_output(&output.stderr);
            let mut out = String::new();
            if !stdout.is_empty() {
                out.push_str(&truncate(&stdout, 10_000));
            }
            if !stderr.is_empty() {
                out.push_str(&format!("\n[stderr]\n{}", truncate(&stderr, 10_000)));
            }
            out.push_str(&format!(
                "\n[exit code: {}]",
                output.status.code().unwrap_or(-1)
            ));
            out
        })
    }
}

// ── Web Search Tool ───────────────────────────────────────────────

pub fn web_search_tool(api_key: Arc<String>) -> Box<dyn Tool> {
    let client = reqwest::Client::builder()
        .connect_timeout(std::time::Duration::from_secs(10))
        .timeout(std::time::Duration::from_secs(30))
        .build()
        .expect("failed to build reqwest client");
    Box::new(WebSearchTool { api_key, client })
}

struct WebSearchTool {
    api_key: Arc<String>,
    client: reqwest::Client,
}

impl Tool for WebSearchTool {
    fn name(&self) -> &str {
        "web_search"
    }
    fn description(&self) -> &str {
        "Search the internet for up-to-date information. Returns web page results with titles, URLs, snippets, and summaries."
    }

    fn parameters_schema(&self) -> serde_json::Value {
        serde_json::json!({
            "type": "object",
            "properties": {
                "query": { "type": "string", "description": "The search query" },
                "summary": { "type": "boolean", "description": "Include summaries (default: true)" }
            },
            "required": ["query"]
        })
    }

    fn execute(
        &self,
        params: serde_json::Value,
    ) -> Pin<Box<dyn Future<Output = String> + Send + '_>> {
        let api_key = Arc::clone(&self.api_key);
        let client = self.client.clone();
        Box::pin(async move {
            let query = match params["query"].as_str() {
                Some(q) => q,
                None => return "Error: 'query' parameter is required".into(),
            };

            let resp = match client
                .post("https://api.bocha.cn/v1/web-search")
                .header("Authorization", format!("Bearer {api_key}"))
                .json(&serde_json::json!({ "query": query, "summary": true }))
                .send()
                .await
            {
                Ok(r) => r,
                Err(e) => return format!("Search request error: {e}"),
            };

            if !resp.status().is_success() {
                let status = resp.status();
                let text = resp.text().await.unwrap_or_default();
                return format!("Search API error ({status}): {text}");
            }

            let json: serde_json::Value = match resp.json().await {
                Ok(v) => v,
                Err(e) => return format!("Parse error: {e}"),
            };

            let pages = match json
                .get("data")
                .and_then(|d| d.get("webPages"))
                .and_then(|w| w.get("value"))
                .and_then(|v| v.as_array())
            {
                Some(arr) if !arr.is_empty() => arr,
                _ => return "No results found.".into(),
            };

            let total = json
                .get("data")
                .and_then(|d| d.get("webPages"))
                .and_then(|w| w.get("totalEstimatedMatches"))
                .and_then(|v| v.as_i64())
                .unwrap_or(pages.len() as i64);

            let mut output = format!("Found {total} result(s).\n\n");

            for (i, page) in pages.iter().enumerate() {
                output.push_str(&format!(
                    "[{}] {}\n",
                    i + 1,
                    page["name"].as_str().unwrap_or("Untitled")
                ));
                if let Some(url) = page["url"].as_str() {
                    output.push_str(&format!("    URL: {url}\n"));
                }
                if let Some(site) = page["siteName"].as_str() {
                    output.push_str(&format!("    Site: {site}\n"));
                }
                if let Some(date) = page["datePublished"].as_str() {
                    output.push_str(&format!("    Date: {date}\n"));
                }
                if let Some(snippet) = page["snippet"].as_str() {
                    output.push_str(&format!("    Snippet: {snippet}\n"));
                }
                if let Some(summary) = page["summary"].as_str() {
                    output.push_str(&format!("    Summary: {summary}\n"));
                }
                output.push('\n');
            }

            output
        })
    }
}

// ── Helpers ───────────────────────────────────────────────────────

fn decode_output(bytes: &[u8]) -> String {
    match std::str::from_utf8(bytes) {
        Ok(s) => s.to_owned(),
        Err(_) => {
            let (decoded, _, _) = encoding_rs::GBK.decode(bytes);
            decoded.into_owned()
        }
    }
}

fn truncate(s: &str, max: usize) -> String {
    if s.len() <= max {
        return s.to_owned();
    }
    let mut end = max;
    while !s.is_char_boundary(end) && end > 0 {
        end -= 1;
    }
    format!("{}... [output truncated]", &s[..end])
}
