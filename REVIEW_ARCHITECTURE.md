# Règles d'architecture du projet de tests

Référentiel d'architecture appliqué par la revue de code (inclus dans `REVIEW.md`).
**En cas de conflit avec une autre règle de `REVIEW.md`, ce fichier prévaut.**

- Chaque règle a un identifiant (`ARCH-x.y`), à citer dans le rapport de revue.
- 🤖 = règle contrôlée automatiquement par `scripts/verifier_architecture.py` : le résultat figure dans
  `verification.md` (section « Architecture »), avec `fichier:ligne`. Reprendre ces constats dans le rapport
  en les vérifiant, et compléter par les règles non automatisables, qui demandent une lecture du code.
- Gravités : 🔴 Bloquant, 🟠 Majeur, 🟡 Mineur, 💡 Suggestion, ❓ Question (définitions : `REVIEW.md` §3).

---

## 1. Structure du projet

| ID | Règle | Gravité |
|---|---|---|
| ARCH-1.1 🤖 | **Miroir `pages/<domaine>` ↔ `tests/e2e/<domaine>`** : un domaine métier = un dossier de chaque côté. Un domaine présent d'un seul côté est un écart. | 🟠 Majeur |
| ARCH-1.2 🤖 | **Un seul fichier à la racine de `pages/` : `base_page.py`** (plus `__init__.py`). Les pages orphelines (`login_page.py`, `cohort_page.py`…) vont dans leur domaine. | 🟠 Majeur |
| ARCH-1.3 🤖 | **Pas de mélange** : soit tout est dans `tests/e2e/<domaine>/`, soit séparation par type (`api/`, `e2e/`) ; jamais des dossiers de domaine à côté de `tests/e2e/`, ni des `test_*.py` directement dans `tests/e2e/` à côté de dossiers de domaine. | 🟠 Majeur |
| ARCH-1.4 🤖 | **Dossiers en `snake_case`**, dans **une seule langue** : `ajout_demande`, `gestion_comite`, `mon_profil` (pas `ajoutDemande`, `editajout`). | 🟡 Mineur |
| ARCH-1.5 | **Un nom de dossier désigne un domaine, pas une action** (`gestion_comite`, pas `editer_comite`). | 🟡 Mineur |
| ARCH-1.6 🤖 | **Éléments racine indispensables** : `config/`, `data/`, `utils/`, `docs/`, `pages/components/`, `.env.example`, `pyproject.toml`, `README.md`. | 🟠 Majeur |

## 2. Rôle de chaque couche

| Couche | Contient | Ne contient pas |
|---|---|---|
| `tests/` | Scénarios et assertions | Sélecteurs, valeurs en dur, fixtures, helpers |
| `pages/` | Locators et actions | Assertions métier, `print`, règles de test |
| `pages/components/` | Éléments partagés (header, modale, `AntSelect`, `AntCollapse`) | Logique d'une seule page |
| `data/` | Constantes, libellés, jeux de données | Secrets réels |
| `utils/` | Helpers techniques (`CapturedRequest`, activation e-mail, env) | Logique de page |

| ID | Règle | Gravité |
|---|---|---|
| ARCH-2.1 | Un élément placé dans une couche qui « ne le contient pas » (tableau ci-dessus). | 🟠 Majeur |
| ARCH-2.2 | Un composant de `pages/components/` qui contient la logique d'une seule page. | 🟠 Majeur |

## 3. Fixtures et `conftest.py`

| ID | Règle | Gravité |
|---|---|---|
| ARCH-3.1 🤖 | **Aucune fixture dans un fichier `test_*.py`.** | 🟠 Majeur |
| ARCH-3.2 🤖 | **Un `conftest.py` par domaine** (`tests/e2e/<domaine>/conftest.py`) ; fixtures communes dans `tests/conftest.py`. | 🟡 Mineur |
| ARCH-3.3 | **Helpers génériques dans `utils/`**, pas dans le fichier de test. | 🟠 Majeur |
| ARCH-3.4 | **Une fixture renvoie un `dataclass`**, pas un tuple. | 🟡 Mineur |
| ARCH-3.5 | **Nettoyage garanti** : `yield` + `finally` pour toute fixture ou tout test qui crée, modifie ou supprime des données. Sans restauration, la suite dérive d'une exécution à l'autre. | 🔴 Bloquant |

## 4. Page Objects

| ID | Règle | Gravité |
|---|---|---|
| ARCH-4.1 | **Un Page Object par page.** | 🟠 Majeur |
| ARCH-4.2 🤖 | **Aucun sélecteur dans les tests** (CSS, XPath, `locator`, `get_by_*`) : tout passe par le PO. | 🟠 Majeur |
| ARCH-4.3 🤖 | **Pas de XPath** ; si un cas l'impose, le centraliser dans `pages/components/`. | 🟠 Majeur |
| ARCH-4.4 | **Pas d'assertions lourdes dans le PO** : seules des méthodes `expect_*` ponctuelles sont tolérées. Le scénario doit être lisible dans le test. | 🟠 Majeur |
| ARCH-4.5 🤖 | **Un PO n'instancie pas un autre PO dans son constructeur** (couplage) : injection ou création à la demande. | 🟠 Majeur |
| ARCH-4.6 🤖 | **Classe trop grosse** (plus de ~250 lignes) : découper en composants (`CategorySelect`…). | 🟠 Majeur |
| ARCH-4.7 🤖 | **Ne pas modifier `page.path` pour naviguer** : méthode dédiée (`goto_page(n)`). | 🟠 Majeur |
| ARCH-4.8 🤖 | **Accès par nom, pas par index** : `cell("email")` plutôt que `cells.nth(2)`. | 🟠 Majeur |
| ARCH-4.9 | **Typage des paramètres et retours** (`-> None`, `-> Locator`) ; `dataclass` typés à la place des `dict` bruts de l'API. | 🟡 Mineur |

