mod agent;
mod config;
mod llm;
mod tools;
mod types;

use std::io::{self, Write};
use std::sync::Arc;

use colored::*;

use crate::agent::ReactAgent;
use crate::config::Config;
use crate::llm::LlmClient;
use crate::tools::ToolRegistry;
use crate::types::Message;

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    dotenvy::dotenv().ok();
    let config = Config::from_env()?;

    let llm = LlmClient::new(config.llm_base_url, config.llm_api_key, config.llm_model);

    let mut registry = ToolRegistry::new();
    registry.register(tools::bash_tool());
    registry.register(tools::python_tool());
    if !config.bocha_api_key.is_empty() {
        registry.register(tools::web_search_tool(Arc::new(config.bocha_api_key)));
    }

    let agent = ReactAgent::new(llm, registry, config.max_iterations);

    println!("{}", "Agentic RAG CLI".bright_cyan().bold());
    println!(
        "{}",
        "Type your question (or 'exit' to quit, 'clear' to reset)".dimmed()
    );
    println!();

    let mut messages = vec![Message::system(agent::SYSTEM_PROMPT)];

    loop {
        print!("{}", "> ".bright_green());
        io::stdout().flush()?;

        let mut input = String::new();
        io::stdin().read_line(&mut input)?;
        let input = input.trim();

        if input.is_empty() {
            continue;
        }
        if input == "exit" || input == "quit" {
            break;
        }
        if input == "clear" {
            messages.clear();
            messages.push(Message::system(agent::SYSTEM_PROMPT));
            println!("{}", "Conversation cleared.".dimmed());
            println!();
            continue;
        }

        messages.push(Message::user(input));
        types::trim_messages(&mut messages, 20);

        match agent.run(&mut messages).await {
            Ok(content) => {
                println!();
                println!("{}", content.bright_white());
                println!();
            }
            Err(e) => {
                eprintln!("{} {}", "Error:".bright_red(), e);
                // Remove the failed user message so the conversation can continue
                if messages.last().map(|m| m.role.as_str()) == Some("user") {
                    messages.pop();
                }
                println!();
            }
        }
    }

    Ok(())
}
