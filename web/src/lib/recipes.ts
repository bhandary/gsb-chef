export type RecipeEntry = {
  title: string;
  subtitle?: string;
  summary: string;
  prepTime?: string;
  sourceName: string;
  sourceUrl: string;
  imageUrl: string | null;
  imageAlt?: string;
};

function asNonEmptyString(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

export function toSafeHttpUrl(raw: unknown): string | null {
  const text = asNonEmptyString(raw);
  if (!text) return null;
  try {
    const url = new URL(text);
    if (url.protocol !== "https:") return null;
    return url.href;
  } catch {
    return null;
  }
}

function parseRecipeEntry(value: unknown): RecipeEntry | null {
  if (!value || typeof value !== "object") return null;
  const item = value as Record<string, unknown>;
  const title = asNonEmptyString(item.title);
  const summary = asNonEmptyString(item.summary);
  const sourceName = asNonEmptyString(item.sourceName);
  const sourceUrl = toSafeHttpUrl(item.sourceUrl);
  if (!title || !summary || !sourceName || !sourceUrl) return null;

  const recipe: RecipeEntry = {
    title,
    summary,
    sourceName,
    sourceUrl,
    imageUrl: toSafeHttpUrl(item.imageUrl),
  };
  const subtitle = asNonEmptyString(item.subtitle);
  if (subtitle) recipe.subtitle = subtitle;
  const prepTime = asNonEmptyString(item.prepTime);
  if (prepTime) recipe.prepTime = prepTime;
  const imageAlt = asNonEmptyString(item.imageAlt);
  if (imageAlt) recipe.imageAlt = imageAlt;
  return recipe;
}

export function parseRecipeBlock(raw: string): RecipeEntry[] | null {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return null;
    const recipes = (parsed as { recipes?: unknown }).recipes;
    if (!Array.isArray(recipes) || recipes.length === 0) return null;
    const entries: RecipeEntry[] = [];
    for (const item of recipes) {
      const entry = parseRecipeEntry(item);
      if (!entry) return null;
      entries.push(entry);
    }
    return entries;
  } catch {
    return null;
  }
}
