// 设置页纯函数辅助（可被 vitest 单测）

export type SettingDraft = Record<string, string | boolean>;

export const NUMERIC_SETTING_FIELDS = new Set([
  "llm_request_timeout_seconds",
  "search_max_queries_per_run",
  "search_max_results_per_query",
  "http_cache_ttl_seconds",
  "http_min_interval_seconds",
  "run_hard_timeout_seconds",
  "export_max_rows",
  "webhook_timeout_seconds",
  "webhook_max_attempts",
]);

export const BOOLEAN_SETTING_FIELDS = new Set(["allow_unreviewed_tier1"]);

/** 把 SettingsView.values 转成表单草稿（数字→字符串，布尔保留）。 */
export function toDraft(values: Record<string, string | number | boolean>): SettingDraft {
  const draft: SettingDraft = {};
  for (const [key, value] of Object.entries(values)) {
    draft[key] = typeof value === "boolean" ? value : String(value);
  }
  return draft;
}

/** 计算与初始值不同的字段名列表。 */
export function dirtyValueFields(initial: SettingDraft, draft: SettingDraft): string[] {
  const keys = new Set([...Object.keys(initial), ...Object.keys(draft)]);
  const dirty: string[] = [];
  for (const key of keys) {
    if (String(initial[key]) !== String(draft[key])) dirty.push(key);
  }
  return dirty;
}

/** 把草稿里改动的字段转换为 PUT /settings 的 values 负载；数字非法返回 error 字段名。 */
export function buildValuesPayload(
  draft: SettingDraft,
  dirty: string[],
): { values: Record<string, string | number | boolean>; error: string | null } {
  const values: Record<string, string | number | boolean> = {};
  for (const field of dirty) {
    const raw = draft[field];
    if (BOOLEAN_SETTING_FIELDS.has(field)) {
      values[field] = Boolean(raw);
    } else if (NUMERIC_SETTING_FIELDS.has(field)) {
      const text = String(raw).trim();
      const num = Number(text);
      if (text === "" || Number.isNaN(num)) {
        return { values: {}, error: field };
      }
      values[field] = field === "http_min_interval_seconds" ? num : Math.trunc(num);
    } else {
      values[field] = String(raw).trim();
    }
  }
  return { values, error: null };
}

/** 在顺序列表中启用/停用某来源（停用=移除；启用=追加到末尾）。 */
export function toggleSource(order: string[], name: string, enabled: boolean): string[] {
  if (enabled) {
    if (order.includes(name)) return order;
    return [...order, name];
  }
  return order.filter((item) => item !== name);
}

/** 上下移动一个来源（delta = -1 上移 / +1 下移）；越界不变。 */
export function moveSource(order: string[], name: string, delta: number): string[] {
  const index = order.indexOf(name);
  if (index < 0) return order;
  const target = index + delta;
  if (target < 0 || target >= order.length) return order;
  const copy = [...order];
  [copy[index], copy[target]] = [copy[target], copy[index]];
  return copy;
}
