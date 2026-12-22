"""Outil `lire_document` : lit un CV ou une annonce, et retire les coordonnées du CV.

Le texte part ensuite vers le LLM et reste en mémoire pendant l'échange : on
enlève donc dès la lecture ce qui ne sert pas à l'analyse.
Formats : texte collé, .txt, .md, .docx (bibliothèque standard), .pdf (pdftotext).
"""
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any, Literal
from xml.etree import ElementTree

from pydantic import BaseModel, ConfigDict, Field

from premierpas.guardrails import masquer, normaliser
from premierpas.outils.executeur import Outil

EXTENSIONS = (".txt", ".md", ".docx", ".pdf")
OCTETS_MAX = 5_000_000
CARACTERES_MAX = 20_000
CARACTERES_MIN = 80  # en dessous : fichier vide, ou PDF qui n'est qu'une image
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

Probleme = Literal["introuvable", "format", "trop_gros", "illisible", "pdf_impossible", "vide"]

# L'ordre compte : une adresse e-mail contient un nom de domaine, comme un lien.
_COORDONNEES = {
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "lien": re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", re.I),
    "telephone": re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)"),
    "naissance": re.compile(r"\b(?:n[ée]e?\s+le|date de naissance\s*:?)\s*\d{1,2}(?:er)?[\s/.-]+[^\W_]+[\s/.-]+\d{2,4}", re.I),
    "adresse": re.compile(r"\b\d{1,4}\s?(?:bis|ter)?,?\s+(?:rue|avenue|av\.|boulevard|bd|all[ée]e|impasse|chemin|place|quai)\s[^\n|;]{0,60}", re.I),
}


class EntreeDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["cv", "annonce"]
    chemin: str | None = Field(default=None, max_length=500)
    texte: str | None = Field(default=None, max_length=CARACTERES_MAX)


class SortieDocument(BaseModel):
    texte: str = ""
    retires: list[str] = []            # types de coordonnées retirés, jamais les valeurs
    probleme: Probleme | None = None   # une erreur que la personne peut corriger


def trouver_chemin(message: str) -> str | None:
    """« C:\\Docs\\mon cv.pdf », avec ou sans guillemets ; None si ce n'est pas un fichier."""
    texte = message.strip()
    if "\n" in texte:
        return None
    if m := re.search(r"[\"'«]\s*([^\"'«»]+\.[a-zA-Z]{2,4})\s*[\"'»]", texte):
        return m[1]
    if m := re.search(r"(?:[A-Za-z]:[\\/]|\\\\|~[\\/]|(?:^|\s)\.{0,2}/).*\.[a-zA-Z]{2,4}$", texte):
        return m[0].strip()
    return texte if re.fullmatch(r"[^\s?!].{0,150}\.(?:pdf|docx?|odt|txt|md|jpe?g|png)", texte, re.I) else None


def _lire_docx(chemin: Path) -> str:
    with zipfile.ZipFile(chemin) as z:
        if z.getinfo("word/document.xml").file_size > OCTETS_MAX:
            raise ValueError("document trop gros une fois décompressé")
        xml = z.read("word/document.xml")
    if b"<!DOCTYPE" in xml:  # jamais présent dans un vrai .docx ; évite les fichiers piégés
        raise ValueError("document inattendu")
    return "\n".join("".join(t.text or "" for t in p.iter(f"{_W}t")) for p in ElementTree.fromstring(xml).iter(f"{_W}p"))


def _pdftotext() -> str | None:
    """Fourni avec Git pour Windows ; sinon, paquet « poppler »."""
    if trouve := shutil.which("pdftotext"):
        return trouve
    git = shutil.which("git")
    voisin = Path(git).parents[1] / "mingw64" / "bin" / "pdftotext.exe" if git else None
    return str(voisin) if voisin and voisin.exists() else None


def _lire_fichier(brut: str) -> tuple[str, Probleme | None]:
    chemin = Path(brut).expanduser()
    if chemin.suffix.lower() not in EXTENSIONS:
        return "", "format"
    if not chemin.is_file():
        return "", "introuvable"
    if chemin.stat().st_size > OCTETS_MAX:
        return "", "trop_gros"
    try:
        if chemin.suffix.lower() == ".docx":
            return _lire_docx(chemin), None
        if chemin.suffix.lower() == ".pdf":
            if (programme := _pdftotext()) is None:
                return "", "pdf_impossible"
            # Sans « -layout », les lignes d'un même bloc sont fusionnées en une seule.
            sortie = subprocess.run([programme, "-layout", "-enc", "UTF-8", str(chemin.resolve()), "-"],
                                    capture_output=True, timeout=15, check=True).stdout
            # Un grand espace sépare deux colonnes : chacune devient une ligne à part.
            return re.sub(r"[ \t]{3,}", "\n", sortie.decode("utf-8", "replace")), None
        octets = chemin.read_bytes()
        try:
            return octets.decode("utf-8-sig"), None
        except UnicodeDecodeError:
            return octets.decode("cp1252", "replace"), None  # bloc-notes Windows ancien
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, ElementTree.ParseError, subprocess.SubprocessError):
        return "", "illisible"


def anonymiser(texte: str) -> tuple[str, list[str]]:
    """Retire les coordonnées, et le nom quand l'adresse e-mail permet de le reconnaître."""
    retires = [nom for nom, motif in _COORDONNEES.items() if motif.search(texte)]
    lignes = texte.split("\n")
    if email := _COORDONNEES["email"].search(texte):
        morceaux = {m for m in re.split(r"[^a-z]+", normaliser(email[0].split("@")[0])) if len(m) > 2}
        for i, ligne in enumerate(lignes[:5]):
            nom = re.findall(r"[a-z]+", normaliser(ligne))
            # « Camille Durand » : un mot de la ligne figure dans l'adresse e-mail.
            if len(nom) >= 2 and "@" not in ligne and morceaux & set(nom):
                # Une ligne « Camille Durand, comptable » garde le métier.
                lignes[i] = "[nom]" if len(nom) == 2 else re.sub(
                    r"[^\W\d_]+", lambda m: "[nom]" if normaliser(m[0]) in morceaux else m[0], ligne)
                retires.append("nom")
                break
    texte = "\n".join(lignes)
    for nom, motif in _COORDONNEES.items():
        texte = motif.sub(f"[{nom}]", texte)
    return masquer(texte), retires


def _nettoyer(texte: str) -> str:
    lignes = (re.sub(r"\s+", " ", ligne).strip(" •▪●◦·*–—-\t") for ligne in re.split(r"[\n\f\r]", texte))
    return "\n".join(ligne for ligne in lignes if ligne)


def lire_document(entree: EntreeDocument) -> dict[str, Any]:
    texte, probleme = _lire_fichier(entree.chemin) if entree.chemin else (entree.texte or "", None)
    if probleme:
        return {"probleme": probleme}
    texte = _nettoyer(texte[:CARACTERES_MAX])
    if len(texte) < CARACTERES_MIN:
        return {"probleme": "vide"}
    if entree.type == "annonce":
        return {"texte": masquer(texte)}
    texte, retires = anonymiser(texte)
    return {"texte": texte, "retires": retires}


LIRE_DOCUMENT = Outil("lire_document", EntreeDocument, SortieDocument, lire_document,
                      frozenset({"analyser_cv"}), champs_prives=frozenset({"chemin", "texte"}))
