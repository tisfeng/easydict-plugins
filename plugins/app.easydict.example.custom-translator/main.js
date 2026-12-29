/// <reference path="../../easydict.d.ts" />

async function translate(query) {
  const tone = easydict.options.getString("tone") || "neutral";
  const preserveFormatting = easydict.options.getBoolean("preserveFormatting") !== false;

  const response = await fetch("https://api.example.com/v1/translate", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      text: query.text,
      sourceLanguage: query.from,
      targetLanguage: query.to,
      tone,
      preserveFormatting,
    }),
    auth: {
      type: "bearer",
      secret: "apiKey",
    },
    timeoutMs: 15000,
    signal: query.signal,
  });

  if (!response.ok) {
    const detail = (await response.text()).slice(0, 200);
    easydict.log.error("Custom translator request failed", {
      status: response.status,
      detail,
    });
    throw new Error(`Translation failed (HTTP ${response.status}): ${detail || response.statusText}`);
  }

  /** @type {{ translatedText?: string; detectedLanguage?: string }} */
  const data = await response.json();
  if (!data || typeof data.translatedText !== "string") {
    throw new Error("Invalid response payload: missing translatedText");
  }

  return {
    text: data.translatedText,
    detectedLanguage: data.detectedLanguage,
  };
}
