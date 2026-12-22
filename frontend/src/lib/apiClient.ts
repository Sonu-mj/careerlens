import type { ApiErrorEnvelope } from "@/types/api";

const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();
const API_BASE_URL = (
  rawBaseUrl || (import.meta.env.DEV ? "http://localhost:8000" : "")
).replace(/\/+$/, "");

// Tokens are kept strictly in JavaScript memory (never in localStorage or sessionStorage).
let inMemoryAccessToken: string | null = null;
let inMemoryCsrfToken: string | null = null;
let refreshHandler: (() => Promise<boolean>) | null = null;
let inFlightRefresh: Promise<boolean> | null = null;

export function setSessionTokens(accessToken: string | null, csrfToken: string | null): void {
  inMemoryAccessToken = accessToken;
  inMemoryCsrfToken = csrfToken;
}

export function setCsrfToken(csrfToken: string | null): void {
  inMemoryCsrfToken = csrfToken;
}

export function getCsrfToken(): string | null {
  return inMemoryCsrfToken;
}

export function clearSessionTokens(): void {
  inMemoryAccessToken = null;
  inMemoryCsrfToken = null;
}

export function registerSessionRefresher(handler: () => Promise<boolean>): void {
  refreshHandler = handler;
}

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly requestId?: string;

  constructor(message: string, status: number, code = "REQUEST_FAILED", requestId?: string) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

export interface ApiRequestOptions extends RequestInit {
  skipAuthRefresh?: boolean;
  includeCsrf?: boolean;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { skipAuthRefresh = false, includeCsrf = false, ...init } = options;
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;

  const execute = () => {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...((init.headers as Record<string, string> | undefined) ?? {}),
    };

    if (inMemoryAccessToken && !headers.Authorization) {
      headers.Authorization = `Bearer ${inMemoryAccessToken}`;
    }
    if (includeCsrf && inMemoryCsrfToken) {
      headers["X-CSRF-Token"] = inMemoryCsrfToken;
    }

    return fetch(url, {
      ...init,
      credentials: "include",
      headers,
    });
  };

  let response = await execute();

  if (response.status === 401 && !skipAuthRefresh && refreshHandler) {
    if (!inFlightRefresh) {
      inFlightRefresh = refreshHandler().finally(() => {
        inFlightRefresh = null;
      });
    }
    const refreshed = await inFlightRefresh;
    if (refreshed) {
      response = await execute();
    }
  }

  if (!response.ok) {
    let parsed: ApiErrorEnvelope | null = null;
    try {
      parsed = (await response.json()) as ApiErrorEnvelope;
    } catch {
      parsed = null;
    }

    throw new ApiClientError(
      parsed?.error?.message ?? `Request failed with status ${response.status}`,
      response.status,
      parsed?.error?.code ?? "HTTP_ERROR",
      parsed?.error?.request_id,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

export async function downloadAuthenticatedBlob(path: string): Promise<Blob> {
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;

  const execute = () => {
    const headers: Record<string, string> = {};
    if (inMemoryAccessToken) {
      headers.Authorization = `Bearer ${inMemoryAccessToken}`;
    }
    return fetch(url, { method: "GET", credentials: "include", headers });
  };

  let response = await execute();
  if (response.status === 401 && refreshHandler) {
    if (!inFlightRefresh) {
      inFlightRefresh = refreshHandler().finally(() => {
        inFlightRefresh = null;
      });
    }
    const refreshed = await inFlightRefresh;
    if (refreshed) {
      response = await execute();
    }
  }

  if (!response.ok) {
    throw new ApiClientError(`Failed to download report (HTTP ${response.status})`, response.status);
  }
  return response.blob();
}

export class UploadCancelledError extends Error {
  constructor() {
    super("Upload was cancelled.");
    this.name = "UploadCancelledError";
  }
}

export interface UploadTask<T> {
  promise: Promise<T>;
  cancel: () => void;
}

export function uploadFileWithProgress<T>(
  path: string,
  file: File,
  onProgress?: (percent: number) => void,
): UploadTask<T> {
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  let activeXhr: XMLHttpRequest | null = null;
  let cancelled = false;

  const sendAttempt = (): Promise<{ status: number; responseText: string }> =>
    new Promise((resolve, reject) => {
      if (cancelled) {
        reject(new UploadCancelledError());
        return;
      }

      const xhr = new XMLHttpRequest();
      activeXhr = xhr;
      xhr.open("POST", url, true);
      xhr.withCredentials = true;
      if (inMemoryAccessToken) {
        xhr.setRequestHeader("Authorization", `Bearer ${inMemoryAccessToken}`);
      }

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && onProgress) {
          const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
          onProgress(pct);
        }
      };

      xhr.onload = () => {
        resolve({ status: xhr.status, responseText: xhr.responseText });
      };
      xhr.onerror = () => {
        reject(new ApiClientError("Network error during file upload.", 0, "NETWORK_ERROR"));
      };
      xhr.onabort = () => {
        reject(new UploadCancelledError());
      };

      const formData = new FormData();
      formData.append("file", file);
      xhr.send(formData);
    });

  const promise = (async () => {
    let result = await sendAttempt();

    if (result.status === 401 && refreshHandler && !cancelled) {
      if (!inFlightRefresh) {
        inFlightRefresh = refreshHandler().finally(() => {
          inFlightRefresh = null;
        });
      }
      const refreshed = await inFlightRefresh;
      if (refreshed && !cancelled) {
        result = await sendAttempt();
      }
    }

    if (result.status < 200 || result.status >= 300) {
      let parsed: ApiErrorEnvelope | null = null;
      try {
        parsed = JSON.parse(result.responseText) as ApiErrorEnvelope;
      } catch {
        parsed = null;
      }
      throw new ApiClientError(
        parsed?.error?.message ?? `Upload failed with status ${result.status}`,
        result.status,
        parsed?.error?.code ?? "UPLOAD_FAILED",
        parsed?.error?.request_id,
      );
    }

    return JSON.parse(result.responseText) as T;
  })();

  return {
    promise,
    cancel: () => {
      cancelled = true;
      if (activeXhr && activeXhr.readyState !== XMLHttpRequest.DONE) {
        activeXhr.abort();
      }
    },
  };
}
