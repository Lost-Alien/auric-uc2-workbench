import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Playfair_Display } from "next/font/google";
import "./globals.css";

const playfair = Playfair_Display({
  subsets: ["latin"],
  weight: ["600", "700"],
  style: ["normal", "italic"],
  variable: "--font-playfair",
  display: "swap",
  fallback: ["Georgia", "Times New Roman", "serif"],
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-inter",
  display: "swap",
  fallback: ["system-ui", "-apple-system", "Segoe UI", "sans-serif"],
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-jetbrains",
  display: "swap",
  fallback: ["Consolas", "ui-monospace", "monospace"],
});

export const metadata: Metadata = {
  title: "AURIC · IPO Committee Review Workbench",
  description:
    "Institutional AI-Powered IPO Note & Investment Working Automation Workbench for AU Small Finance Bank DCM (AUreka 2026 Track UC2).",
  icons: {
    icon: "/favicon.ico",
    apple: "/auric-icon.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${playfair.variable} ${inter.variable} ${jetbrainsMono.variable} scroll-smooth`}
    >
      <body className="bg-[#F7F6F2] text-[#15121C] font-sans antialiased selection:bg-[#3B185F] selection:text-white">
        {children}
      </body>
    </html>
  );
}
