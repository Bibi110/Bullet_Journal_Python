# Utiliser le journal

Lancer le journal, l'ouvrir sur un téléphone, et s'en servir au quotidien. Pour comprendre la méthode elle-même (Future Log, migration, symboles), voir [La méthode Bullet Journal](methode.md).

## Installer et lancer

### En un clic

La façon la plus simple, sans terminal :

| Système | Fichier à ouvrir d'un double-clic |
|---|---|
| Windows | `Lancer BuJo.bat` |
| macOS | `lancer.command` |
| Linux | `lancer.sh` |

- **Premier lancement** : le fichier crée l'environnement Python et
  installe les dépendances (une minute, connexion Internet nécessaire).
- **Ensuite** : le journal démarre et s'ouvre dans le navigateur.
- **Laisser la fenêtre du serveur ouverte** : la fermer arrête le
  journal. Un second double-clic pendant qu'il tourne rouvre seulement le
  navigateur.
- **Téléphone** : page *Sur mon téléphone* du journal, puis scanner le
  QR code (détails plus bas, section « Téléphone et tablette »).

Les données sont enregistrées dans `data/journal.json` et les logs dans
`logs/`.

Premières fois :

- **Python** 3.10 ou plus récent doit être installé :
  <https://www.python.org/downloads/>. Sous Windows, cocher *Add
  python.exe to PATH*.
- **Windows** peut afficher « Windows a protégé votre ordinateur » :
  *Informations complémentaires*, puis *Exécuter quand même*. Le
  pare-feu demande ensuite l'accès aux réseaux privés : l'accepter, sinon
  le téléphone ne pourra pas se connecter.
- **macOS** peut refuser `lancer.command` : clic droit, *Ouvrir*, puis
  *Ouvrir*.

### En ligne de commande

#### Installer (une seule fois)

Avec Anaconda :

```bash
conda env create -f environment.yml
conda activate bujo
```

Avec venv :

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux, macOS
pip install -r requirements-dev.txt
pip install -e ".[web]"
```

`pip install -e` installe le package en mode éditable : il pointe vers
le dossier du dépôt, donc une modification du code est prise en compte
sans réinstaller.

#### Activer l'environnement (à chaque terminal)

| Système | Commande |
|---|---|
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |
| Windows (cmd) | `.venv\Scripts\activate.bat` |
| Linux, macOS | `source .venv/bin/activate` |
| Anaconda | `conda activate bujo` |

Si PowerShell refuse l'activation, l'autoriser une fois :
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

#### Commandes

| Je veux… | Commande |
|---|---|
| Lancer le journal pour tous les appareils | `bujo-start` (comme le double-clic) |
| Lancer le journal sur cet ordinateur seulement | `bujo-web`, puis <http://localhost:8000> |
| Voir la démonstration dans le terminal | `python main.py` |
| Lancer avec Docker | `docker compose up --build` (voir [Déploiement](developpement.md)) |
| Tests, PEP 8, documentation | voir [Développement](developpement.md) |

`python main.py` crée un journal d'exemple, migre et planifie des
tâches, affiche les logs avec les symboles, provoque deux erreurs
attendues, puis écrit `data/demo.json`, `data/novembre-2026.md`,
`logs/debug.log` et `logs/errors.log`.

Si `bujo-web` ou `bujo-start` est introuvable, le package n'est pas
installé dans l'environnement actif : `pip install -e ".[web]"`, ou
`python -m bujo.web.app` / `python -m bujo.web.launcher`.

### Importer la bibliothèque

Tout le code est dans le package `bujo` :

```python
from bujo import BulletJournal        # bon
from bujo.models.task import Task     # bon aussi
from task import Task                 # ancien style, ne fonctionne plus
```

Un script à la racine du dépôt (comme `main.py`) trouve `bujo` sans
installation. Ailleurs, il faut `pip install -e .`.

Une fois le package publié sur PyPI (voir [Déploiement](developpement.md)) :

```bash
pip install bullet-journal-python          # bibliothèque seule
pip install "bullet-journal-python[web]"   # avec l'interface web
```

Le nom installé (`bullet-journal-python`) diffère du nom importé
(`bujo`) : le premier identifie le projet sur PyPI, le second est le
package Python.

## Téléphone et tablette

### Principe

Le journal ne s'installe pas sur le téléphone : il tourne sur un
**ordinateur**, et le téléphone l'affiche dans son navigateur, comme un
site web.

```text
┌────────────────┐     Wi-Fi      ┌──────────────┐
│  Ordinateur    │ ◄────────────► │  Téléphone   │
│  journal lancé │                │  navigateur  │
│  journal.json  │                │              │
└────────────────┘                └──────────────┘
```

- L'ordinateur doit rester allumé, avec le journal lancé.
- Les deux appareils doivent être sur le **même réseau** Wi-Fi.
- Les données restent sur l'ordinateur : tous les appareils voient le
  même journal.

### Mise en place (une seule fois)

1. **Sur l'ordinateur**, double-cliquer `Lancer BuJo.bat` (section
   « Installer et lancer » ci-dessus). Si Windows demande l'accès au
   réseau, cocher **Réseaux privés** et accepter.
2. Dans le journal, ouvrir **Sur mon téléphone** (en bas de la colonne
   de gauche) et **scanner le QR code** avec l'appareil photo du
   téléphone.
3. Sur le téléphone, **ajouter le journal à l'écran d'accueil** :

   | Appareil | Geste |
   |---|---|
   | iPhone, iPad | Dans **Safari** : bouton **Partager** (carré avec une flèche), puis **Sur l'écran d'accueil**, puis **Ajouter**. |
   | Android | Dans **Chrome** : menu **⋮**, puis **Ajouter à l'écran d'accueil** (ou **Installer l'application**). |

Au quotidien : un double-clic sur l'ordinateur, un appui sur l'icône du
téléphone. Le journal s'ouvre en plein écran, comme une application.

### Sans le lanceur

Le lanceur fait écouter le serveur sur le réseau. En ligne de commande,
il faut le demander avec `BUJO_HOST`, sinon seul l'ordinateur peut se
connecter :

```powershell
$env:BUJO_HOST = "0.0.0.0"; bujo-web        # Windows (PowerShell)
```

```bash
BUJO_HOST=0.0.0.0 bujo-web                  # Linux, macOS
```

Avec Docker (`docker compose up -d`), le serveur écoute déjà le réseau.

L'adresse à ouvrir sur le téléphone est `http://<IP de l'ordinateur>:8000`.
La page *Sur mon téléphone* l'affiche ; pour la trouver à la main :
`ipconfig` (Windows, ligne *Adresse IPv4* de la carte Wi-Fi),
`ipconfig getifaddr en0` (macOS) ou `hostname -I` (Linux).

