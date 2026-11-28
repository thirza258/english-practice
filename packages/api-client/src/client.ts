export interface ApiClientConfig {
  baseUrl: string;
  getToken?: () => Promise<string | null>;
  onUnauthorized?: () => void;
}

let currentConfig: ApiClientConfig = {
  baseUrl: "http://localhost:5170",
};

export function configureApiClient(config: Partial<ApiClientConfig>) {
  currentConfig = { ...currentConfig, ...config };
}

export function getApiClientConfig(): ApiClientConfig {
  return currentConfig;
}

export class ApiError extends Error {
  public status: number;
  public data: any;

  constructor(message: string, status: number = 500, data?: any) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

export async function requestJson<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const { baseUrl, getToken, onUnauthorized } = currentConfig;
  const url = endpoint.startsWith("http") ? endpoint : `${baseUrl}${endpoint}`;

  const headers = new Headers(options.headers || {});
  headers.set("Content-Type", "application/json");

  if (getToken) {
    const token = await getToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
    });
  } catch (networkError: any) {
    throw new ApiError(
      "Unable to connect to the English Practice service. Please check your internet connection.",
      0,
      networkError
    );
  }

  if (response.status === 401) {
    if (onUnauthorized) {
      onUnauthorized();
    }
    throw new ApiError("Your session has expired. Please log in again.", 401);
  }

  if (!response.ok) {
    let errorMessage = "We could not complete your request. Please try again.";
    let errorData = null;
    try {
      errorData = await response.json();
      if (errorData?.error) {
        errorMessage = errorData.error;
      }
    } catch {
      // Non-JSON error body
    }
    throw new ApiError(errorMessage, response.status, errorData);
  }

  return response.json() as Promise<T>;
}
