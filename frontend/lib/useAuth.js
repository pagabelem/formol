"use client";
import { useEffect, useState } from "react";
import { getAuth } from "./api";

export function useAuth() {
  const [auth, setA] = useState(undefined); // undefined = pas encore lu côté client
  useEffect(() => {
    const read = () => setA(getAuth());
    read();
    window.addEventListener("formol-auth", read);
    return () => window.removeEventListener("formol-auth", read);
  }, []);
  return auth;
}