### Dépannage

| Symptôme | Solution |
|---|---|
| La page *Sur mon téléphone* signale que le journal n'est ouvert qu'à l'ordinateur | Fermer le serveur et relancer avec le double-clic, ou avec `BUJO_HOST=0.0.0.0`. |
| Le téléphone n'arrive pas à charger la page | Vérifier que les deux appareils sont sur le même Wi-Fi (couper les données mobiles le temps du test), puis le pare-feu : voir ci-dessous. |
| Ça marche à la maison, pas à l'école | Les réseaux d'école ou publics isolent souvent les appareils entre eux. Activer le partage de connexion du téléphone et y connecter l'ordinateur. |
| L'icône de l'écran d'accueil ne marche plus | La box a donné une nouvelle adresse à l'ordinateur : rescanner le QR code et recréer l'icône. |
| Le navigateur force `https://` | Taper l'adresse complète avec `http://` : le serveur local ne gère pas le HTTPS. |

**Pare-feu Windows** : le réseau Wi-Fi doit être déclaré **privé**
(*Paramètres* → *Réseau et Internet* → *Wi-Fi* → nom du réseau → *Type
de profil réseau*). Si la fenêtre d'autorisation n'est jamais apparue,
ouvrir PowerShell **en administrateur** :

```powershell
New-NetFirewallRule -DisplayName "Bullet Journal" -Direction Inbound `
    -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
