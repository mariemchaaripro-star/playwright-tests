"""Contrôle automatique des règles d'architecture marquées 🤖 dans REVIEW_ARCHITECTURE.md.

Analyse la structure des dossiers et le code (texte et arbre syntaxique Python) du projet, puis
écrit un tableau Markdown des écarts : règle, gravité, fichier:ligne, constat. Les règles qui
demandent du jugement (rôle d'une couche, doublon de couverture…) restent à la revue de code.

Usage : python scripts/verifier_architecture.py
Code de sortie : 0 si aucun écart Bloquant ou Majeur, 1 sinon.
"""

import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

PROJET = Path(__file__).resolve().parent.parent
IGNORES = {"__pycache__", ".venv", "venv", "node_modules", "reports", "test-results"}
DOSSIERS_DE_TYPE = {"e2e", "api", "unit", "integration"}
ELEMENTS_RACINE = [
    "config/", "data/", "utils/", "docs/", "pages/components/",
    ".env.example", "pyproject.toml", "README.md",
]  # fmt: skip
TAILLE_MAX_CLASSE = 250
SNAKE_CASE = re.compile(r"^[a-z][a-z0-9_]*$")
ORDRE_GRAVITE = {"🔴 Bloquant": 0, "🟠 Majeur": 1, "🟡 Mineur": 2, "❓ Question": 3}


@dataclass
class Ecart:
    regle: str
    gravite: str
    emplacement: str
    constat: str


ECARTS: list[Ecart] = []


def ecart(regle: str, gravite: str, chemin: Path | str, ligne: int | None, constat: str) -> None:
    relatif = chemin.relative_to(PROJET) if isinstance(chemin, Path) else chemin
    emplacement = f"{relatif}:{ligne}" if ligne else str(relatif)
    ECARTS.append(Ecart(regle, gravite, emplacement, constat))


def fichiers_python(dossier: Path) -> list[Path]:
    if not dossier.is_dir():
        return []
    return sorted(
        f for f in dossier.rglob("*.py") if not IGNORES.intersection(f.relative_to(PROJET).parts)
    )


def sous_dossiers(dossier: Path) -> list[Path]:
    if not dossier.is_dir():
        return []
    return sorted(d for d in dossier.iterdir() if d.is_dir() and d.name not in IGNORES)


# ---------------------------------------------------------------- 1. Structure du projet


def controler_structure() -> None:
    pages, tests, e2e = PROJET / "pages", PROJET / "tests", PROJET / "tests" / "e2e"

    for element in ELEMENTS_RACINE:
        if not (PROJET / element).exists():
            ecart("ARCH-1.6", "🟠 Majeur", element, None, "élément racine indispensable absent")

    for fichier in sorted(pages.glob("*.py")) if pages.is_dir() else []:
        if fichier.name not in {"base_page.py", "__init__.py"}:
            ecart(
                "ARCH-1.2", "🟠 Majeur", fichier, None,
                "page à la racine de pages/ : la déplacer dans pages/<domaine>/",
            )  # fmt: skip

    if pages.is_dir() and e2e.is_dir():
        domaines_pages = {d.name for d in sous_dossiers(pages)} - {"components"}
        domaines_tests = {d.name for d in sous_dossiers(e2e)}
        for nom in sorted(domaines_pages - domaines_tests):
            ecart("ARCH-1.1", "🟠 Majeur", f"pages/{nom}/", None, f"pas de tests/e2e/{nom}/")
        for nom in sorted(domaines_tests - domaines_pages):
            ecart("ARCH-1.1", "🟠 Majeur", f"tests/e2e/{nom}/", None, f"pas de pages/{nom}/")

    domaines_hors_e2e = [d for d in sous_dossiers(tests) if d.name not in DOSSIERS_DE_TYPE]
    if e2e.is_dir() and domaines_hors_e2e:
        noms = ", ".join(f"{d.name}/" for d in domaines_hors_e2e)
        constat = f"mélange : e2e/ et dossiers de domaine ({noms})"
        ecart("ARCH-1.3", "🟠 Majeur", "tests/", None, constat)
    if e2e.is_dir() and sous_dossiers(e2e):
        for fichier in sorted(e2e.glob("test_*.py")):
            ecart(
                "ARCH-1.3", "🟠 Majeur", fichier, None,
                "test à la racine de tests/e2e/ alors que des dossiers de domaine existent",
            )  # fmt: skip

    for racine in ("pages", "tests", "data", "utils", "config"):
        for dossier in (PROJET / racine).rglob("*") if (PROJET / racine).is_dir() else []:
            if dossier.is_dir() and not IGNORES.intersection(dossier.relative_to(PROJET).parts):
                if not dossier.name.startswith(".") and not SNAKE_CASE.match(dossier.name):
                    ecart("ARCH-1.4", "🟡 Mineur", f"{dossier.relative_to(PROJET)}/", None,
                          "nom de dossier pas en snake_case")  # fmt: skip

    if e2e.is_dir():
        for domaine in sous_dossiers(e2e):
            if not (domaine / "conftest.py").exists():
                ecart("ARCH-3.2", "🟡 Mineur", f"{domaine.relative_to(PROJET)}/", None,
                      "pas de conftest.py pour ce domaine")  # fmt: skip


