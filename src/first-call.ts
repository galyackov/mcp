import Anthropic from "@anthropic-ai/sdk";

const client = new Anthropic();

const response = await client.messages.create({
  model: "claude-haiku-5-5",
  max_tokens: 1024,
  messages: [
    { role: "user", content: "app for a pregnant woman to follow her baby's development" },
  ],
});

console.log(JSON.stringify(response, null, 2));

if (response.stop_reason === "max_tokens") {
  console.warn(
    `WARNING: answer was cut off at max_tokens (${response.usage.output_tokens} tokens). Raise max_tokens or ask for a shorter answer.`,
  );
  process.exitCode = 1;
}
