#!/usr/bin/env bash
# Revue de code automatisée d'une branche (MR) par rapport à sa branche cible.
#   1. prépare le contexte : commits, fichiers modifiés, diff (reports/revue/contexte/) ;
#   2. lance la vérification complète : lint, collecte, connectivité, tous les tests (scripts/verifier.sh) ;
#   3. demande à Claude Code une revue selon REVIEW.md et écrit le rapport Markdown.
#
# Usage : bash scripts/revue_mr.sh [options]
#   --cible REF          branche cible de la MR (défaut : origin/main)
#   --source REF         branche relue (défaut : HEAD, la branche courante)
#   --sortie FICHIER     chemin du rapport (défaut : reports/revue/revue-<branche>.md)
#   --repetitions N      exécute la suite N fois pour détecter les tests instables (défaut : 1)
#   --sans-tests         ne lance pas les tests ; réutilise reports/verification/resume.md s'il existe (CI)
#   --sans-claude        prépare seulement le contexte et la vérification (utilisé par /revue-code)
# Code de sortie : 0 si le rapport (ou le contexte) est produit, 1 en cas d'erreur, 2 si mauvaise utilisation.

set -euo pipefail

# Dossier du projet = parent de scripts/. Il peut être un sous-dossier du dépôt Git (ex. depot/app) :
# le diff est alors limité à ce dossier et les chemins sont relatifs à lui (git diff --relative).
PROJET="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJET"
if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "❌ $PROJET n'est pas dans un dépôt Git." >&2
  exit 2
fi

CIBLE="origin/main"
SOURCE="HEAD"
SORTIE=""
REPETITIONS=1
SANS_TESTS=0
SANS_CLAUDE=0

while [ $# -gt 0 ]; do
  case "$1" in
    --cible) CIBLE="${2:?--cible attend une branche}"; shift 2 ;;
    --source) SOURCE="${2:?--source attend une branche}"; shift 2 ;;
    --sortie) SORTIE="${2:?--sortie attend un chemin}"; shift 2 ;;
    --repetitions) REPETITIONS="${2:?--repetitions attend un nombre}"; shift 2 ;;
    --sans-tests) SANS_TESTS=1; shift ;;
    --sans-claude) SANS_CLAUDE=1; shift ;;
    -h | --help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Option inconnue : $1 (voir --help)" >&2; exit 2 ;;
  esac
done

# ---------- 0. Prérequis : échouer tôt, avant de lancer quoi que ce soit ----------
MANQUANTS=()
for fichier in REVIEW.md REVIEW_ARCHITECTURE.md CLAUDE.md .claude/prompts/revue-mr.md \
  docs/revue/MODELE_RAPPORT_REVUE.md scripts/verifier.sh scripts/connectivite.py \
  scripts/resume_resultats.py scripts/verifier_architecture.py; do
  [ -f "$fichier" ] || MANQUANTS+=("$fichier")
done
if [ "${#MANQUANTS[@]}" -gt 0 ]; then
  echo "❌ Fichiers de l'outillage de revue absents de $PROJET :" >&2
  printf '   - %s\n' "${MANQUANTS[@]}" >&2
  echo "   Copier ces fichiers depuis le projet prototype, à ces mêmes chemins." >&2
  exit 2
fi
if [ "$SANS_CLAUDE" -eq 0 ] && ! command -v claude >/dev/null; then
  echo "❌ La commande « claude » est introuvable dans ce terminal." >&2
  echo "   L'extension VS Code ne l'installe pas. Au choix :" >&2
  echo "   - installer Claude Code en ligne de commande : curl -fsSL https://claude.ai/install.sh | bash" >&2
  echo "     puis lancer « claude » une fois pour se connecter ;" >&2
  echo "   - ou, dans le panneau Claude de VS Code, taper : /revue-code $CIBLE" >&2
  echo "   - ou relancer avec --sans-claude pour préparer seulement le contexte et les tests." >&2
  exit 2
fi

