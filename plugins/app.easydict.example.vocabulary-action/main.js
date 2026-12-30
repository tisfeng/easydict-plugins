/// <reference path="../../schema/easydict.d.ts" />

/**
 * @typedef {{
 *   word: string;
 *   translation: string;
 *   from?: string;
 *   to?: string;
 *   savedAt: string;
 * }} SavedWordEntry
 */

/** @type {import("../../schema/easydict.d.ts").ActionHandler} */
async function saveToVocabulary(context) {
  const word = context.text.trim();
  if (!word) {
    await easydict.ui.showToast("Nothing to save.", "warning");
    return;
  }

  const translation = context.result?.text?.trim() || "";
  const maxEntries = easydict.options.getNumber("maxEntries") ?? 200;

  /** @type {SavedWordEntry[]} */
  const existing = (await easydict.storage.get("wordbook")) || [];
  const filtered = existing.filter(
    (item) => item.word.toLowerCase() !== word.toLowerCase()
  );

  filtered.unshift({
    word,
    translation,
    from: context.from,
    to: context.to,
    savedAt: new Date().toISOString(),
  });

  const updated = filtered.slice(0, maxEntries);
  await easydict.storage.set("wordbook", updated);

  easydict.log.info("Saved word to plugin wordbook", {
    word,
    totalCount: updated.length,
  });

  await easydict.ui.showToast(
    `Saved "${word}" (${updated.length} words)`,
    "success"
  );
}
