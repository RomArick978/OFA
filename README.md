# OFA CR22

Plateforme automatisée de veille stratégique Once For All (CR22) : collecte RSS/web/LinkedIn, qualification, base Excel 18 colonnes, diffusion par email.

## Fonctionnalités

- Sources : RSS, Google Alerts, pages web, LinkedIn public
- Lentilles (filtres mots-clés)
- Pipeline automatique (règles ou IA)
- Base veille + export Excel
- Diffusion par canal (CODIR, Newsletter…) + envoi email
- **Whitelist** : accès réservé par email

---

## Démarrage local

**Prérequis :** Python 3.12+, Node.js 20+

```powershell
copy backend\.env.example backend\.env
# Éditer backend\.env

.\start-backend.bat    # http://127.0.0.1:8000
.\start-frontend.bat   # http://localhost:5173
```

En local, `AUTH_ENABLED=false` par défaut (pas de login).

---

## GitHub perso

Repo : [RomArick978/OFA](https://github.com/RomArick978/OFA) (code poussé sur `main`)

Pour renommer en **OFA-CR22** : GitHub → *Settings* → *Repository name* → `OFA-CR22`, puis :

```powershell
git remote set-url origin https://github.com/RomArick978/OFA-CR22.git
```

**Ne jamais pousser :** `backend/.env`, `data/veille.db`, `node_modules/`

---

## Déploiement en ligne (Render) avec whitelist

### 1. Pousser sur GitHub

Créez un repo vide sur GitHub, puis poussez le code (voir ci-dessus).

### 2. Déployer sur [Render](https://render.com)

1. **New → Blueprint** (ou Web Service Docker)
2. Connectez votre repo GitHub `OFA-CR22`
3. Render détecte `render.yaml` automatiquement

### 3. Variables d'environnement (Render Dashboard)

| Variable | Exemple | Obligatoire |
|----------|---------|-------------|
| `AUTH_ENABLED` | `true` | Oui |
| `AUTH_SECRET` | chaîne aléatoire 32+ car. | Oui |
| `APP_PASSWORD` | mot de passe partagé | Oui |
| `ALLOWED_EMAILS` | `vous@mail.com,autre@mail.com` | Oui |
| `COOKIE_SECURE` | `true` | Oui (HTTPS) |
| `ALLOWED_ORIGINS` | `https://ofa-veille.onrender.com` | Oui |
| `OPENAI_API_KEY` | sk-… | Optionnel |
| `SMTP_*` | config email | Optionnel |

### 4. Accès

Ouvrez l’URL Render → page de **connexion** → email whitelist + mot de passe.

---

## Docker (local ou VPS)

```powershell
copy backend\.env.example backend\.env
# Configurer AUTH_ENABLED=true et whitelist

docker compose up --build
```

→ http://localhost:8000 (frontend + API unifiés)

---

## Whitelist — comment ça marche

1. Seuls les emails listés dans `ALLOWED_EMAILS` peuvent se connecter
2. Mot de passe unique défini par `APP_PASSWORD`
3. Session JWT 72h (cookie sécurisé en HTTPS)
4. Toutes les routes `/api/*` sont protégées sauf `/api/auth/*` et `/api/health`

Pour ajouter un utilisateur : ajoutez son email dans `ALLOWED_EMAILS` sur Render et redéployez (ou mettez à jour `.env`).

---

## Structure

```
ofa/
├── backend/          # FastAPI + SQLite
├── frontend/         # React + Vite
├── data/             # Excel référence + veille.db
├── Dockerfile        # Build production
├── render.yaml       # Déploiement Render
└── docker-compose.yml
```

---

## Licence

Usage personnel / interne OFA.
