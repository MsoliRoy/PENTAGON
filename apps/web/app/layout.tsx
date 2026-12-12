import type { Metadata, Viewport } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "PENTAGON | Executive Intelligence",
    template: "%s | PENTAGON",
  },
  description: "The executive command environment for Roy AI Group.",
  applicationName: "PENTAGON",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  themeColor: "#08111c",
  colorScheme: "dark",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
