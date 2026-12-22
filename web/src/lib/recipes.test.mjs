import assert from "node:assert/strict";
import test from "node:test";

import { parseRecipeBlock, toSafeHttpUrl } from "./recipes.ts";

test("toSafeHttpUrl keeps https URLs and rejects everything else", () => {
  assert.equal(
    toSafeHttpUrl("https://example.com/recipe"),
    "https://example.com/recipe",
  );
  assert.equal(toSafeHttpUrl("http://example.com/recipe"), null);
  assert.equal(toSafeHttpUrl("javascript:alert(1)"), null);
  assert.equal(toSafeHttpUrl("/relative"), null);
  assert.equal(toSafeHttpUrl(""), null);
  assert.equal(toSafeHttpUrl(null), null);
});

test("parseRecipeBlock returns recipe entries from valid JSON", () => {
  const recipes = parseRecipeBlock(
    JSON.stringify({
      recipes: [
        {
          title: "Coconut Rice",
          subtitle: "Bhaat",
          summary: "Rice cooked with coconut.",
          prepTime: "25 min",
          sourceName: "Example Kitchen",
          sourceUrl: "https://example.com/coconut-rice",
          imageUrl: "https://cdn.example.com/coconut-rice.jpg",
          imageAlt: "A bowl of coconut rice",
        },
      ],
    }),
  );

  assert.deepEqual(recipes, [
    {
      title: "Coconut Rice",
      subtitle: "Bhaat",
      summary: "Rice cooked with coconut.",
      prepTime: "25 min",
      sourceName: "Example Kitchen",
      sourceUrl: "https://example.com/coconut-rice",
      imageUrl: "https://cdn.example.com/coconut-rice.jpg",
      imageAlt: "A bowl of coconut rice",
    },
  ]);
});

test("parseRecipeBlock drops unsafe image URLs to null", () => {
  const recipes = parseRecipeBlock(
    JSON.stringify({
      recipes: [
        {
          title: "Coconut Rice",
          summary: "Rice cooked with coconut.",
          sourceName: "Example Kitchen",
          sourceUrl: "https://example.com/coconut-rice",
          imageUrl: "http://cdn.example.com/coconut-rice.jpg",
        },
      ],
    }),
  );

  assert.equal(recipes?.[0]?.imageUrl, null);
});

test("parseRecipeBlock returns null for incomplete or unsafe payloads", () => {
  assert.equal(parseRecipeBlock("{"), null);
  assert.equal(parseRecipeBlock(JSON.stringify({ recipes: [] })), null);
  assert.equal(
    parseRecipeBlock(
      JSON.stringify({
        recipes: [
          {
            title: "Coconut Rice",
            summary: "Rice cooked with coconut.",
            sourceName: "Example Kitchen",
            sourceUrl: "http://example.com/coconut-rice",
            imageUrl: null,
          },
        ],
      }),
    ),
    null,
  );
});
