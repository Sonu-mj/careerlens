export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
}

export interface ApiVersionResponse {
  name: string;
  version: string;
  api_prefix: string;
  phase: string;
  status: string;
  endpoints: Record<string, string>;
}

export interface ErrorDetail {
  field: string;
  issue: string;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    request_id: string;
    details: ErrorDetail[];
  };
}