```

### Sécurité

Le journal n'a **pas de mot de passe** : toute personne du même réseau
qui connaît l'adresse peut le lire et le modifier. À utiliser sur un
réseau de confiance (maison, partage de connexion), pas sur un Wi-Fi
public. Un accès depuis l'extérieur (4G) demanderait d'héberger le
serveur en ligne, avec authentification et HTTPS.

## L'interface

Une page blanche, une seule couleur d'accent : le magenta, pour les
actions, le jour sélectionné et tout ce qui est accompli. Le thème clair
ou sombre suit le réglage de l'appareil.

- **Téléphone et tablette** : cinq onglets en bas de l'écran (Jour,
  Mois, Futur, Collections, Recherche ; l'index est accessible depuis
  les collections). La ligne d'ajout reste juste au-dessus, à portée
  de pouce.
- **Ordinateur** : navigation dans une colonne à gauche. Sur un grand
  écran, la page du jour ajoute à droite le calendrier du mois, ce qui
  arrive (jours suivants et Future Log) et le bilan de la semaine.

### Les gestes

| Je veux… | Geste |
|---|---|
| Ajouter une entrée | Écrire dans la ligne d'ajout, puis *Ajouter* (ou Entrée) |
| Ouvrir le menu d'une entrée | Toucher son texte, ou le bouton `···` à droite |
| Modifier (titre, description, type, signifiant, heure), abandonner, supprimer | Toucher l'entrée, puis le choix voulu |
| Terminer une tâche | Toucher sa puce entourée `•`, qui devient `×` ; ou toucher la tâche, puis *Terminer* |
| Reporter une tâche à demain | Toucher la tâche, puis *Reporter au JJ/MM* |
| Reporter à une date précise, planifier pour un mois | Toucher la tâche, puis *Autre date…* |
| Remettre à faire une tâche terminée | Toucher son `×`, qui redevient `•` (ou toucher la tâche, puis *Remettre à faire*, aussi pour une tâche abandonnée) |
| Traiter les tâches oubliées les jours précédents | Bandeau en haut de la page du jour : *Faite*, *Reporter ici*, *Abandonner*, ou *Tout reporter* |
| Noter quelque chose pour un jour à venir | Ce mois-ci : page *Mois* ; mois suivants : page *Futur*. Choisir le jour dans le champ *Jour* de la ligne d'ajout, ou le toucher dans le calendrier. Sans jour, l'entrée vaut pour le mois entier |
| Relire un jour passé | Toucher ce jour dans le calendrier de la page *Mois*, ou passer par l'*Index*. On n'y ajoute plus rien ; on peut encore corriger le titre, la description ou le type d'une entrée, et reporter ses tâches à aujourd'hui ou plus tard |
| Placer le curseur dans la ligne d'ajout (clavier) | Touche `n` ou `/` |

### Saisie rapide

La ligne d'ajout reconnaît l'écriture du carnet. Le texte tapé
l'emporte sur les boutons Tâche / Événement / Note :

| Saisie | Résultat |
|---|---|
| `Réviser` | tâche |
| `- Idée de projet` | note |
| `o 14:30 Réunion` | événement à 14 h 30 |
| `* Rendre le TP` | tâche prioritaire |
| `! - Un dictionnaire par identifiant` | note marquée comme idée |

Chaque préfixe est suivi d'une espace : `-5 °C` reste une tâche.
Pendant la frappe, une étiquette indique ce qui est reconnu (par exemple
« Reconnu : Événement à 14:30 ») et le bon type se sélectionne. Les
réglages (signifiant, heure, description) n'apparaissent que pendant la
saisie.

### Les pages

| Page | Contenu |
|---|---|
| Jour | Le journal d'aujourd'hui uniquement : avancement de la journée, tâches restées ouvertes à trier, ce que la page Mois avait prévu pour ce jour, export Markdown. Sur grand écran : à venir et bilan de la semaine. |
| Mois | Le mois en cours : calendrier (un jour passé ouvre sa page, un jour à venir se choisit pour y noter quelque chose), liste des tâches du mois, avancement, migration de fin de mois, entrées prévues dans le Future Log, export Markdown. |
| Futur | [Future Log](methode.md) : calendrier des mois suivants (on choisit un mois, puis un jour ou le mois entier), et liste de tout ce qui est prévu, mois par mois. |
| Collections | Pages thématiques : création, contenu, suppression. |
| Index | Table des matières de toutes les pages (lien dans la page Collections sur téléphone). |
| Recherche | Par mot-clé, type, état, signifiant et période, combinables. |
| Sur mon téléphone | Adresse réseau et QR code (sur ordinateur uniquement). |

### Configuration

Variables d'environnement lues au démarrage :

| Variable | Défaut | Rôle |
|---|---|---|
| `BUJO_DATA` | `data/journal.json` | Fichier JSON du journal |
| `BUJO_LOG_DIR` | `logs` | Dossier des fichiers de log |
| `BUJO_HOST` | `127.0.0.1` (`0.0.0.0` avec le lanceur) | Adresse d'écoute ; `0.0.0.0` ouvre au réseau |
| `BUJO_PORT` | `8000` | Port d'écoute |
| `BUJO_SECRET_KEY` | aléatoire | Clé qui signe les messages de confirmation |

### Fonctionnement

L'interface ({mod}`bujo.web.app`) ne contient aucune règle métier :
chaque page appelle la bibliothèque. Le journal est relu depuis le
fichier JSON à chaque requête et réécrit après chaque modification ; le
serveur ne garde rien en mémoire et peut être arrêté à tout moment.

Le serveur est waitress, conçu pour un usage réel (le serveur intégré à
Flask ne sert qu'au développement). Les formulaires venant d'un autre
site sont refusés (en-tête `Origin`), et les redirections après une
action ne peuvent viser que des pages du journal. Tout fonctionne sans
JavaScript ; le script n'ajoute que du confort (menus repliables,
raccourci clavier, messages qui s'effacent).