# Résout une référence ; tente un « git fetch » pour les branches distantes absentes en local.
resoudre() {
  local ref="$1"
  if ! git rev-parse --verify --quiet "${ref}^{commit}" >/dev/null && [[ "$ref" == origin/* ]]; then
    git fetch --quiet origin "${ref#origin/}" || true
  fi
  git rev-parse --verify --quiet "${ref}^{commit}" || {
    echo "Référence introuvable : $ref" >&2
    exit 2
  }
}

SHA_CIBLE="$(resoudre "$CIBLE")"
SHA_SOURCE="$(resoudre "$SOURCE")"
BASE="$(git merge-base "$SHA_CIBLE" "$SHA_SOURCE")"

NOM_SOURCE="$SOURCE"
[ "$SOURCE" = "HEAD" ] && NOM_SOURCE="$(git rev-parse --abbrev-ref HEAD)"
SLUG="$(printf '%s' "$NOM_SOURCE" | tr -c 'A-Za-z0-9._-' '-')"
SORTIE="${SORTIE:-reports/revue/revue-$SLUG.md}"

# Sous-dossier du dépôt où se trouve le projet (vide si le projet est à la racine).
DOSSIER="$(git rev-parse --show-prefix)"
DOSSIER="${DOSSIER%/}"

CONTEXTE="reports/revue/contexte"
rm -rf "$CONTEXTE"
mkdir -p "$CONTEXTE" "$(dirname "$SORTIE")"

if git diff --quiet --relative "$BASE" "$SHA_SOURCE"; then
  echo "Aucune modification entre $CIBLE et $SOURCE dans ${DOSSIER:-le dépôt} : rien à relire."
  exit 0
fi

# ---------- 1. Contexte de la MR ----------
git diff --relative --unified=10 "$BASE" "$SHA_SOURCE" >"$CONTEXTE/diff.patch"
FICHIERS_MODIFIES="$(git diff --relative --name-only --diff-filter=d "$BASE" "$SHA_SOURCE")"
{
  echo "# Contexte de la merge request"
  echo
  echo "| Élément | Valeur |"
  echo "|---|---|"
  echo "| Branche source | \`$NOM_SOURCE\` (\`$(git rev-parse --short "$SHA_SOURCE")\`) |"
  echo "| Branche cible | \`$CIBLE\` (\`$(git rev-parse --short "$SHA_CIBLE")\`) |"
  echo "| Dossier relu | \`${DOSSIER:-racine du dépôt}\` (chemins relatifs à ce dossier) |"
  echo "| Base commune | \`$(git rev-parse --short "$BASE")\` |"
  echo "| Commits relus | $(git rev-list --count "$BASE..$SHA_SOURCE") |"
  echo "| Bilan | $(git diff --relative --shortstat "$BASE" "$SHA_SOURCE" | sed 's/^ *//') |"
  echo
  echo "## Commits"
  echo
  git log --reverse --format='- `%h` %s (%an, %ad)' --date=short "$BASE..$SHA_SOURCE"
  echo
  echo "## Fichiers modifiés"
  echo
  git diff --relative --name-status "$BASE" "$SHA_SOURCE" | sed 's/^/    /'
  echo
  # Les fichiers sont lus et les tests exécutés sur la copie de travail : elle doit correspondre à la source.
  if [ -n "$FICHIERS_MODIFIES" ] && ! git diff --quiet "$SHA_SOURCE" -- $FICHIERS_MODIFIES; then
    echo "> ⚠️ La copie de travail diffère de \`$NOM_SOURCE\` sur des fichiers de la MR :"
    echo "> les numéros de ligne et les tests peuvent ne pas correspondre. Faire \`git checkout $NOM_SOURCE\`."
  fi
} >"$CONTEXTE/infos.md"

# ---------- 2. Vérification et tests ----------
if [ "$SANS_TESTS" -eq 0 ]; then
  echo "▶ Vérification complète (lint, collecte, connectivité, tests)…"
  if bash scripts/verifier.sh --repetitions "$REPETITIONS" >/dev/null; then
    echo "  ✅ tous les contrôles sont verts"
  else
    echo "  ⚠️ des contrôles sont en échec : voir $CONTEXTE/verification.md (la revue continue)"
  fi
fi
if [ -f reports/verification/resume.md ]; then
  cp reports/verification/resume.md "$CONTEXTE/verification.md"
else
  echo "Aucune vérification disponible : les tests n'ont pas été exécutés pour cette revue." >"$CONTEXTE/verification.md"
fi

echo "✔ Contexte prêt : $CONTEXTE/ (infos.md, diff.patch, verification.md)"
if [ "$SANS_CLAUDE" -eq 1 ]; then
  exit 0
fi

# ---------- 3. Revue par Claude Code (lecture seule) ----------
echo "▶ Revue de code par Claude…"
# Outils limités à la lecture : Claude ne peut ni modifier un fichier ni lancer de commande.
claude -p "$(cat .claude/prompts/revue-mr.md)" \
  --allowedTools "Read Grep Glob" \
  --max-turns 80 >"$SORTIE.tmp"
mv "$SORTIE.tmp" "$SORTIE"
echo "✔ Rapport de revue : $SORTIE"
