// Petit jeu d'icônes en trait (24x24), aucune dépendance.
const P = {
  home: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10",
  file: "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6",
  user: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 3.5-6 8-6s8 2 8 6",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  plus: "M12 5v14M5 12h14",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
  logout: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9",
  mail: "M3 6h18v12H3zM3 7l9 7 9-7",
  cv: "M6 3h12v18H6zM9 8h6M9 12h6M9 16h4",
  bell: "M6 16V11a6 6 0 0112 0v5l2 2H4zM10 21h4",
  video: "M3 7h12v10H3zM15 11l6-3v8l-6-3",
  chat: "M4 5h16v11H9l-5 4z",
  calendar: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
};
export default function Icon({ name, size = 20 }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={P[name]} /></svg>;
}
