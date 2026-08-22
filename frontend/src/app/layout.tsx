import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Oxiverse Certificates",
  description: "Privacy-first verifiable credentials.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