# ---------------------------------------------------------------- Règles ligne par ligne


@dataclass(frozen=True)
class Motif:
    regle: str
    gravite: str
    expression: str
    constat: str
    dossiers: tuple[str, ...] = ("tests", "pages", "utils")
    tests_seulement: bool = False  # True : seulement les fichiers test_*.py


MOTIFS = [
    Motif("ARCH-3.1", "🟠 Majeur", r"^\s*@pytest\.fixture",
          "fixture dans un fichier de test", ("tests",), tests_seulement=True),
    Motif("ARCH-4.2", "🟠 Majeur", r"\.(locator|get_by_\w+)\(|page\.\$",
          "sélecteur dans un test", ("tests",), tests_seulement=True),
    Motif("ARCH-4.3", "🟠 Majeur", r"xpath=|[\"']\s*//\w",
          "XPath (hors pages/components/)", ("tests", "pages")),
    Motif("ARCH-4.7", "🟠 Majeur", r"\b\w+\.path\s*=[^=]",
          "modification de .path pour naviguer", ("tests", "pages")),
    Motif("ARCH-4.8", "🟠 Majeur", r"\.nth\(|\.first\b|\.last\b",
          "accès par index : accéder par nom", ("tests", "pages")),
    Motif("ARCH-5.1", "🟠 Majeur", r"[\w.+-]+@[\w-]+\.[a-z]{2,}",
          "adresse e-mail en dur dans un test", ("tests",), tests_seulement=True),
    Motif("ARCH-5.1", "🟠 Majeur", r"(password|mot_de_passe|pwd)\w*\s*[=:]\s*[\"'][^\"']+[\"']",
          "mot de passe en dur", ("tests", "pages")),
    Motif("ARCH-5.6", "🟡 Mineur", r"timeout\s*=\s*\d{3,}",
          "timeout numérique : utiliser une constante"),
    Motif("ARCH-6.4", "❓ Question", r"^\s*while\s+True\b",
          "boucle while True : vérifier la limite et l'erreur explicite"),
    Motif("ARCH-6.5", "🟠 Majeur", r"\bor\s+(\"\"|'')",
          "« or \"\" » masque une valeur manquante"),
    Motif("ARCH-6.6", "🟠 Majeur", r"time\.sleep\(|wait_for_timeout\(|wait_for_load_state\(",
          "attente fixe ou globale : attendre un élément précis"),
    Motif("ARCH-6.9", "🟠 Majeur", r"all_(text_contents|inner_texts)\(|inner_text\(|text_content\(",
          "lecture instantanée sans nouvel essai : préférer expect(...)", ("tests", "pages")),
    Motif("ARCH-8.1", "🟡 Mineur", r"^\s*print\(|\blog\(\s*[\"']\s*SUCC",
          "print / log manuel"),
]  # fmt: skip


