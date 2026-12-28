"use client";
import { useEffect, useState } from "react";
import { api } from "./api";

let cache = null;
const DEFAULT = { nom_site: "Formol", annonce: "", inscription_ouverte: true, afficher_score_candidat: true, poids: { semantique: 40, competences: 40, experience: 20 } };

export function useConfig() {
  const [cfg, setCfg] = useState(cache || DEFAULT);
  useEffect(() => { if (!cache) api("/public/config").then((c) => { cache = c; setCfg(c); }).catch(() => {}); }, []);
  return cfg;
}
export const resetConfigCache = () => { cache = null; };
