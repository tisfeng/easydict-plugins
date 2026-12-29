/// <reference path="../../easydict.d.ts" />

async function* translate(query) {
  const model = easydict.options.getString("model")?.trim() || "qwen2.5:7b";
  const systemPrompt =
    easydict.options.getString("systemPrompt")?.trim() ||
    "Translate accurately and concisely. Return only the translated text.";

  const prompt = `Translate the following text from ${query.from} to ${query.to}:\n\n${query.text}`;

  const stream = easydict.http.stream("http://127.0.0.1:11434/api/generate", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model,
      system: systemPrompt,
      prompt,
      stream: true,
    }),
    timeoutMs: 60000,
    signal: query.signal,
  });

  let buffer = "";

  for await (const chunk of stream) {
    buffer += chunk;
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) {
        continue;
      }
      /** @type {{ response?: string; done?: boolean }} */
      const event = JSON.parse(line);
      if (typeof event.response === "string" && event.response.length > 0) {
        yield { delta: event.response };
      }
    }
  }

  const trailing = buffer.trim();
  if (trailing) {
    /** @type {{ response?: string }} */
    const event = JSON.parse(trailing);
    if (typeof event.response === "string" && event.response.length > 0) {
      yield { delta: event.response };
    }
  }
}
