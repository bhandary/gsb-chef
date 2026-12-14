export type KeyMask = {
  set: boolean;
  last4?: string;
};

export type KeyStatus = {
  openai: KeyMask;
  tavily: KeyMask;
};

export function keysAreReady(status: KeyStatus | null): boolean {
  return Boolean(status?.openai.set && status?.tavily.set);
}

export function missingKeyNames(status: KeyStatus | null): string[] {
  if (!status) return ["OpenAI", "Tavily"];
  const missing: string[] = [];
  if (!status.openai.set) missing.push("OpenAI");
  if (!status.tavily.set) missing.push("Tavily");
  return missing;
}
