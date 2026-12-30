/// <reference path="../../schema/easydict.d.ts" />

async function translate(query) {
  const word = query.text.trim();
  if (!word) {
    return { text: "" };
  }

  const maxExamples = easydict.options.getNumber("maxExamples") ?? 2;
  const endpoint = new URL(
    `/api/v2/entries/en/${encodeURIComponent(word)}`,
    "https://api.dictionaryapi.dev"
  );

  const response = await fetch(endpoint.toString(), {
    method: "GET",
    timeoutMs: 10000,
    signal: query.signal,
  });

  if (response.status === 404) {
    return {
      text: `No dictionary entry found for "${word}".`,
    };
  }

  if (!response.ok) {
    throw new Error(`Dictionary request failed (HTTP ${response.status})`);
  }

  /**
   * @type {Array<{
   *   word?: string;
   *   phonetics?: Array<{ text?: string; audio?: string }>;
   *   meanings?: Array<{
   *     partOfSpeech?: string;
   *     definitions?: Array<{ definition?: string; example?: string }>;
   *     synonyms?: string[];
   *     antonyms?: string[];
   *   }>;
   * }>}
   */
  const entries = await response.json();
  const entry = Array.isArray(entries) ? entries[0] : undefined;
  if (!entry) {
    return { text: `No dictionary entry found for "${word}".` };
  }

  const phonetics = (entry.phonetics || [])
    .map((p) => ({
      text: typeof p.text === "string" ? p.text.trim().replace(/^\/+|\/+$/g, "") : "",
      audioUrl: p.audio && p.audio.startsWith("https://") ? p.audio : undefined,
    }))
    .filter((p) => p.text.length > 0);

  const definitions = (entry.meanings || []).map((meaning) => {
    const defs = meaning.definitions || [];
    const examples = defs
      .map((d) => d.example)
      .filter((ex) => typeof ex === "string" && ex.length > 0)
      .slice(0, maxExamples);

    return {
      partOfSpeech: meaning.partOfSpeech,
      meanings: defs
        .map((d) => d.definition)
        .filter((def) => typeof def === "string" && def.length > 0),
      examples: examples.length > 0 ? examples : undefined,
    };
  });

  const forms = [];
  if (entry.word && entry.word.toLowerCase() !== word.toLowerCase()) {
    forms.push({ name: "lemma", value: entry.word });
  }

  const primaryMeaning = definitions[0]?.meanings[0] || word;

  return {
    text: primaryMeaning,
    detectedLanguage: "en",
    dictionary: {
      word: entry.word || word,
      phonetics: phonetics.length > 0 ? phonetics : undefined,
      definitions: definitions.length > 0 ? definitions : undefined,
      forms: forms.length > 0 ? forms : undefined,
    },
  };
}
