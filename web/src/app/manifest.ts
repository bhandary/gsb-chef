import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "GSB Chef",
    short_name: "GSB Chef",
    description: "Gaud Saraswat Brahmin Konkani recipe chat",
    start_url: "/",
    display: "standalone",
    background_color: "#f6f6f3",
    theme_color: "#411b28",
    icons: [
      {
        src: "/apple-touch-icon.png",
        sizes: "180x180",
        type: "image/png",
      },
      {
        src: "/icon-192.png",
        sizes: "192x192",
        type: "image/png",
      },
      {
        src: "/icon-512.png",
        sizes: "512x512",
        type: "image/png",
      },
    ],
  };
}
