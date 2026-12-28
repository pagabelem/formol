import "./globals.css";
import Shell from "@/components/Shell";

export const metadata = {
  title: "Formol : recrutement intelligent",
  description: "Analyse automatique des CV, matching explicable avec les offres, CV en ligne, tableau de bord recruteur.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="fr">
      <body><Shell>{children}</Shell></body>
    </html>
  );
}
