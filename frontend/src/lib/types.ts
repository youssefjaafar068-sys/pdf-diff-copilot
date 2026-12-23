export type ProviderId = "openai" | "google" | "anthropic";

export interface ProviderInfo {
  label: string;
  base_url: string;
  default_model: string;
  default_vision_model: string;
}

export interface ModelSettings {
  provider: ProviderId;
  apiKey: string;
  model: string;
  baseUrl: string;
}

export interface HealthResponse {
  status: string;
  version: string;
  provider: ProviderId;
  key_source: "env" | "request";
  model: string;
  vision_model: string;
  llm_available: boolean;
  base_url: string;
  vision_base_url: string;
  providers: Record<ProviderId, ProviderInfo>;
}

export interface CostSummary {
  prompt_tokens: number;
  cached_tokens: number;
  completion_tokens: number;
  cost_usd: number;
  model: string;
  prices: {
    input_per_1m: number;
    cached_input_per_1m: number;
    output_per_1m: number;
  };
}

export interface DocumentPayload {
  id: string;
  filename: string;
  sha256: string;
  size_bytes: number;
  page_count: number;
  processed_pages: number;
  word_count: number;
  has_text: boolean;
  status: "processing" | "ready" | "error";
  error: string | null;
  created_at: string;
}

export interface PageInfo {
  page_number: number;
  word_count: number;
  has_images: boolean;
  has_ocr: boolean;
  text_length: number;
}

export interface DocumentDetail extends DocumentPayload {
  pages: PageInfo[];
}

export interface UploadResponse {
  duplicate: boolean;
  message?: string;
  document: DocumentPayload;
}

export interface PageTextResponse {
  page_number: number;
  text: string;
  ocr_text: string | null;
  tables: Array<{ header: string[]; rows: string[][]; row_count: number; col_count: number }>;
  word_count: number;
}

export interface Usage {
  prompt_tokens: number;
  cached_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface Entities {
  names: string[];
  organizations: string[];
  amounts: string[];
  dates: string[];
  clauses: string[];
}

export interface AnalysisResponse {
  summary: string;
  entities: Entities;
  truncated: boolean;
  usage: Usage;
  cost_usd: number;
}

export interface ChatMessage {
  id?: number;
  role: "user" | "assistant";
  content: string;
  citations?: number[];
  prompt_tokens?: number;
  cached_tokens?: number;
  completion_tokens?: number;
  cost_usd?: number;
  model?: string;
}

export interface SessionDetail {
  id: string;
  mode: string;
  document_id: string;
  document2_id: string | null;
  messages: ChatMessage[];
}

export interface DiffItem {
  type: "added" | "removed" | "modified";
  old_text: string;
  new_text: string;
  impact: "high" | "medium" | "low";
  reason: string;
  section: string;
}

export interface CompareSummary {
  sections_total: number;
  sections_added: number;
  sections_removed: number;
  sections_modified: number;
  sections_same: number;
  changes_total: number;
  table_changes: number;
  impact_high: number;
  impact_medium: number;
  impact_low: number;
}

export interface Comparison {
  sections: Array<Record<string, unknown>>;
  diffs: DiffItem[];
  table_diffs: DiffItem[];
  summary: CompareSummary;
}

export interface CompareResponse {
  document_a: DocumentPayload;
  document_b: DocumentPayload;
  comparison: Comparison;
  semantic_summary: string;
  usage: (Usage & { cost_usd: number }) | null;
}

export interface ExportReportResponse {
  format: "markdown" | "html";
  filename: string;
  content: string;
}
