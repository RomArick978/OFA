import re
from datetime import date, datetime, timedelta
from html import unescape
from urllib.parse import urlparse

from config import COMPETITORS
from services.llm_service import assign_ids, detect_competitors_in_text

CATEGORY_RULES: list[tuple[str, list[str]]] = [
    ("Contrôles & Risques juridiques", [
        "urssaf", "dreets", "afa", "inspection", "contrôle", "controle",
        "sanction", "amende", "redressement",
    ]),
    ("Vigilance & Gouvernance fournisseurs", [
        "devoir de vigilance", "vigilance", "csrd", "csddd", "cs3d",
        "due diligence", "supply chain", "chaîne d'approvisionnement",
    ]),
    ("Travail illégal & Sous-traitance", [
        "travail dissimulé", "travail dissimule", "travail illégal", "travail illegal",
        "sous-traitance", "sous traitance", "cascade", "prestataire",
        "intérimaire", "interimaire",
    ]),
    ("ESG & Durabilité", [
        "esg", "ecovadis", "rse", "durabilité", "durabilite", "carbone",
        "environnement", "achats responsables",
    ]),
    ("Réglementation & Veille législative", [
        "loi", "décret", "decret", "règlement", "reglement", "directive",
        "parlement", "légifrance", "legifrance", "projet de loi", "transposition",
    ]),
    ("Marché, Innovation & Concurrence", [
        "marché", "marche", "innovation", "concurrent", "startup", "levée",
        "acquisition", "partenariat",
    ]),
]

SOURCE_DOMAIN_RULES: list[tuple[str, list[str]]] = [
    ("Institutionnel", ["gouv.fr", "legifrance", "europa.eu", "urssaf", "dreets", "insee.fr"]),
    ("Presse BTP", ["batipresse", "batiactu", "lemoniteur", "construction"]),
    ("Média ESG", ["novethic", "usinenouvelle", "actu-environnement"]),
    ("Cabinet d'avocats / Juridique", ["dalloz", "village-justice", "lexology"]),
    ("LinkedIn", ["linkedin.com"]),
]

MAJOR_REG_KEYWORDS = [
    "devoir de vigilance", "csrd", "csddd", "urssaf", "dreets", "afa",
    "travail dissimulé", "travail dissimule", "responsabilité donneur d'ordre",
    "responsabilite donneur d'ordre",
]

CONTROL_KEYWORDS = ["urssaf", "dreets", "afa"]


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    return unescape(re.sub(r"\s+", " ", text)).strip()


def split_raw_blocks(raw_content: str) -> list[str]:
    blocks = re.split(r"\n---+\n|\n{3,}", raw_content.strip())
    return [b.strip() for b in blocks if b.strip() and len(b.strip()) > 15]