## 5. Données de test

| ID | Règle | Gravité |
|---|---|---|
| ARCH-5.1 🤖 | **Aucune valeur en dur dans un test** (mots de passe, e-mails, noms, textes attendus, tailles de pagination) : constantes nommées dans `data/`. Le contrôle automatique détecte e-mails et mots de passe ; les autres valeurs sont à relire. | 🟠 Majeur (🔴 si secret réel) |
| ARCH-5.2 | **Le test ne précise que la valeur qui change** : valeurs par défaut valides dans `fill()`. | 💡 Suggestion |
| ARCH-5.3 | **Données uniques** (inscription, création) via une factory et `unique_id()`. | 🟠 Majeur |
| ARCH-5.4 | **Secrets réels uniquement dans `.env`**, lus via `require_env` / `credentials_or_skip`. | 🔴 Bloquant |
| ARCH-5.5 | **Constantes déjà définies : les importer**, ne pas les redéclarer. | 🟡 Mineur |
| ARCH-5.6 🤖 | **Timeouts en constantes** (`UI_TIMEOUT`), pas de `30000` dispersés. | 🟡 Mineur |

## 6. Fiabilité des tests

| ID | Règle | Gravité |
|---|---|---|
| ARCH-6.1 | **Un test = un comportement** ; `@pytest.mark.parametrize` avec `ids` lisibles pour enchaîner plusieurs cas. | 🟡 Mineur |
| ARCH-6.2 | **Pas de doublon de couverture** entre deux tests. | 🟡 Mineur |
| ARCH-6.3 | **Pas de test qui passe à vide** : vérifier qu'une liste n'est pas vide avant de boucler ou de comparer. | 🔴 Bloquant |
| ARCH-6.4 🤖 | **Pas de boucle `while` sans garde** (limite + erreur explicite). Le contrôle signale chaque `while True` à vérifier. | 🟠 Majeur |
| ARCH-6.5 🤖 | **Pas de `or ""`** qui masque un attribut manquant. | 🟠 Majeur |
| ARCH-6.6 🤖 | **Pas de `sleep`, `wait_for_timeout` ni `wait_for_load_state`** : attendre un élément précis. Attention aux messages éphémères (source d'instabilité). | 🟠 Majeur |
| ARCH-6.7 | **Assertions précises** : message exact plutôt qu'une regex large ou un `or`. | 🟠 Majeur |
| ARCH-6.8 | **`expect(...)` plutôt qu'`assert` sur l'interface** (nouvel essai automatique) ; pour un `assert` brut, un message clair (`request.describe()`). | 🟠 Majeur |
| ARCH-6.9 🤖 | **Pas de lecture instantanée sans nouvel essai** (`all_text_contents()`, `inner_text()`, `text_content()`) pour valider une liste ou un texte dynamique. | 🟠 Majeur |
| ARCH-6.10 | **`pytest.skip` explicite** quand les données manquent (aucune option libre, variable d'environnement absente), avec la raison. | 🟡 Mineur |

## 7. Markers et exécution

| ID | Règle | Gravité |
|---|---|---|
| ARCH-7.1 | **Chaque test a un marker de niveau** : `smoke` ou `regression`. | 🟡 Mineur |
| ARCH-7.2 | **Markers de contrainte** : `destructive`, `webmail`, `api`… ; `pytestmark` au niveau du fichier si tout le fichier est concerné. Un test qui modifie des données sans `destructive` est 🔴 Bloquant. | 🟠 Majeur |
| ARCH-7.3 🤖 | **Markers déclarés dans `pyproject.toml`**, avec `--strict-markers`. | 🟠 Majeur |
| ARCH-7.4 🤖 | **Opt-in par défaut** : `addopts = "-m 'not destructive and not webmail'"` dès qu'un test utilise ces markers. | 🟠 Majeur |
| ARCH-7.5 | **Jamais de `destructive` en production** (garde explicite sur l'environnement). | 🔴 Bloquant |

## 8. Conventions de code

| ID | Règle | Gravité |
|---|---|---|
| ARCH-8.1 🤖 | **Aucun `print(...)` ni `log("SUCCÈS ...")` manuel** ; si utile, un hook unique dans `conftest.py`. | 🟡 Mineur |
| ARCH-8.2 | **Nommage cohérent** : un seul nom par notion (`site_root` **ou** `base_url`) et une seule langue (FR ou EN) pour les noms de tests, pages, variables… | 🟡 Mineur |
| ARCH-8.3 | **Aucun nom de client dans le code réutilisable** (à garder dans `docs/`). | 🟠 Majeur |
| ARCH-8.4 | **Fichier de test court** : il ne contient que des scénarios. | 🟡 Mineur |
| ARCH-8.5 | **Ressources uniques avec nettoyage `yield`** dans tous les tests d'ajout, de modification et de suppression ; compte de profil jetable ou restauré. | 🔴 Bloquant |
