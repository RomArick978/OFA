from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_REFERENCE = DATA_DIR / "OFA-Veille-reference.xlsx"

COLUMNS = [
    "ID",
    "Date publication",
    "Précision date",
    "Dans fenêtre 30j",
    "Actualité chaude",
    "Type source",
    "Catégorie",
    "Titre",
    "Source",
    "URL",
    "Résumé",
    "Pourquoi c'est important",
    "Impact OFA",
    "Persona",
    "Opportunité OFA",
    "Score /10",
    "Diffusion",
    "Mots-clés",
]

CATEGORIES = [
    "Réglementation & Veille législative",
    "Contrôles & Risques juridiques",
    "Vigilance & Gouvernance fournisseurs",
    "Travail illégal & Sous-traitance",
    "ESG & Durabilité",
    "Marché, Innovation & Concurrence",
]

SOURCE_TYPES = [
    "Institutionnel",
    "Concurrent",
    "Presse BTP",
    "Cabinet d'avocats / Juridique",
    "Conseil / Audit",
    "Média ESG",
    "Média Intelligence Économique",
    "LinkedIn",
    "Association professionnelle",
    "Autre",
]

IMPACT_LEVELS = ["Faible", "Moyen", "Fort", "Critique"]

PERSONAS = [
    "Juridique",
    "Produit",
    "CSM",
    "Sales",
    "Marketing",
    "Achats",
    "Travaux",
    "Direction",
]

OPPORTUNITIES = [
    "CODIR",
    "Comité édito",
    "Newsletter",
    "Livre blanc",
    "Webinar",
    "Battlecard concurrentielle",
    "Argumentaire Sales",
    "Produit",
    "Communication client",
]

DIFFUSION = [
    "Archive",
    "Veille",
    "Newsletter",
    "Comité édito",
    "CODIR",
]

COMPETITORS = [
    "Provigis",
    "Aprovall",
    "Othentis",
    "AddWorking",
    "Attestation Légale",
    "Totem",
    "Mashe",
    "Staff Dispatch",
]

DATE_PRECISION = [
    "Date source",
    "Date déduite du résultat de recherche",
    "Date URL / source",
    "Date de consultation; publication non indiquée",
    "Date de consultation",
    "Date non identifiable avec certitude",
]
