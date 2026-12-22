"use client";

import { useState } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import type { RecipeEntry } from "@/lib/recipes";

export function RecipeImage({
  src,
  alt,
}: {
  src: string | null;
  alt: string;
}) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        role="img"
        aria-label={alt}
        className="bg-muted text-muted-foreground flex aspect-[16/10] w-full items-center justify-center px-4 text-center text-sm"
      >
        {alt}
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      loading="lazy"
      decoding="async"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className="aspect-[16/10] w-full object-cover"
    />
  );
}

export function RecipeCardsSkeleton() {
  return (
    <div
      className="my-4 grid grid-cols-1 gap-4 sm:grid-cols-2"
      aria-hidden="true"
    >
      <Skeleton className="aspect-[16/10] w-full rounded-xl" />
      <Skeleton className="hidden aspect-[16/10] w-full rounded-xl sm:block" />
    </div>
  );
}

export function RecipeCardList({ recipes }: { recipes: RecipeEntry[] }) {
  return (
    <div className="my-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
      {recipes.map((recipe) => {
        const alt = recipe.imageAlt || recipe.title;
        return (
          <article
            key={`${recipe.sourceUrl}-${recipe.title}`}
            className="bg-card flex flex-col overflow-hidden rounded-xl border"
          >
            <RecipeImage
              src={recipe.imageUrl}
              alt={alt}
            />
            <div className="flex flex-1 flex-col p-4">
              <h3 className="font-heading text-lg font-semibold tracking-tight">
                {recipe.title}
              </h3>
              {recipe.subtitle ? (
                <p className="text-muted-foreground mt-1 text-sm">
                  {recipe.subtitle}
                </p>
              ) : null}
              <p className="mt-2 text-sm leading-6">{recipe.summary}</p>
              {recipe.prepTime ? (
                <p className="text-muted-foreground mt-2 text-xs">
                  {recipe.prepTime}
                </p>
              ) : null}
              <a
                href={recipe.sourceUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="text-primary mt-auto inline-flex min-h-11 items-center pt-3 text-sm font-medium underline underline-offset-4"
              >
                {recipe.sourceName}
              </a>
            </div>
          </article>
        );
      })}
    </div>
  );
}
