import Anthropic from "@anthropic-ai/sdk";

const client = new Anthropic();

const tools: Anthropic.Tool[] = [
  {
    name: "add_table",
    description: "Add one database table to the app spec. Call once per table.",
    input_schema: {
      type: "object",
      properties: {
        name: { type: "string", description: "Table name, lowercase plural, e.g. 'students'" },
        columns: {
          type: "array",
          items: {
            type: "object",
            properties: {
              name: { type: "string" },
              type: { type: "string", enum: ["text", "number", "date", "boolean", "money", "reference"] },
              required: { type: "boolean" },
              references: { type: "string", description: "Only for type 'reference': the table it points to" },
            },
            required: ["name", "type", "required"],
          },
        },
      },
      required: ["name", "columns"],
    },
  },
  {
    name: "add_page",
    description: "Add one page (screen) to the app spec. Call once per page.",
    input_schema: {
      type: "object",
      properties: {
        name: { type: "string", description: "Page name, e.g. 'Book a lesson'" },
        audience: { type: "string", enum: ["owner", "customer"] },
        table: { type: "string", description: "The main table this page shows or edits" },
        purpose: { type: "string", description: "One sentence: what the user does here" },
      },
      required: ["name", "audience", "purpose"],
    },
  },
  {
    name: "add_payment",
    description: "Add one thing the business charges for. Call once per price.",
    input_schema: {
      type: "object",
      properties: {
        name: { type: "string", description: "What is charged, e.g. 'Piano lesson'" },
        amount: { type: "number", description: "Price in currency units, e.g. 40" },
        currency: { type: "string", description: "ISO code, e.g. 'USD'" },
        billing: { type: "string", enum: ["one_time", "per_unit", "monthly"] },
        table: { type: "string", description: "The table whose rows are paid for, e.g. 'lessons'" },
      },
      required: ["name", "amount", "currency", "billing"],
    },
  },
];

const system = `You turn a small business idea into a simple app spec.
Build the spec only by calling the tools: add_table, add_page, add_payment.
Keep it small: only what the business needs to run. Do not invent prices the user did not give.`;

const idea = "I teach piano, $40 a lesson";

const response = await client.messages.create({
  model: "claude-haiku-5-5",
  max_tokens: 2048,
  system,
  tools,
  messages: [{ role: "user", content: idea }],
});

console.log("stop_reason:", response.stop_reason);
console.log(JSON.stringify(response.content, null, 2));
console.log("usage:", response.usage.input_tokens, "in /", response.usage.output_tokens, "out");
