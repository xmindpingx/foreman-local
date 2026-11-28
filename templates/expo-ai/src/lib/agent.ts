import { createOpenAI } from "@ai-sdk/openai";
import { stepCountIs, tool, ToolLoopAgent } from "ai";
import { z } from "zod";

// Client-only: the key is read from EXPO_PUBLIC_OPENAI_API_KEY and ends up inside the app bundle.
// Use it for personal or development builds only; it is not a secret once shipped.
const openai = createOpenAI({ apiKey: process.env.EXPO_PUBLIC_OPENAI_API_KEY });

export const chatAgent = new ToolLoopAgent({
  model: openai("gpt-4o"),
  // https://ai-sdk.dev/docs/getting-started/expo#enabling-multi-step-tool-calls
  stopWhen: stepCountIs(5),
  tools: {
    // Demo data: the temperature is random, not a real forecast.
    weather: tool({
      description: "Get the weather in a location (fahrenheit)",
      inputSchema: z.object({
        location: z.string().describe("The location to get the weather for"),
      }),
      async execute({ location }) {
        const temperature = Math.round(Math.random() * (90 - 32) + 32);
        return { location, temperature };
      },
    }),

    convertFahrenheitToCelsius: tool({
      description: "Convert a temperature in fahrenheit to celsius",
      inputSchema: z.object({
        temperature: z
          .number()
          .describe("The temperature in fahrenheit to convert"),
      }),
      async execute({ temperature }) {
        const celsius = Math.round((temperature - 32) * (5 / 9));
        return { temperature, celsius };
      },
    }),
  },
});
