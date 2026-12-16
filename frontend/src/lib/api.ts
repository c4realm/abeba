export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(status: number, message: string, data: unknown = null) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

let accessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

function extractErrorMessage(data: unknown, fallback: string): string {
  if (!data) return fallback;
  if (typeof data === "string") return data;
  if (typeof data === "object") {
    const obj = data as Record<string, unknown>;
    if (typeof obj.detail === "string") return obj.detail;
    if (Array.isArray(obj.detail) && typeof obj.detail[0] === "string") return obj.detail[0];
    for (const [field, val] of Object.entries(obj)) {
      if (Array.isArray(val) && typeof val[0] === "string") {
        return `${field}: ${val[0]}`;
      }
      if (typeof val === "string") {
        return `${field}: ${val}`;
      }
    }
  }
  return fallback;
}

export async function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;
  refreshPromise = (async () => {
    try {
      const res = await fetch("/api/v1/auth/refresh/", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
      });
      if (!res.ok) {
        accessToken = null;
        return null;
      }
      const body = (await res.json()) as { access?: string };
      accessToken = body.access ?? null;
      return accessToken;
    } catch {
      accessToken = null;
      return null;
    } finally {
      refreshPromise = null;
    }
  })();
  return refreshPromise;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  skipAuthRefresh?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, headers = {}, skipAuthRefresh = false } = options;

  const makeFetch = (token: string | null) => {
    const finalHeaders: Record<string, string> = { ...headers };
    if (body !== undefined && !finalHeaders["Content-Type"]) {
      finalHeaders["Content-Type"] = "application/json";
    }
    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`;
    }
    return fetch(path, {
      method,
      credentials: "include",
      headers: finalHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  };

  let res = await makeFetch(accessToken);

  if (res.status === 401 && !skipAuthRefresh && path !== "/api/v1/auth/login/") {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      res = await makeFetch(refreshed);
    }
  }

  const contentType = res.headers.get("content-type") ?? "";
  const parsed = contentType.includes("application/json")
    ? await res.json().catch(() => null)
    : await res.text().catch(() => null);

  if (!res.ok) {
    throw new ApiError(
      res.status,
      extractErrorMessage(parsed, `Request failed (${res.status})`),
      parsed,
    );
  }

  return parsed as T;
}
