import { describe, expect, it } from "vitest";

import { buildValuesPayload, dirtyValueFields, moveSource, toDraft, toggleSource } from "../../app/lib/settings-form";

describe("settings form helpers", () => {
  it("toDraft stringifies numbers and keeps booleans", () => {
    const draft = toDraft({ export_max_rows: 10000, allow_unreviewed_tier1: false, deepseek_model: "deepseek-chat" });
    expect(draft).toEqual({ export_max_rows: "10000", allow_unreviewed_tier1: false, deepseek_model: "deepseek-chat" });
  });

  it("dirtyValueFields finds changed fields", () => {
    const initial = { deepseek_model: "a", search_max_queries_per_run: "8" };
    const draft = { deepseek_model: "b", search_max_queries_per_run: "8" };
    expect(dirtyValueFields(initial, draft)).toEqual(["deepseek_model"]);
  });

  it("buildValuesPayload converts numbers and booleans", () => {
    const draft = { export_max_rows: " 1234 ", allow_unreviewed_tier1: true, deepseek_model: " m ", http_min_interval_seconds: "0.25" };
    const built = buildValuesPayload(draft, ["export_max_rows", "allow_unreviewed_tier1", "deepseek_model", "http_min_interval_seconds"]);
    expect(built.error).toBeNull();
    expect(built.values).toEqual({ export_max_rows: 1234, allow_unreviewed_tier1: true, deepseek_model: "m", http_min_interval_seconds: 0.25 });
  });

  it("buildValuesPayload reports invalid numbers", () => {
    const built = buildValuesPayload({ export_max_rows: "abc" }, ["export_max_rows"]);
    expect(built.error).toBe("export_max_rows");
  });

  it("toggleSource adds to the end and removes", () => {
    expect(toggleSource(["cninfo"], "tavily", true)).toEqual(["cninfo", "tavily"]);
    expect(toggleSource(["cninfo", "tavily"], "tavily", true)).toEqual(["cninfo", "tavily"]);
    expect(toggleSource(["cninfo", "tavily"], "cninfo", false)).toEqual(["tavily"]);
  });

  it("moveSource swaps within bounds", () => {
    expect(moveSource(["a", "b", "c"], "b", -1)).toEqual(["b", "a", "c"]);
    expect(moveSource(["a", "b", "c"], "b", 1)).toEqual(["a", "c", "b"]);
    expect(moveSource(["a", "b"], "a", -1)).toEqual(["a", "b"]);
    expect(moveSource(["a", "b"], "b", 1)).toEqual(["a", "b"]);
  });
});
