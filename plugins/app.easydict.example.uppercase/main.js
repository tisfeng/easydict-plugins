/// <reference path="../../schema/easydict.d.ts" />

async function translate(query) {
  return {
    text: query.text.trim().toUpperCase(),
  };
}
