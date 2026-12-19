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

export type RemediationRisk = {
  findingCode: string;
  controlCode: string;
  controlName: string | null;
  claimedStatus: string;
  evidenceStatus: string;
  lastVerifiedAt: string | null;
  monthsSinceVerified: number | null;
  riskLevel: "HIGH" | "MEDIUM" | "LOW";
  reason: string;
  recurredAs: string | null;
};

export type RemediationResponse = {
  generatedAt: string | null;
  staleAfterMonths: number;
  atRisk: RemediationRisk[];
};

export async function getRemediationRisks(): Promise<RemediationResponse> {
  const API_URL =
    import.meta.env.VITE_API_URL ?? "http://localhost:8080";

  const response = await fetch(
    `${API_URL}/api/risk/remediation`
  );

  if (!response.ok) {
    throw new Error(`Remediation request failed (${response.status})`);
  }

  return response.json();
}

export type ReadinessControl = {
  controlCode: string;
  controlName: string | null;
  riskLevel: "HIGH" | "MEDIUM" | "LOW";
  rationale: string;
  evidenceGap: string;
  predictedRecurrence: boolean;
};

export type ReadinessResponse = {
  targetYear: number;
  summary: string;
  controls: ReadinessControl[];
  basedOn: MemoryItem[];
  generatedAt: string | null;
};

export async function getReadiness(
  targetYear = 2027
): Promise<ReadinessResponse> {
  const API_URL =
    import.meta.env.VITE_API_URL ?? "http://localhost:8080";

  const response = await fetch(
    `${API_URL}/api/readiness?targetYear=${targetYear}`
  );

  if (!response.ok) {
    throw new Error(`Readiness request failed (${response.status})`);
  }

  return response.json();
}
// F1 — Risk Memory / Mental Model

export type MentalModel = {
  id: string;
  name: string;
  sourceQuery: string;
  content: string;
  contentFormat: "markdown";
  isStale: boolean;
  lastRefreshedAt: string | null;
  createdAt: string;
};

export type MentalModelRefreshResponse = {
  status: "queued";
  operationId: string;
};

export type MentalModelSnapshot = {
  snapshotId: string;
  capturedAt: string;
  afterDocument: string;
  content: string;
  contentFormat: string;
};

export async function getMentalModel(): Promise<MentalModel> {
  const API_URL =
    import.meta.env.VITE_API_URL ?? "http://localhost:8080";

  const response = await fetch(`${API_URL}/api/memory/model`);

  if (!response.ok) {
    throw new Error(`Mental model request failed (${response.status})`);
  }

  return response.json();
}

export async function refreshMentalModel(): Promise<MentalModelRefreshResponse> {
  const API_URL =
    import.meta.env.VITE_API_URL ?? "http://localhost:8080";

  const response = await fetch(`${API_URL}/api/memory/model/refresh`, {
    method: "POST"
  });

  if (!response.ok) {
    throw new Error(`Mental model refresh failed (${response.status})`);
  }

  return response.json();
}

export async function getMentalModelTimeline(): Promise<MentalModelSnapshot[]> {
  const API_URL =
    import.meta.env.VITE_API_URL ?? "http://localhost:8080";

  const response = await fetch(`${API_URL}/api/memory/model/timeline`);

  if (!response.ok) {
    throw new Error(`Mental model timeline failed (${response.status})`);
  }

  return response.json();
}
