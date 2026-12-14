"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function VerifyPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/");
  }, [router]);
  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <p className="text-muted-foreground max-w-md text-center text-sm">
        Email verification links are no longer used. Sign in with Google.
      </p>
    </div>
  );
}
