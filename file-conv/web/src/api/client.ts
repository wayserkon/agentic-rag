const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

// --- Types ---

export interface ConfigResponse {
  input_dir: string;
  output_dir: string;
  watcher_active: boolean;
}

export interface ConfigUpdateRequest {
  input_dir?: string;
  output_dir?: string;
}

export interface InputFile {
  name: string;
  size: number;
  modified: string;
  extension: string;
  converted: boolean;
  output_name: string | null;
}

export interface OutputFile {
  name: string;
  size: number;
  modified: string;
  images_dir: string | null;
  image_count: number;
}

export interface ConvertJobResponse {
  job_id: string;
  status: 'in_progress' | 'completed' | 'failed';
  total: number;
  completed: number;
  results: ConvertResult[];
}

export interface ConvertResult {
  file: string;
  status: 'success' | 'error';
  output: string | null;
  error: string | null;
}

// --- API functions ---

export function getConfig(): Promise<ConfigResponse> {
  return request<ConfigResponse>('/config');
}

export function updateConfig(data: ConfigUpdateRequest): Promise<ConfigResponse> {
  return request<ConfigResponse>('/config', {
    method: 'PUT',
    body: JSON.stringify(data),
  });
}

export function listInputFiles(): Promise<{ files: InputFile[] }> {
  return request<{ files: InputFile[] }>('/files');
}

export function listOutputFiles(): Promise<{ files: OutputFile[] }> {
  return request<{ files: OutputFile[] }>('/files/output');
}

export function startConversion(files: string[]): Promise<ConvertJobResponse> {
  return request<ConvertJobResponse>('/convert', {
    method: 'POST',
    body: JSON.stringify({ files }),
  });
}

export function getJobStatus(jobId: string): Promise<ConvertJobResponse> {
  return request<ConvertJobResponse>(`/convert/${jobId}`);
}
