// Thermomètre à mercure : la hauteur du mercure est le score (0 à 100).
export default function Mercury({ score, height = 150 }) {
  const v = score == null ? 0 : Math.max(0, Math.min(100, score));
  const tube = height - 26, fill = (tube * v) / 100;
  return (
    <svg width="46" height={height} viewBox={`0 0 46 ${height}`} role="img" aria-label={score == null ? "Score en cours de calcul" : `Score ${score} sur 100`}>
      <rect x="16" y="4" width="14" height={tube} rx="7" fill="var(--paper)" stroke="var(--ink)" strokeWidth="2.5" />
      {[0, 25, 50, 75, 100].map((t) => <line key={t} x1="32" x2={t % 50 ? 38 : 42} y1={4 + 7 + (tube - 14) * (1 - t / 100)} y2={4 + 7 + (tube - 14) * (1 - t / 100)} stroke="var(--ink)" strokeWidth="1.5" />)}
      <rect x="20" y={4 + tube - fill + 4} width="6" height={Math.max(0, fill)} fill="var(--rot)" />
      <circle cx="23" cy={height - 12} r="11" fill="var(--rot)" stroke="var(--ink)" strokeWidth="2.5" />
    </svg>
  );
}
