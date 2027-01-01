import test from "node:test";
import assert from "node:assert/strict";
import { makeTranslator } from "../ui/js/i18n.js";

const en = {
  "view.forecast.title": "Forecast",
  "canvas.deadline": "deadline",
  "empty.value": "",
};
const tr = {
  "view.forecast.title": "Tahmin",
  "empty.value": "",
};

test("the selected locale wins", () => {
  const t = makeTranslator(en, tr, "tr");
  assert.equal(t("view.forecast.title"), "Tahmin");
});

test("a missing locale key falls back to English", () => {
  const t = makeTranslator(en, tr, "tr");
  assert.equal(t("canvas.deadline"), "deadline");
});

test("a missing key falls back to caller text", () => {
  const t = makeTranslator(en, tr, "tr");
  assert.equal(t("missing.key", "fallback"), "fallback");
});

test("a missing key and no fallback returns the key, never undefined", () => {
  const t = makeTranslator(en, tr, "tr");
  assert.equal(t("missing.key"), "missing.key");
});

test("an empty translation is treated as missing", () => {
  const t = makeTranslator(en, tr, "tr");
  assert.equal(t("empty.value", "fallback"), "fallback");
});

test("an explicit empty fallback stays empty", () => {
  const t = makeTranslator(en, tr, "tr");
  assert.equal(t("missing.key", ""), "");
});
