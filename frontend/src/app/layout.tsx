import type { Metadata, Viewport } from "next";
import { IBM_Plex_Sans_Arabic } from "next/font/google";
import "./globals.css";

const arabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-arabic",
  display: "swap",
});

export const metadata: Metadata = {
  title: "PDF Diff Copilot | تحليل ومقارنة العقود والمستندات العربية",
  description:
    "راجع العقود وعروض الأسعار والمناقصات والتقارير بذكاء: مقارنة جنباً إلى جنب، استشهاد بأرقام الصفحات، واستخراج الجداول والكيانات.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0f6b4f",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ar" dir="rtl" className={`${arabic.variable} bg-slate-50`}>
      <body className="min-h-screen bg-slate-50 font-sans text-ink antialiased">
        {children}
      </body>
    </html>
  );
}
