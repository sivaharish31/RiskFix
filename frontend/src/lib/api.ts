export type MemoryItem = {
  id: string;
  text: string;
  type?: string;
  createdAt: string;
  sourceDocument?: string;
  tags?: string[];
};

export type ChatResponse = {
  answer: string;
  usedMemory: boolean;
  memoriesUsed: MemoryItem[];
  records?: unknown[];
  latencyMs?: number;
};

export type CompareChatResponse = {
  question: string;
  withMemory: ChatResponse;
  withoutMemory: ChatResponse;
};

export async function compareChat(
  question: string
): Promise<CompareChatResponse> {
  const API_URL =
    import.meta.env.VITE_API_URL ?? "http://localhost:8080";

  const response = await fetch(`${API_URL}/api/chat/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question })
  });

  if (!response.ok) {
    throw new Error(`Comparison failed (${response.status})`);
  }

  return response.json();
}