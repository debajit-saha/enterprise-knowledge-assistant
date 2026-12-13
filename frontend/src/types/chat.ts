export interface ChatRequest {
  question: string;
  conversation_id?: string | null;
}

export interface Source {
  file_name: string | null;
  page_number: number | null;
  chunk_number: number | null;
}

export type Intent = "DOCUMENT" | "MEMORY" | "MIXED" | "GENERAL";

export interface ChatResponse {
  question: string;
  intent: Intent;
  rewritten_query: string | null;
  answer: string;
  contexts: string[];
  sources: Source[];
  retrieval_metrics: Record<string, number | boolean>;
  response_metrics: Record<string, number | boolean>;
  rag_metrics: Record<string, number | boolean>;
  conversation_id: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  result?: ChatResponse;
}
