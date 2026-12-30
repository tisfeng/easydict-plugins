/// <reference path="../../schema/easydict.d.ts" />

async function translate(query) {
  const appId = easydict.options.getString("appId")?.trim();
  if (!appId) {
    throw new Error("Missing required App ID option.");
  }

  const timestamp = String(Math.floor(Date.now() / 1000));
  const payload = JSON.stringify({
    text: query.text,
    from: query.from,
    to: query.to,
  });

  // Compute HMAC-SHA256 on the host using the Keychain secret reference so plaintext never enters JS.
  const canonicalMessage = `${appId}\n${timestamp}\n${payload}`;
  const signature = await easydict.crypto.hmacSha256(
    { secretRef: "apiSecret" },
    canonicalMessage,
    "hex"
  );

  const response = await fetch("https://api.example.com/v1/signed-translate", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-App-Id": appId,
      "X-Timestamp": timestamp,
      "X-Signature": signature,
    },
    body: payload,
    timeoutMs: 15000,
    signal: query.signal,
  });

  if (!response.ok) {
    const detail = (await response.text()).slice(0, 200);
    easydict.log.error("Signed translator request failed", {
      status: response.status,
      detail,
    });
    throw new Error(`Signed translation failed (HTTP ${response.status}): ${detail || response.statusText}`);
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
