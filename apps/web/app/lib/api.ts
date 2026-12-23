"use client";

const API_BASE = "/api/v1";
let cachedToken: string | null = null;

export async function getToken(): Promise<string> {
  if (cachedToken) return cachedToken;
  const stored = typeof window !== "undefined" ? window.localStorage.getItem("sl-token") : null;
  if (stored) {
    cachedToken = stored;
    return stored;
  }
  const res = await fetch(`${API_BASE}/bootstrap`);
  if (!res.ok) throw new Error("无法连接本地后端");
  const data = await res.json();
  cachedToken = data.token;
  window.localStorage.setItem("sl-token", data.token);
  return data.token;
}

async function headers(write: boolean): Promise<Record<string, string>> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (write) h["X-SignalLens-Token"] = await getToken();
  return h;
}

export async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`请求失败 ${res.status}`);
  return res.json() as Promise<T>;
}

export async function apiSend<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: await headers(true),
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${method} ${path} 失败 ${res.status}: ${text.slice(0, 200)}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export async function downloadFile(path: string, filename: string): Promise<void> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "X-SignalLens-Token": await getToken() },
  });
  if (!res.ok) throw new Error(`导出失败 ${res.status}`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export interface RunSummary {
  id: number;
  mode: string;
  run_kind: string;
  status: string;
  stage: string;
  progress: Record<string, unknown>;
  counts: { opportunities?: number; evidences?: number; unresolved_leads?: number };
  warnings: string[];
  error_code?: string | null;
  created_at?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  provider_status?: Record<string, unknown>;
  icp_name?: string;
  offer?: string;
  keywords?: string[];
  signal_types?: string[];
  industry_filter?: { scheme?: string; version?: string; include?: string[] };
  time_window_days?: number | null;
  enrichment?: Record<string, boolean>;
}

export interface OpportunityItem {
  id: number;
  company_id: number;
  company_name: string;
  domain: string | null;
  total_score: number | null;
  fit_score: number | null;
  trigger_score: number | null;
  confidence: number | null;
  buying_stage: string;
  partial_score: boolean;
  generated_by: string;
  main_contact: {
    name: string | null;
    title: string | null;
    email: string | null;
    phone: string | null;
  } | null;
  signal_types?: string[];
  evidence_count?: number;
  industry?: { scheme: string; version: string; code: string; name: string } | null;
}

export interface OpportunityListResponse {
  items: OpportunityItem[];
  total: number;
  next_offset: number | null;
  next_cursor: string | null;
}

export interface OpportunityFacets {
  total: number;
  by_stage: Record<string, number>;
  by_signal: Record<string, number>;
  dimension_available: Record<string, { count: number; ratio: number }>;
  partial_score_count: number;
  confidence_median: number | null;
  evidence_count: number;
}

export interface OpportunityDetail {
  id: number;
  run_id: number;
  company: { id: number; name: string; domain: string | null };
  scores: {
    total: number | null;
    fit: number | null;
    trigger: number | null;
    confidence: number | null;
    partial_score: boolean;
    score_version: string;
  };
  buying_stage: string;
  dimension_scores?: Record<string, { score: number; max: number; reasons: string[]; available: boolean }>;
  rationale: string;
  generated_by: string;
  recommended_next_action: string;
  evidences: Array<{
    id: number;
    source_url: string;
    fetched_at: string | null;
    content_hash: string;
    raw_excerpt: string;
    verification: string;
    provenance: string;
  }>;
  signals: Array<{
    id: number;
    signal_type: string;
    published_at: string | null;
    attributes: Record<string, unknown>;
    evidence_refs?: Array<{ evidence_id: number; quote: string }>;
  }>;
  contacts: Array<{
    name: string;
    title: string | null;
    verification: string;
    is_stale: boolean;
    source_url: string;
    points: Array<{ kind: string; value: string; scope: string; source_url: string; fetched_at: string | null }>;
  }>;
  feedback?: Array<{ id: number; label: string; comment: string; created_at: string | null }>;
}

export interface CompanyTimeline {
  signals: Array<{ id: number; signal_type: string; published_at: string | null; attributes: Record<string, unknown> }>;
  evidences: Array<{ id: number; source_url: string; fetched_at: string | null; verification: string }>;
}

export interface RunPage {
  items: RunSummary[];
  total: number;
  next_offset: number | null;
}

export interface ScheduleItem {
  id: number;
  name: string;
  cron: string | null;
  interval_seconds: number | null;
  timezone: string;
  mode: string;
  enabled: boolean;
  next_run_at: string | null;
  last_run_id: number | null;
}

export interface SettingsSecretState {
  configured: boolean;
  hint: string;
}

export interface ProviderStatus {
  name: string;
  tier: string;
  terms_status: string;
  terms_url: string;
  requires_key: boolean;
  key_field: string;
  key_configured: boolean;
  allowed: boolean;
  deny_reason: string;
  in_order: boolean;
}

export interface SettingsView {
  version: number;
  values: Record<string, string | number | boolean>;
  secrets: Record<string, SettingsSecretState>;
  readonly: Record<string, string | number | boolean>;
  providers: ProviderStatus[];
  overridden: string[];
  sections: Record<string, string[]>;
}

export interface SettingsTestResult {
  ok: boolean;
  latency_ms: number;
  detail: string;
}
