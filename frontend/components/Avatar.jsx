import { API } from "@/lib/api";

export default function Avatar({ photo, nom = "", size = 40 }) {
  const initials = (nom || "?").split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  const style = { width: size, height: size, fontSize: size * 0.38 };
  return photo
    ? <img className="avatar" src={`${API}${photo}`} alt="" style={style} />
    : <span className="avatar ph" style={style} aria-hidden="true">{initials}</span>;
}
