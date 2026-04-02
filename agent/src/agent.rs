use colored::*;

use crate::llm::LlmClient;
use crate::tools::ToolRegistry;
use crate::types::Message;

pub const SYSTEM_PROMPT: &str = r#"You are an intelligent research assistant with access to the following tools:

1. **bash** - Execute shell commands. Use this for file operations, data processing, or any task that requires a command-line tool.
2. **python** - Execute Python code. Use this for calculations, data analysis, or any task that requires programming.
3. **web_search** - Search the internet for up-to-date information. Use this when you need current data, facts, or knowledge that may not be in your training data.

For each user query, follow this process:
- **THINK**: Analyze the query and decide what information or action you need.
- **ACT**: Use a tool to gather information or perform a computation.
- **OBSERVE**: Review the tool's output.
- Repeat THINK -> ACT -> OBSERVE until you have enough information to answer.

When you have a complete answer, respond directly to the user without calling any more tools. Answer in the same language the user used to ask the question."#;

pub struct ReactAgent {
    llm: LlmClient,
    tools: ToolRegistry,
    max_iterations: usize,
}

impl ReactAgent {
    pub fn new(llm: LlmClient, tools: ToolRegistry, max_iterations: usize) -> Self {
        Self {
            llm,
            tools,
            max_iterations,
        }
    }

    pub async fn run(&self, messages: &mut Vec<Message>) -> anyhow::Result<String> {
        let openai_tools = self.tools.to_openai_tools();
        let tools_opt = if openai_tools.is_empty() {
            None
        } else {
            Some(openai_tools.as_slice())
        };

        for i in 0..self.max_iterations {
            eprintln!(
                "{}",
                format!("  Thinking (iteration {})...", i)
                    .bright_blue()
                    .dimmed()
            );

            let mut assistant_msg = self.llm.chat_completion(messages, tools_opt).await?;
            let tool_calls = std::mem::take(&mut assistant_msg.tool_calls);
            let content = assistant_msg.content.take();
            messages.push(assistant_msg);

            match &tool_calls {
                Some(tc) if !tc.is_empty() => {}
                _ => {
                    let text = content.unwrap_or_default();
                    return Ok(text);
                }
            }

            // Execute tool calls
            for tc in tool_calls.unwrap() {
                let tool_name = tc.function.name.clone();
                let args: serde_json::Value =
                    serde_json::from_str(&tc.function.arguments).unwrap_or(serde_json::json!({}));

                let icon = match tool_name.as_str() {
                    "bash" => ">$",
                    "python" => ">>>",
                    "web_search" => "\u{1F50D}",
                    _ => "#",
                };
                eprintln!("  {} {}", icon.yellow(), tool_name.yellow().bold());
                let args_str = serde_json::to_string_pretty(&args).unwrap_or_default();
                for line in args_str.lines().take(5) {
                    eprintln!("    {}", line.dimmed());
                }

                let result = match self.tools.get(&tool_name) {
                    Some(tool) => tool.execute(args).await,
                    None => format!("Error: Unknown tool \"{tool_name}\""),
                };

                // Print result preview
                let preview: String = result.chars().take(200).collect();
                for line in preview.lines().take(3) {
                    eprintln!("    {}", line.dimmed());
                }
                if result.len() > 200 || result.lines().count() > 3 {
                    eprintln!("    {}", "...".dimmed());
                }

                messages.push(Message::tool_result(tc.id, result));
            }
        }

        // Max iterations — ask LLM to summarize
        eprintln!(
            "{}",
            "Max iterations reached, summarizing...".bright_yellow()
        );
        messages.push(Message::user(
            "You have reached the maximum number of reasoning steps. Based on all the information you have gathered so far, please provide your best answer to the original question now. Do not call any more tools.",
        ));

        let mut summary_msg = self.llm.chat_completion(messages, None).await?;
        let text = summary_msg.content.take().unwrap_or_default();
        messages.push(summary_msg);
        Ok(text)
    }
}
