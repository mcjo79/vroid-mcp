# Analyse des développements — VRoid MCP Bridge

**Dépôt** : `D:\divers\vroid` · **Branche** : `main` · **Dernier commit** : `c7367a5` (11/11/2026)
**Version** : 0.15.0 · **Période** : 28/10/2026 → 11/11/2026 (27 commits) · **Analyse** : 16/11/2026

---

## 1. Verdict

En quinze jours, le projet est passé d'un prototype de pont MCP à un produit distribué : **59 outils**,
un installeur Windows NSIS en quatre langues, un mode Linux/Steam Proton, un contexte agent complet
(skill, prompts, ressources) et un export VRM natif sans clic. La couverture fonctionnelle et
l'ingénierie de distribution sont nettement au-dessus de la moyenne d'un projet de cette taille
(110 fichiers suivis, ~12 000 lignes Python + C#).

Le point faible n'est plus la fonctionnalité mais la **vérification** :

1. le plugin C# (la moitié risquée du système) n'a **aucun test automatisé ni build CI** ;
2. 6 des 60 tests Python **échouent sous Windows** (sémantique de chemins POSIX), alors que Windows est
   la plateforme principale ;
3. la dette de maintenance est concentrée dans `mcp_server/vroid_mcp.py` (1 909 lignes, dispatch
   `if/elif`, aucune annotation de type) et dans le couplage à l'API interne de VRoid.

---

## 2. Architecture

```
Assistant (Claude Code/Desktop, DeepSeek Harness)
   │  MCP JSON-RPC sur stdio
   ▼
mcp_server/vroid_mcp.py  (Python, stdlib seule)
   │  HTTP 127.0.0.1:7811, JSON
   ▼
Plugin BepInEx 6 IL2CPP (VRoidMcpBridge/*.cs, dans VRoid)
   │  Harmony + Il2CppInterop, exécution sur le thread principal Unity
   ▼
VRoidCore.Editing.Context (API interne de VRoid Studio)
```

| Couche | Rôle | Volume |
|---|---|---|
| `mcp_server/` | Protocole MCP écrit à la main (JSON-RPC), 59 outils, help 4 langues, prompts, ressources `vroid://agent/`, cache des presets, traduction de chemins Proton | 4 463 lignes Python (7 fichiers) |
| `VRoidMcpBridge/` | Serveur HTTP local + interop VRoid (paramètres, cheveux, textures, export VRM, cycle de vie) | 3 537 lignes C# (23 fichiers) |
| `installer/` | Build de release (Python 3.12 embarqué, roues épinglées SHA-256), NSIS, installateur Linux, enregistrement Claude/DSH | 1 592 lignes Python + NSIS (~20 Ko) |
| `tests/` | Suite hors ligne (protocole, aide, cache, framing, Proton, installeur) | 763 lignes, 60 tests |
| `tools/` | Générateurs de référence, feuilles de contact, sondes de diagnostic | 1 674 lignes |
| `website/` | Site 4 langues (33 fichiers, 1,1 Mo) publié par GitHub Pages | — |

Deux décisions structurantes méritent d'être soulignées, car elles sont documentées dans le code :

- **`TcpListener` + parseur HTTP minimal** au lieu de `HttpListener` : sous Wine/Proton, `HTTP.sys`
  accepte la première requête puis reste muet (`VRoidMcpBridge/HttpBridge.cs:15-21`).
- **File de tâches vers le thread Unity** (`MainThread.Pump`, patch Harmony sur
  `VRoidCoreModelUpdater.LateUpdate`) : toute modification du modèle doit passer par là, sinon crash IL2CPP.

---

## 3. Surface fonctionnelle (59 outils)

| Domaine | Nb | Outils |
|---|---|---|
| Cycle de vie | 6 | `status`, `create`, `open`, `save`, `main_menu`, `exit` |
| Paramètres & navigation | 10 | `list_groups`, `sections`, `categories`, `enter`, `set_param`, `get_params`, `get_item_params`, `set_blendshape`, `set_bone`, `set_color` |
| Textures & couleurs | 5 | `colorize`, `list_layers`, `recolor_layer`, `export_layer`, `import_layer` |
| Cheveux | 13 | matériaux, couleurs, groupes procéduraux/brush, points de mèche, duplication, os de cheveux |
| Presets, cache, tenue | 11 | `list_presets`, `apply_preset`, `apply_custom`, `remove_item`, `clothing_colors`, `begin_clothing_edit`, 5 outils de cache |
| Rendu, corps, cadrage | 10 | `screenshot`, `camera`, `face_preview`, `measure`, `set_body_size`, `framing_*`, `undo`, `redo` |
| Export VRM | 2 | `export_vrm`, `export_vrm_options` |
| Méta | 2 | `help`, `batch` |

S'y ajoutent 4 prompts MCP (`start`, `character`, `export_vrm`, `help`), 13 ressources
`vroid://agent/...` et un skill `vroid-studio` (76 lignes) installé dans Claude Code et DeepSeek Harness.

---

## 4. Trajectoire de développement

| Version | Date | Apport principal |
|---|---|---|
| — | 28/10 | Pont MCP complet (plugin + serveur), installeur et paquet de release |
| 0.11 | 29/10 | Export VRM natif automatisé, documentation 4 langues, mode minimisé |
| 0.12 | 29/10 | Installeur NSIS, Python 3.12 embarqué, connecteur DeepSeek Harness, fiabilité VRoid 2.16 |
| 0.13 | 30/10 | Skill, prompts, ressources MCP, référence agent anglaise générée |
| 0.14 | 30/10 | `vroid_get_item_params`, curseurs de forme des vêtements (53 outils) |
| 0.15 | 11/11 | Linux/Steam Proton, édition fine des mèches (59 outils) |

Trois phases nettes :

1. **28–29/10 — fondations et distribution** : le cœur technique (interop, export VRM) est suivi
   immédiatement par l'installeur, le Python embarqué et le site. Choix assumé : rendre le produit
   installable avant d'élargir les fonctionnalités.
2. **30/10 — contexte agent** : skill, prompts, ressources, référence anglaise. C'est la phase qui
   transforme un serveur MCP en produit utilisable par un assistant sans configuration.
3. **11/11 — portabilité et finition** : Linux/Proton puis édition des mèches. Un seul jour pour
   ~2 900 lignes (Proton + cheveux), ce qui explique la densité de code non testé de cette livraison.

Volume : **23 751 insertions** sur 27 commits ; les cinq versions sont étiquetées (`v0.11.0` → `v0.15.0`).

---

## 5. Points forts d'ingénierie

- **Documentation générée depuis le registre vivant** : `tools/gen_reference.py` et
  `tools/gen_agent_reference_en.py` produisent `docs/REFERENCE.md` et `docs/AGENT_REFERENCE_EN.md` à
  partir des outils réellement exposés. Un test vérifie que chaque section de ressources existe dans la
  référence installée. C'est le bon remède au décalage documentation/code.
- **Cache des presets robuste** : verrou par fichier avec expiration à 60 s (`preset_cache.py:318-335`),
  écriture atomique `os.replace`, et surtout des garde-fous testés — une liste vide ne vide pas le cache,
  un objet personnalisé illisible n'est pas marqué supprimé.
- **Chaîne d'approvisionnement maîtrisée** : Python embarqué et roues numpy/Pillow épinglés par SHA-256
  (`installer/build_release.py:37-61`), archive BepInEx vérifiée, sauvegarde de BepInEx 5 avant migration,
  extraction ZIP protégée contre la traversée de répertoires (test dédié).
- **Séparation nette des coûts** : `PIL`/`numpy` importés paresseusement (`labeler.py`, `preset_cache.py`) ;
  le serveur reste utilisable sans ces dépendances (aide, paramètres, presets).
- **Post-mortem conservé** : `echecexport.md` documente l'échec de l'automatisation souris, la piste
  `VRMExportScreen.ViewModel` sans contexte, puis la solution `PhotoBoothViewModel`
  + `OnVRM1SettingChanged`. Rare et précieux pour la maintenance.
- **Compatibilité ascendante du pont** : le serveur tolère un plugin antérieur (`vroid_mcp.py:828`,
  `:1311`) au lieu d'échouer.

---

## 6. État vérifié le 16/11/2026

### Tests hors ligne

`python -m unittest discover -s tests -v` → **60 tests, 54 OK, 6 échecs**, tous des échecs de
**sémantique de chemins**, jamais des échecs d'assertion fonctionnelle :

| Test | Symptôme | Cause |
|---|---|---|
| `test_drive_letters` | `Z:\\home\a` au lieu de `Z:\home\a` | `os.path.normpath` sous Windows laisse le séparateur initial, puis `lstrip("/")` ne le retire pas (`proton_paths.py`, `to_windows`) |
| `test_host_to_windows_and_back` | idem, aller-retour | même cause |
| `test_request_and_response_are_translated` | idem dans le corps JSON | même cause |
| `test_json_walkers_only_touch_file_fields` | idem | même cause |
| `test_parse_drives` | `D:\mnt\data` au lieu de `/mnt/data` | `os.path.isabs`/`_norm` interprètent les chemins POSIX avec la sémantique Windows |
| `RegistrationEnvTests.test_env_args` | `\prefix` au lieu de `/prefix` | même famille |

Conclusion : **le code Proton est correct sous Linux**, sa cible — il suppose simplement la sémantique
POSIX des chemins — mais la suite n'est pas portable sur la plateforme principale du projet. Un
`posixpath` explicite, ou un `skipUnless(sys.platform.startswith("linux"))`, réglerait les six cas.

### Cache des presets

1 865 entrées cataloguées, 1 837 icônes natives, **119 vignettes** seulement : le cache est riche en
métadonnées mais les vignettes « situation » n'ont été construites que pour une minorité de catégories.

### Artefacts locaux (ignorés par Git)

| Dossier | Poids |
|---|---|
| `out/` | 1,4 Go (23 316 fichiers) |
| `dist/` | 301 Mo (paquet v0.12 local) |
| `work/` | 90 Mo (personnages, planches, dump) |

Rien n'est versionné (bon point), mais ~1,8 Go traînent dans l'espace de travail.

---

## 7. Risques et dette

| # | Risque | Preuve | Sévérité |
|---|---|---|---|
| R1 | **Plugin C# non testé, non compilé en CI** | Aucun test `.cs` ; `tests.yml` ne lance que Python, `pages.yml` publie le site | **Haute** |
| R2 | **Couplage à l'API interne de VRoid** | Patches Harmony, réflexion sur `VRoidCore.Editing.Context`, `PhotoBoothViewModel` ; une mise à jour de VRoid peut tout casser | **Haute** (accepté, documenté) |
| R3 | **Suite de tests non portable Windows** | 6 échecs ci-dessus alors que Windows est la cible principale | ~~Moyenne~~ **corrigé** |
| R4 | **Monolithe `vroid_mcp.py`** | 1 909 lignes, liste `TOOLS` de ~570 lignes, dispatch `if/elif`, 0 annotation | Moyenne |
| R5 | **Version dupliquée 5 fois** | `csproj`, `Plugin.cs`, `VRoidApi.cs`, `vroid_mcp.py:1844`, `gen_agent_reference_en.py:572` | Moyenne |
| R6 | **Incohérence documentaire** | Site EN : « 53 MCP tools » en méta et feuille de route (`index.html:30`, `:570`) mais « 59 tools » dans la section outils (`:439`) ; site JA reste à 53 ; README ja/zh = résumés de 6 Ko contre 24 Ko en anglais | Moyenne |
| R7 | **Pont HTTP sans authentification** | `TcpListener` sur 127.0.0.1:7811, aucune vérification de jeton, d'origine ou de type de contenu ; `/save`, `/import_layer`, `/exit` sont destructifs | Moyenne (CSRF local via une page web) |
| R8 | **Dépendances de test non épinglées** | CI installe `pillow numpy` sans version, alors que la release épingle des roues | Basse |
| R9 | **Couverture fonctionnelle réelle faible** | Les tests vérifient les métadonnées, l'aide, le cache et les chemins ; les 59 outils ne sont pas exercés (impossible sans VRoid, mais aucun faux pont ne le simule) | Basse |
| R10 | **Pas de CHANGELOG** | Les tags existent, l'historique est lisible, mais aucun fichier de versions pour les utilisateurs | Basse |

---

## 8. Recommandations

### P0 — gains immédiats (1 à 2 jours)

1. **Rendre les tests portables** : `import posixpath` dans `proton_paths.py` (ou `skipUnless` Linux).
   La suite redevient verte sur Windows, ce qui restaure la promesse du README.
2. **Source unique de version** : un `version.py` généré (ou `Directory.Build.props` côté C#), plus un
   test qui compare `csproj` / `Plugin.cs` / `vroid_mcp.py`. Évite une release où le serveur annonce une
   version et le plugin une autre.
3. **Aligner le site** : remplacer les « 53 » restants par « 59 » (EN et JA), et vérifier les chiffres
   par un test de cohérence (regex sur `index.html`) puisque les métadonnées ne sont pas générées.
4. **Test de contrat pont ↔ serveur** : extraire les routes de `HttpBridge.cs` et vérifier que chaque
   chemin appelé par `call_bridge` existe. Test statique, sans VRoid, qui attrape les fautes de frappe.

### P1 — consolidation (1 à 2 semaines)

5. **Authentifier le pont** : jeton aléatoire écrit par le plugin et lu par le serveur (variable
   d'environnement), refus des requêtes sans en-tête, contrôle d'`Origin`. Ferme le CSRF local à coût
   quasi nul.
6. **Découper `vroid_mcp.py`** : `tools/lifecycle.py`, `tools/params.py`, `tools/hair.py`,
   `tools/presets.py`, `tools/export.py`, avec un registre déclaratif. Ajouter `ruff` et des annotations
   progressives ; le fichier est aujourd'hui le principal frein à l'ajout du 60e outil.
7. **Faux pont pour tests d'intégration** : un serveur HTTP de test qui répond des charges JSON
   enregistrées permettrait de tester `call_bridge`, `run_tool` et les erreurs des 20 outils les plus
   utilisés.
8. **CHANGELOG.md** alimenté à chaque tag, et notes de release reprenant les sections « What's new ».

### P2 — finition

9. Compléter les README ja/zh (ou les étiqueter explicitement « résumé »), et traduire `REFERENCE.md`
   si le public japonais/chinois est visé.
10. Script `tools/clean.py` ou cible documentée pour purger `out/`, `dist/` et `work/`.
11. Matrice CI `ubuntu-latest` + `windows-latest` sur les tests Python, une fois R3 corrigé.

---

## 9. Ce que cette analyse ne couvre pas

VRoid Studio n'était pas lancé : le comportement réel du pont, l'export VRM, la qualité des vignettes
et les 59 outils n'ont pas été exercés. Les conclusions portent sur le code, les tests hors ligne,
l'historique Git et les artefacts présents. Les tests ont été exécutés sur Windows, avec Python 3.12.

---

## 10. Conclusion

Le projet a franchi en deux semaines le trajet que beaucoup de projets mettent des mois à faire :
prototype → outil installable → contexte agent → portabilité Linux. La discipline de distribution
(checksums, sauvegardes, installeur sans admin, documentation générée) est le vrai point fort.

La prochaine étape n'est pas d'ajouter des outils, mais de **protéger ce qui existe** : tests portables,
test de contrat entre les deux processus, version unique, et authentification d'un pont local qui peut
écrire des fichiers. Ce sont des chantiers courts, à fort rendement, qui sécurisent la maintenance avant
la prochaine mise à jour de VRoid — le risque R2, lui, restera structurel.

---

## 11. Suivi — corrections de documentation du 16/11/2026

- **Site, quatre langues** : index des outils porté de 53 à 59 (ajout des six outils de mèches de la 0.15),
  badges et compteurs alignés, support Linux/Steam Proton documenté (installation, prérequis, feuille de
  route, JSON-LD, FAQ EN/FR), notes « 0.12 » remplacées par « 0.15 », `lastmod` du sitemap mis à jour.
- **`tools/gen_site_tools.py`** : l'index du site est désormais réellement généré depuis le registre
  (`--check` signale une dérive) ; la mention « generated from the live MCP registry » est vraie.
- **README EN/FR** : résumés ja/zh annoncés comme tels, générateur documenté, portabilité POSIX des tests
  signalée (R3 documenté, pas corrigé).
- **README ja/zh** : marqués comme résumés, commandes d'installation Linux ajoutées.
- **`website/README.md`** : procédure de mise à jour de l'index.
- **Tests** : les six échecs Windows sont corrigés (`proton_paths` suit la convention du chemin hôte,
  le test d'installeur enregistre des chemins POSIX). La suite passe de 60 à **115 tests**, avec quatre
  modules : `test_protocol` (serveur réel en stdio), `test_tools` (schémas, dispatch, charge utile des
  appels), `test_docs` (références, site, versions), `test_preset_cache` (clés, recherche, annotations,
  cadrage). CI élargie à `ubuntu-latest` et `windows-latest`, et déclenchée aussi par les
  modifications de documentation puisque les tests couvrent le site et les références.
- **Schémas d'outils** : douze descriptions d'arguments manquantes ajoutées (batch, framing, recolor,
  annotate, caméra) avec leur traduction anglaise.

Reste ouvert : R1 (tests du plugin C#), R2 (couplage à l'API VRoid), R4 (découpage de `vroid_mcp.py`),
R5 (source unique de version), R7 (authentification du pont).
