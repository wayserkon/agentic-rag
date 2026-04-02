use anyhow::Context;

pub struct Config {
    pub llm_base_url: String,
    pub llm_api_key: String,
    pub llm_model: String,
    pub bocha_api_key: String,
    pub max_iterations: usize,
    #[allow(dead_code)]
    pub tool_timeout_ms: u64,
}

impl Config {
    pub fn from_env() -> anyhow::Result<Self> {
        let llm_api_key = std::env::var("LLM_API_KEY").context("LLM_API_KEY must be set")?;

        Ok(Self {
            llm_base_url: std::env::var("LLM_BASE_URL")
                .unwrap_or_else(|_| "https://api.openai.com/v1".into()),
            llm_api_key,
            llm_model: std::env::var("LLM_MODEL").unwrap_or_else(|_| "gpt-4o".into()),
            bocha_api_key: std::env::var("BOCHA_API_KEY").unwrap_or_default(),
            max_iterations: std::env::var("MAX_AGENT_ITERATIONS")
                .ok()
                .and_then(|s| s.parse().ok())
                .unwrap_or(15),
            tool_timeout_ms: std::env::var("TOOL_TIMEOUT_MS")
                .ok()
                .and_then(|s| s.parse().ok())
                .unwrap_or(30000),
        })
    }
}