def controler_motifs() -> None:
    for motif in MOTIFS:
        expression = re.compile(motif.expression)
        for dossier in motif.dossiers:
            for fichier in fichiers_python(PROJET / dossier):
                if motif.tests_seulement and not fichier.name.startswith("test_"):
                    continue
                if motif.regle == "ARCH-4.3" and "components" in fichier.parts:
                    continue  # XPath toléré s'il est centralisé dans un composant
                lignes = fichier.read_text(encoding="utf-8").splitlines()
                for numero, ligne in enumerate(lignes, 1):
                    if expression.search(ligne.split("#", 1)[0]):
                        extrait = ligne.strip()[:70]
                        ecart(motif.regle, motif.gravite, fichier, numero,
                              f"{motif.constat} : `{extrait}`")  # fmt: skip


# ---------------------------------------------------------------- 4. Page Objects (AST)


def controler_page_objects() -> None:
    for fichier in fichiers_python(PROJET / "pages"):
        try:
            arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        except SyntaxError as erreur:
            ecart("SYNTAXE", "🔴 Bloquant", fichier, erreur.lineno, "fichier Python invalide")
            continue
        for classe in (n for n in ast.walk(arbre) if isinstance(n, ast.ClassDef)):
            taille = (classe.end_lineno or classe.lineno) - classe.lineno + 1
            if taille > TAILLE_MAX_CLASSE:
                constat = f"classe {classe.name} de {taille} lignes : découper en composants"
                ecart("ARCH-4.6", "🟠 Majeur", fichier, classe.lineno, constat)
            for methode in classe.body:
                if isinstance(methode, ast.FunctionDef) and methode.name == "__init__":
                    for appel in (n for n in ast.walk(methode) if isinstance(n, ast.Call)):
                        nom = getattr(appel.func, "id", getattr(appel.func, "attr", ""))
                        if nom.endswith("Page") and nom != classe.name:
                            ecart("ARCH-4.5", "🟠 Majeur", fichier, appel.lineno,
                                  f"{classe.name}.__init__ instancie {nom} (couplage)")  # fmt: skip


# ---------------------------------------------------------------- 7. Markers


def controler_markers() -> None:
    pyproject, pytest_ini = PROJET / "pyproject.toml", PROJET / "pytest.ini"
    config = pyproject.read_text(encoding="utf-8") if pyproject.exists() else ""
    if "[tool.pytest.ini_options]" not in config or "markers" not in config:
        source = "pytest.ini" if pytest_ini.exists() else "nulle part"
        constat = f"markers non déclarés dans [tool.pytest.ini_options] (actuellement : {source})"
        ecart("ARCH-7.3", "🟠 Majeur", "pyproject.toml", None, constat)
    elif "--strict-markers" not in config:
        ecart("ARCH-7.3", "🟠 Majeur", "pyproject.toml", None, "--strict-markers absent de addopts")

    configuration = config + (pytest_ini.read_text(encoding="utf-8") if pytest_ini.exists() else "")
    for marker in ("destructive", "webmail"):
        utilise = any(
            f"mark.{marker}" in f.read_text(encoding="utf-8")
            for f in fichiers_python(PROJET / "tests")
        )
        if utilise and f"not {marker}" not in configuration:
            constat = f"tests « {marker} » non exclus par défaut (addopts -m 'not {marker}')"
            ecart("ARCH-7.4", "🟠 Majeur", "pyproject.toml", None, constat)


def main() -> int:
    controler_structure()
    controler_motifs()
    controler_page_objects()
    controler_markers()

    print("## Architecture (REVIEW_ARCHITECTURE.md, règles 🤖)\n")
    if not ECARTS:
        print("✅ Aucun écart détecté par le contrôle automatique.")
        return 0

    ECARTS.sort(key=lambda e: (ORDRE_GRAVITE.get(e.gravite, 9), e.regle, e.emplacement))
    graves = sum(1 for e in ECARTS if ORDRE_GRAVITE.get(e.gravite, 9) <= 1)
    print(f"{len(ECARTS)} écart(s), dont {graves} Bloquant(s) ou Majeur(s).\n")
    print("| Règle | Gravité | Emplacement | Constat |\n|---|---|---|---|")
    for e in ECARTS:
        constat = e.constat.replace("|", "\\|")
        print(f"| {e.regle} | {e.gravite} | `{e.emplacement}` | {constat} |")
    return 1 if graves else 0


if __name__ == "__main__":
    sys.exit(main())
