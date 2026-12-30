import type { ActionType, ChatResponse, TraceDetail, TraceStepEvent } from './types';

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

export function isTurnstileAuthError(err: unknown): boolean {
  return (
    err instanceof ApiError &&
    (err.code === 'TURNSTILE_SESSION_INVALID' || err.code === 'TURNSTILE_FAILED')
  );
}

async function parseApiError(res: Response): Promise<ApiError> {
  const body = await res.text();
  try {
    const parsed = JSON.parse(body) as { detail?: { code?: string; message?: string } | string };
    if (parsed.detail && typeof parsed.detail === 'object') {
      return new ApiError(
        res.status,
        parsed.detail.message ?? `HTTP ${res.status}`,
        parsed.detail.code,
      );
    }
    if (typeof parsed.detail === 'string') {
      return new ApiError(res.status, parsed.detail);
    }
  } catch {
    // Fall back to raw response text
  }
  return new ApiError(res.status, body || `HTTP ${res.status}`);
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    throw await parseApiError(res);
  }
  return res.json() as Promise<T>;
}

export interface TurnstileStatusResponse {
  enabled: boolean;
  verified: boolean;
  ttl_seconds: number;
}

export interface TurnstileVerifyResponse {
  verified: boolean;
  expires_in: number;
}

export function fetchTurnstileStatus(): Promise<TurnstileStatusResponse> {
  return requestJson<TurnstileStatusResponse>('/api/auth/turnstile-status');
}

export function verifyTurnstile(token: string): Promise<TurnstileVerifyResponse> {
  return requestJson<TurnstileVerifyResponse>('/api/auth/verify-turnstile', {
    method: 'POST',
    body: JSON.stringify({ token }),
  });
}

export function sendChat(sessionId: string, message: string, turnstileToken?: string | null): Promise<ChatResponse> {
  return requestJson<ChatResponse>('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, message, turnstile_token: turnstileToken || undefined }),
  });
}

export async function sendChatStream(
  sessionId: string,
  message: string,
  onStep: (event: TraceStepEvent) => void,
  turnstileToken?: string | null,
): Promise<ChatResponse> {
  const res = await fetch('/api/chat/stream', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, message, turnstile_token: turnstileToken || undefined }),
  });

  if (!res.ok || !res.body) {
    throw await parseApiError(res);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finalResponse: ChatResponse | null = null;

  const processBlock = (block: string) => {
    const lines = block.split('\n');
    let eventName = 'message';
    const dataLines: string[] = [];
    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;
    const rawData = dataLines.join('\n');
    const parsed = JSON.parse(rawData) as Record<string, unknown>;

    if (eventName === 'step') {
      onStep(parsed as TraceStepEvent);
    } else if (eventName === 'final') {
      finalResponse = parsed as unknown as ChatResponse;
    } else if (eventName === 'error') {
      throw new Error(String(parsed.message ?? 'Stream error'));
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let sepIdx = buffer.indexOf('\n\n');
    while (sepIdx !== -1) {
      const block = buffer.slice(0, sepIdx).trim();
      buffer = buffer.slice(sepIdx + 2);
      if (block) processBlock(block);
      sepIdx = buffer.indexOf('\n\n');
    }
  }

  if (buffer.trim()) {
    processBlock(buffer.trim());
  }

  if (!finalResponse) {
    throw new Error('Luồng phản hồi kết thúc mà không nhận được kết quả.');
  }
  return finalResponse;
}

export function sendAction(
  sessionId: string,
  type: ActionType,
  payload: Record<string, unknown>,
): Promise<ChatResponse> {
  return requestJson<ChatResponse>('/api/actions', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, type, payload }),
  });
}

export function fetchTrace(traceId: string): Promise<TraceDetail> {
  return requestJson<TraceDetail>(`/api/traces/${traceId}`);
}

export function sendFeedback(
  traceId: string,
  sessionId: string,
  rating: 'up' | 'down',
  comment?: string,
): Promise<{ status: string }> {
  return requestJson<{ status: string }>('/api/feedback', {
    method: 'POST',
    body: JSON.stringify({
      trace_id: traceId,
      session_id: sessionId,
      rating,
      comment: comment?.trim() || undefined,
    }),
  });
}

export function formatVnd(amount: number): string {
  return `${amount.toLocaleString('vi-VN')}đ`;
}
