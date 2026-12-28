"use client";
import Color from "@tiptap/extension-color";
import Highlight from "@tiptap/extension-highlight";
import Link from "@tiptap/extension-link";
import Placeholder from "@tiptap/extension-placeholder";
import TextAlign from "@tiptap/extension-text-align";
import TextStyle from "@tiptap/extension-text-style";
import Underline from "@tiptap/extension-underline";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";

function Btn({ on, act, label, children }) {
  return <button type="button" className={on ? "on" : ""} onClick={act} aria-label={label} title={label} aria-pressed={!!on}>{children}</button>;
}

// Éditeur de texte riche (Tiptap / ProseMirror) : gras, italique, souligné, listes, titres, couleurs, surlignage, alignement, liens.
export default function RichEditor({ value, onChange, placeholder = "Écrivez ici…" }) {
  const editor = useEditor({
    immediatelyRender: false,
    extensions: [StarterKit, Underline, TextStyle, Color, Highlight.configure({ multicolor: true }), TextAlign.configure({ types: ["heading", "paragraph"] }),
      Link.configure({ openOnClick: false, autolink: true }), Placeholder.configure({ placeholder })],
    content: value || "",
    onUpdate: ({ editor }) => onChange(editor.getHTML()),
  });
  if (!editor) return <div className="muted">Chargement de l'éditeur…</div>;
  const c = () => editor.chain().focus();
  const setLink = () => {
    const prev = editor.getAttributes("link").href || "https://";
    let url = window.prompt("Adresse du lien (laissez vide pour retirer le lien)", prev);
    if (url === null) return;
    url = url.trim();
    if (!url) return c().extendMarkRange("link").unsetLink().run();
    if (!/^(https?:\/\/|mailto:)/i.test(url)) url = "https://" + url;
    c().extendMarkRange("link").setLink({ href: url }).run();
  };
  return (
    <div className="editor">
      <div className="toolbar" role="toolbar" aria-label="Mise en forme du texte">
        <Btn on={editor.isActive("bold")} act={() => c().toggleBold().run()} label="Gras">B</Btn>
        <Btn on={editor.isActive("italic")} act={() => c().toggleItalic().run()} label="Italique"><i>I</i></Btn>
        <Btn on={editor.isActive("underline")} act={() => c().toggleUnderline().run()} label="Souligné"><u>U</u></Btn>
        <Btn on={editor.isActive("strike")} act={() => c().toggleStrike().run()} label="Barré"><s>S</s></Btn>
        <span className="sep" />
        <Btn on={editor.isActive("heading", { level: 3 })} act={() => c().toggleHeading({ level: 3 }).run()} label="Sous-titre">Titre</Btn>
        <Btn on={editor.isActive("bulletList")} act={() => c().toggleBulletList().run()} label="Liste à puces">• Liste</Btn>
        <Btn on={editor.isActive("orderedList")} act={() => c().toggleOrderedList().run()} label="Liste numérotée">1. Liste</Btn>
        <Btn on={editor.isActive("blockquote")} act={() => c().toggleBlockquote().run()} label="Citation">“ ”</Btn>
        <span className="sep" />
        {[["left", "Aligner à gauche", "⇤"], ["center", "Centrer", "↔"], ["right", "Aligner à droite", "⇥"], ["justify", "Justifier", "☰"]].map(([a, l, g]) =>
          <Btn key={a} on={editor.isActive({ textAlign: a })} act={() => c().setTextAlign(a).run()} label={l}>{g}</Btn>)}
        <span className="sep" />
        <label className="sr" htmlFor="rt-color">Couleur du texte</label>
        <input id="rt-color" type="color" title="Couleur du texte" defaultValue="#16122b" onChange={(e) => c().setColor(e.target.value).run()} />
        <label className="sr" htmlFor="rt-hl">Surlignage</label>
        <input id="rt-hl" type="color" title="Surlignage" defaultValue="#cdf542" onChange={(e) => c().setHighlight({ color: e.target.value }).run()} />
        <Btn act={() => c().unsetColor().unsetHighlight().run()} label="Retirer couleur et surlignage">⌀</Btn>
        <Btn on={editor.isActive("link")} act={setLink} label="Lien">Lien</Btn>
        <span className="sep" />
        <Btn act={() => c().unsetAllMarks().clearNodes().run()} label="Effacer la mise en forme">Tx</Btn>
        <Btn act={() => c().undo().run()} label="Annuler">↶</Btn>
        <Btn act={() => c().redo().run()} label="Rétablir">↷</Btn>
      </div>
      <EditorContent editor={editor} />
    </div>
  );
}
