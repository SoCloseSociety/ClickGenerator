export const metadata = {
  title: "ClickGenerator — Dashboard",
  description: "Load testing, monitoring, SEO & sécurité multi-clients.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body style={{ margin: 0, fontFamily: "system-ui, sans-serif", background: "#0f1020", color: "#e9e9f5" }}>
        {children}
      </body>
    </html>
  );
}
