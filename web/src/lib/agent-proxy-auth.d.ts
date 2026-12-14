export function readSessionToken(cookieHeader: string | null): string;

export function headersForLangGraph(
  requestHeaders: Headers | Record<string, string | null>,
  sessionToken: string,
): Record<string, string>;

export function authorizeAgentProxy(input: {
  cookieHeader: string | null;
  authApiUrl: string;
  fetchImpl: (
    input: string,
    init?: { headers?: Record<string, string> },
  ) => Promise<{ ok: boolean }>;
}): Promise<
  | { ok: true; sessionToken: string }
  | { ok: false; status: number; body: { error: string } }
>;