def _extract_field(block: str, field: str) -> str | None:
    pattern = rf"^{re.escape(field)}\s*:\s*(.+)$"
    for line in block.split("\n"):
        m = re.match(pattern, line.strip(), re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None


def _parse_block(block: str) -> dict:
    title = _extract_field(block, "Titre") or _extract_field(block, "Title")
    url = _extract_field(block, "URL") or _extract_field(block, "Lien")
    source = _extract_field(block, "Source")
    date_str = _extract_field(block, "Date") or _extract_field(block, "Date publication")
    content = _extract_field(block, "Contenu") or _extract_field(block, "Content")

    if not title:
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        title = lines[0][:200] if lines else "Sans titre"

    if not content:
        content_lines = []
        for line in block.split("\n"):
            if re.match(r"^(Titre|Title|URL|Lien|Source|Date|Contenu|Content)\s*:", line, re.I):
                continue
            content_lines.append(line)
        content = "\n".join(content_lines).strip() or title

    content = _strip_html(content)
    if url:
        url_match = re.search(r"https?://[^\s<>\"']+", url)
        url = url_match.group(0) if url_match else url

    if not source and url:
        try:
            source = urlparse(url).netloc.replace("www.", "")
        except Exception:
            source = "Inconnu"

    pub_date, precision = _parse_date(date_str)

    return {
        "title": title,
        "url": url or "",
        "source": source or "Inconnu",
        "published_at": pub_date,
        "date_precision": precision,
        "content": content,
        "raw": block,
    }


def _parse_date(date_str: str | None) -> tuple[str | None, str]:
    if not date_str:
        return None, "Date non identifiable avec certitude"
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(date_str.strip()[:10], fmt).strftime("%Y-%m-%d"), "Date source"
        except ValueError:
            continue
    return None, "Date non identifiable avec certitude"


def _infer_category(text: str) -> str:
    lower = text.lower()
    scores: dict[str, int] = {}
    for category, keywords in CATEGORY_RULES:
        score = sum(1 for kw in keywords if kw in lower)
        if score:
            scores[category] = score

    for comp in COMPETITORS:
        if comp.lower() in lower:
            scores["Marché, Innovation & Concurrence"] = scores.get(
                "Marché, Innovation & Concurrence", 0
            ) + 3

    if scores:
        return max(scores, key=scores.get)
    return "Vigilance & Gouvernance fournisseurs"


def _infer_source_type(text: str, url: str, source: str) -> str:
    lower = (text + " " + url + " " + source).lower()
    for comp in COMPETITORS:
        if comp.lower() in lower:
            return "Concurrent"
    if "linkedin" in lower:
        return "LinkedIn"
    for source_type, domains in SOURCE_DOMAIN_RULES:
        if any(d in lower for d in domains):
            return source_type
    return "Autre"


def _compute_score(text: str, pub_date: str | None) -> int:
    lower = text.lower()
    score = 5

    if any(kw in lower for kw in MAJOR_REG_KEYWORDS):
        score += 3
    if any(kw in lower for kw in CONTROL_KEYWORDS):
        score += 2
    if any(comp.lower() in lower for comp in COMPETITORS):
        score += 2

    if pub_date:
        try:
            pub = datetime.strptime(pub_date, "%Y-%m-%d").date()
            if date.today() - pub <= timedelta(days=7):
                score += 1
                if date.today() - pub <= timedelta(days=3):
                    score += 1
        except ValueError:
            pass

    return min(score, 10)


def _derive_fields(score: int, category: str, text: str, source_type: str) -> dict:
    lower = text.lower()
    is_hot = "Non"
    if any(kw in lower for kw in CONTROL_KEYWORDS + MAJOR_REG_KEYWORDS[:4]) and score >= 7:
        is_hot = "Oui"

    if score >= 9:
        impact, diffusion, persona, opportunity = (
            "Critique", "CODIR", "Direction / Juridique",
            "Note juridique interne / veille CODIR",
        )
    elif score >= 7:
        impact, diffusion, persona, opportunity = (
            "Fort", "Comité édito", "Juridique / Produit / Direction",
            "Revue mensuelle / contenu Comité édito",
        )
    elif score >= 5:
        impact, diffusion, persona, opportunity = (
            "Moyen", "Veille", "CSM / Sales / Achats",
            "Veille active / argumentaire client",
        )
    else:
        impact, diffusion, persona, opportunity = (
            "Faible", "Archive", "Marketing", "Archive",
        )

    if source_type == "Concurrent":
        opportunity = "Battlecard concurrentielle / veille positionnement"
        persona = "Sales / Marketing / Produit"

    if "esg" in lower or "ecovadis" in lower:
        persona = "Achats / ESG / Sales"

    return {
        "Actualité chaude": is_hot,
        "Impact OFA": impact,
        "Diffusion": diffusion,
        "Persona": persona,
        "Opportunité OFA": opportunity,
    }


def _in_window_30j(pub_date: str | None) -> str:
    if not pub_date:
        return "Non"
    try:
        pub = datetime.strptime(pub_date, "%Y-%m-%d").date()
        return "Oui" if date.today() - pub <= timedelta(days=30) else "Non"
    except ValueError:
        return "Non"


def _extract_keywords(text: str, category: str) -> str:
    lower = text.lower()
    found: list[str] = []
    all_keywords = [kw for _, kws in CATEGORY_RULES for kw in kws] + [
        c.lower() for c in COMPETITORS
    ]
    for kw in all_keywords:
        if kw in lower and kw not in found:
            found.append(kw)
        if len(found) >= 6:
            break
    if not found:
        found = [category.split("&")[0].strip().lower()]
    return "; ".join(found[:6])


def _why_important(category: str, text: str, score: int) -> str:
    lower = text.lower()
    if any(kw in lower for kw in CONTROL_KEYWORDS):
        return "Signal de contrôle à impact direct sur la responsabilité du donneur d'ordre et la conformité fournisseurs OFA."
    if "devoir de vigilance" in lower or "csrd" in lower or "csddd" in lower:
        return "Évolution réglementaire structurante pour les offres vigilance et ESG fournisseurs OFA."
    if any(comp.lower() in lower for comp in COMPETITORS):
        return "Mouvement concurrentiel à surveiller pour le positionnement et les battlecards sales OFA."
    if score >= 7:
        return f"Sujet {category.lower()} à forte valeur pour les clients OFA du secteur BTP."
    return f"Veille {category.lower()} utile pour enrichir la base de connaissance OFA."


def qualify_block(parsed: dict) -> dict | None:
    text = f"{parsed['title']} {parsed['content']} {parsed.get('url', '')}"
    score = _compute_score(text, parsed.get("published_at"))
    if score < 5:
        return None

    category = _infer_category(text)
    source_type = _infer_source_type(text, parsed.get("url", ""), parsed.get("source", ""))
    derived = _derive_fields(score, category, text, source_type)
    summary = parsed["content"][:250].rsplit(" ", 1)[0] + "…" if len(parsed["content"]) > 250 else parsed["content"]

    pub_date = parsed.get("published_at") or date.today().isoformat()
    if not parsed.get("published_at"):
        precision = parsed.get("date_precision", "Date non identifiable avec certitude")
    else:
        precision = parsed.get("date_precision", "Date source")

    return {
        "Date publication": pub_date,
        "Précision date": precision,
        "Dans fenêtre 30j": _in_window_30j(parsed.get("published_at")),
        "Actualité chaude": derived["Actualité chaude"],
        "Type source": source_type,
        "Catégorie": category,
        "Titre": parsed["title"],
        "Source": parsed["source"],
        "URL": parsed.get("url", ""),
        "Résumé": summary,
        "Pourquoi c'est important": _why_important(category, text, score),
        "Impact OFA": derived["Impact OFA"],
        "Persona": derived["Persona"],
        "Opportunité OFA": derived["Opportunité OFA"],
        "Score /10": score,
        "Diffusion": derived["Diffusion"],
        "Mots-clés": _extract_keywords(text, category),
    }


def _aggregate_trends(signals: list[dict]) -> list[str]:
    if not signals:
        return []
    cat_counts: dict[str, int] = {}
    for s in signals:
        cat = s.get("Catégorie", "Autre")
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
    trends = [
        f"{cat} ({count} signal{'s' if count > 1 else ''})"
        for cat, count in sorted(cat_counts.items(), key=lambda x: -x[1])
    ]
    hot = sum(1 for s in signals if s.get("Actualité chaude") == "Oui")
    if hot:
        trends.insert(0, f"{hot} actualité(s) chaude(s) détectée(s)")
    return trends[:5]


async def analyze_signals_offline(raw_content: str, start_id: int = 1) -> dict:
    blocks = split_raw_blocks(raw_content)
    signals: list[dict] = []
    rejected: list[dict] = []

    for block in blocks:
        parsed = _parse_block(block)
        qualified = qualify_block(parsed)
        if qualified:
            signals.append(qualified)
        else:
            rejected.append({
                "titre": parsed.get("title", "Sans titre"),
                "raison": "Score heuristique < 5 ou contenu peu pertinent",
            })

    signals = assign_ids(signals, start_id)

    competitors: list[str] = []
    for signal in signals:
        text = " ".join(str(v) for v in signal.values() if v)
        competitors.extend(detect_competitors_in_text(text))
    competitors = sorted(set(competitors))

    return {
        "signals": signals,
        "rejected_by_llm": rejected,
        "concurrents": competitors,
        "tendances": _aggregate_trends(signals),
        "codir": [s for s in signals if int(s.get("Score /10", 0)) >= 9],
        "comite_edito": [s for s in signals if int(s.get("Score /10", 0)) >= 7],
        "tokens_used": None,
    }


async def analyze_signals_manual(manual_signals: list[dict], start_id: int = 1) -> dict:
    signals = assign_ids(manual_signals, start_id)

    competitors: list[str] = []
    for signal in signals:
        text = " ".join(str(v) for v in signal.values() if v)
        competitors.extend(detect_competitors_in_text(text))
    competitors = sorted(set(competitors))

    return {
        "signals": signals,
        "rejected_by_llm": [],
        "concurrents": competitors,
        "tendances": _aggregate_trends(signals),
        "codir": [s for s in signals if int(s.get("Score /10", 0)) >= 9],
        "comite_edito": [s for s in signals if int(s.get("Score /10", 0)) >= 7],
        "tokens_used": None,
    }
