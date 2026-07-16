import { API_BASE_URL } from "./config";
import { AnalysisResponse, RawProfile } from "./types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = "An error occurred while processing the request.";
    try {
      const errBody = await response.json();
      message = errBody.detail || message;
    } catch {
      // Fallback if not JSON
    }
    throw new ApiError(message, response.status);
  }
  return response.json();
}

export async function analyzeUrl(url: string): Promise<AnalysisResponse> {
  const res = await fetch(`${API_BASE_URL}/analyze-url`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ url }),
  });
  return handleResponse<AnalysisResponse>(res);
}

export async function analyzeCapture(capture: RawProfile): Promise<AnalysisResponse> {
  const res = await fetch(`${API_BASE_URL}/analyze`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ capture }),
  });
  return handleResponse<AnalysisResponse>(res);
}
