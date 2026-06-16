export const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

export async function apiGet<T>(path: string, token?: string): Promise<T> {
  const response = await fetch(`${BACKEND}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  });

  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export async function apiPost<TBody, TResponse>(path: string, body: TBody, token?: string): Promise<TResponse> {
  const response = await fetch(`${BACKEND}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const detail: { detail?: string } | null = await response.json().catch(() => null);
    throw new Error(detail?.detail || `Request failed: ${response.status}`);
  }

  return response.json() as Promise<TResponse>;
}
