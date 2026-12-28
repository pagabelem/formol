"use client";
import { useEffect, useRef } from "react";

// Un œil qui suit le curseur : il observe le visiteur comme on observe un spécimen.
export default function Eye({ size = 54 }) {
  const pupil = useRef(null);
  const lid = useRef(null);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const move = (e) => {
      const r = lid.current.getBoundingClientRect();
      const dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
      const d = Math.min(1, Math.hypot(dx, dy) / 260), a = Math.atan2(dy, dx);
      pupil.current.style.transform = `translate(${Math.cos(a) * d * 9}px, ${Math.sin(a) * d * 5}px)`;
    };
    window.addEventListener("pointermove", move);
    return () => window.removeEventListener("pointermove", move);
  }, []);
  return (
    <svg ref={lid} width={size} height={size * 0.62} viewBox="0 0 100 62" aria-hidden="true" className="eye">
      <path d="M3 31 C 25 -2, 75 -2, 97 31 C 75 64, 25 64, 3 31Z" fill="var(--paper)" stroke="var(--ink)" strokeWidth="4" />
      <g ref={pupil} style={{ transition: "transform .12s ease-out" }}>
        <circle cx="50" cy="31" r="17" fill="var(--flesh)" stroke="var(--ink)" strokeWidth="3.5" />
        <circle cx="50" cy="31" r="7.5" fill="var(--ink)" />
        <circle cx="46" cy="27" r="2.4" fill="var(--paper)" />
      </g>
    </svg>
  );
}
