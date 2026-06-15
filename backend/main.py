import io
import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from config import COLUMNS, DEFAULT_REFERENCE, DIFFUSION
from db.database import init_db
from db import repository
from db import repository_v2 as repo_v2
from services.dedup_service import filter_duplicates
from services.excel_service import (
    df_to_records,
    export_excel_bytes,
    get_next_id,
    read_excel_bytes,
    read_excel_file,
)
from services.google_alerts_service import fetch_all_enabled, fetch_and_store_feed
from services.llm_service import analyze_signals
from services.offline_service import analyze_signals_manual, analyze_signals_offline
from services.pipeline_service import build_diffusion_pack, run_full_pipeline
from services.email_service import (
    build_html_email,
    build_plain_email,
    is_smtp_configured,
    log_email_send,
    send_email,
)
from services.auth_service import (
    auth_enabled,
    clear_auth_cookie,
    create_token,
    get_allowed_emails,
    require_auth,
    set_auth_cookie,
    verify_login,
)
from middleware.setup import auth_middleware, get_cors_origins, setup_static, static_ready


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    repo_v2.import_from_excel_reference()
    yield


app = FastAPI(title="OFA CR22 API", version="2.0.0", lifespan=lifespan)

app.middleware("http")(auth_middleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeResponse(BaseModel):
    signals: list[dict]
    rejected_duplicates: list[dict]
    rejected_by_llm: list[dict]
    concurrents: list[str]
    tendances: list[str]
    codir: list[dict]
    comite_edito: list[dict]
    tokens_used: int | None = None
    run_id: int | None = None
    mode: str = "ai"


class FeedCreate(BaseModel):
    name: str
    rss_url: str


class ItemStatusUpdate(BaseModel):
    status: str


class MarkProcessedRequest(BaseModel):
    item_ids: list[int]


class LensCreate(BaseModel):
    name: str
    keywords: list[str]
    categories: list[str] = []
    min_score: int = 5


class SourceCreate(BaseModel):
    name: str
    source_type: str
    url: str
    lens_id: int | None = None


class VeilleUpdate(BaseModel):
    signal: dict


class DiffusionMark(BaseModel):
    signal_ids: list[int]
    channel: str


class RecipientCreate(BaseModel):
    channel: str
    email: str
    name: str | None = None


class DiffusionSendRequest(BaseModel):
    channel: str
    to: list[str] = []
    cc: list[str] = []
    subject: str | None = None
    intro: str | None = None
    min_score: int = 0
    mark_diffused: bool = True
    use_saved_recipients: bool = True


class PipelineRunRequest(BaseModel):
    mode: str = "offline"


class LoginRequest(BaseModel):
    email: str
    password: str


def _build_response(
    kept: list[dict],
    rejected: list[dict],
    result: dict,
    mode: str,
    run_id: int | None = None,
) -> AnalyzeResponse:
    return AnalyzeResponse(
        signals=kept,
        rejected_duplicates=rejected,
        rejected_by_llm=result.get("rejected_by_llm", []),
        concurrents=result.get("concurrents", []),
        tendances=result.get("tendances", []),
        codir=[s for s in kept if int(s.get("Score /10", 0)) >= 9],
        comite_edito=[s for s in kept if int(s.get("Score /10", 0)) >= 7],
        tokens_used=result.get("tokens_used"),
        run_id=run_id,
        mode=mode,
    )


@app.get("/api/health")
def health():
    api_key = os.getenv("OPENAI_API_KEY", "")
    return {
        "status": "ok",
        "service": "OFA CR22",
        "static_ready": static_ready(),
        "ai_available": bool(api_key and api_key != "sk-your-key-here"),
        "auth_enabled": auth_enabled(),
    }


@app.get("/api/auth/status")
def auth_status():
    return {
        "auth_enabled": auth_enabled(),
        "whitelist_count": len(get_allowed_emails()),
    }


@app.post("/api/auth/login")
def auth_login(body: LoginRequest, response: Response):
    email = verify_login(body.email, body.password)
    token = create_token(email)
    set_auth_cookie(response, token)
    return {"ok": True, "email": email}


@app.get("/api/auth/me")
def auth_me(request: Request):
    email = require_auth(request)
    return {"email": email, "auth_enabled": auth_enabled()}


@app.post("/api/auth/logout")
def auth_logout(response: Response):
    clear_auth_cookie(response)
    return {"ok": True}


@app.get("/api/columns")
def get_columns():
    from config import (
        CATEGORIES,
        COMPETITORS,
        DATE_PRECISION,
        DIFFUSION,
        IMPACT_LEVELS,
        OPPORTUNITIES,
        PERSONAS,
        SOURCE_TYPES,
    )

    return {
        "columns": COLUMNS,
        "categories": CATEGORIES,
        "source_types": SOURCE_TYPES,
        "impact_levels": IMPACT_LEVELS,
        "personas": PERSONAS,
        "opportunities": OPPORTUNITIES,
        "diffusion": DIFFUSION,
        "competitors": COMPETITORS,
        "date_precision": DATE_PRECISION,
    }


@app.get("/api/reference")
def get_reference():
    if not DEFAULT_REFERENCE.exists():
        raise HTTPException(404, "Fichier de référence introuvable")
    df = read_excel_file(DEFAULT_REFERENCE)
    return {
        "records": df_to_records(df),
        "count": len(df),
        "next_id": get_next_id(df),
    }


@app.post("/api/upload-base")
async def upload_base(file: UploadFile = File(...)):
    content = await file.read()
    try:
        df = read_excel_bytes(content)
    except Exception as e:
        raise HTTPException(400, str(e)) from e
    return {
        "records": df_to_records(df),
        "count": len(df),
        "next_id": get_next_id(df),
        "filename": file.filename,
    }


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze(
    content: str = Form(""),
    mode: str = Form("ai"),
    manual_signals: str = Form(""),
    base_file: UploadFile | None = File(None),
):
    mode = mode.lower().strip()
    if mode not in ("ai", "offline", "manual"):
        raise HTTPException(400, f"Mode invalide : {mode}")

    if base_file:
        base_bytes = await base_file.read()
        existing_df = read_excel_bytes(base_bytes)
    elif DEFAULT_REFERENCE.exists():
        existing_df = read_excel_file(DEFAULT_REFERENCE)
    else:
        import pandas as pd
        existing_df = pd.DataFrame(columns=COLUMNS)

    start_id = get_next_id(existing_df)
    base_count = len(existing_df)

    try:
        if mode == "manual":
            if not manual_signals.strip():
                raise HTTPException(400, "Signaux manuels requis en mode manual")
            signals_list = json.loads(manual_signals)
            if not isinstance(signals_list, list) or not signals_list:
                raise HTTPException(400, "JSON signaux manuels invalide")
            result = await analyze_signals_manual(signals_list, start_id)
            raw_input = manual_signals
        elif mode == "offline":
            if not content.strip():
                raise HTTPException(400, "Contenu vide")
            result = await analyze_signals_offline(content, start_id)
            raw_input = content
        else:
            if not content.strip():
                raise HTTPException(400, "Contenu vide")
            result = await analyze_signals(content, start_id)
            raw_input = content
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except json.JSONDecodeError as e:
        raise HTTPException(400, "JSON signaux manuels invalide") from e
    except Exception as e:
        raise HTTPException(500, f"Erreur d'analyse : {e}") from e

    kept, rejected = filter_duplicates(result["signals"], existing_df)

    run_id = repository.save_run(
        mode=mode,
        raw_input=raw_input,
        base_count=base_count,
        signals=kept,
        rejected_duplicates=rejected,
        rejected_by_llm=result.get("rejected_by_llm", []),
        concurrents=result.get("concurrents", []),
        tendances=result.get("tendances", []),
        tokens_used=result.get("tokens_used"),
    )

    return _build_response(kept, rejected, result, mode, run_id)


@app.post("/api/export")
async def export_excel(
    signals: str = Form(...),
    base_file: UploadFile | None = File(None),
):
    try:
        signal_list = json.loads(signals)
    except json.JSONDecodeError as e:
        raise HTTPException(400, "JSON signaux invalide") from e

    if base_file:
        base_bytes = await base_file.read()
        existing_df = read_excel_bytes(base_bytes)
    elif DEFAULT_REFERENCE.exists():
        existing_df = read_excel_file(DEFAULT_REFERENCE)
    else:
        import pandas as pd
        existing_df = pd.DataFrame(columns=COLUMNS)

    excel_bytes = export_excel_bytes(existing_df, signal_list)
    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=OFA-Veille-maj.xlsx"},
    )


# --- Google Alerts ---


@app.get("/api/alerts/feeds")
def list_alert_feeds():
    return {"feeds": repository.list_feeds()}


@app.post("/api/alerts/feeds")
def create_alert_feed(body: FeedCreate):
    if not body.rss_url.strip().startswith("http"):
        raise HTTPException(400, "URL RSS invalide")
    try:
        feed = repository.create_feed(body.name.strip(), body.rss_url.strip())
    except Exception as e:
        raise HTTPException(400, f"Impossible d'ajouter le flux : {e}") from e
    return feed


@app.delete("/api/alerts/feeds/{feed_id}")
def delete_alert_feed(feed_id: int):
    if not repository.delete_feed(feed_id):
        raise HTTPException(404, "Flux introuvable")
    return {"ok": True}


@app.post("/api/alerts/feeds/{feed_id}/fetch")
def fetch_alert_feed(feed_id: int):
    try:
        return fetch_and_store_feed(feed_id)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f"Erreur fetch RSS : {e}") from e


@app.post("/api/alerts/fetch-all")
def fetch_all_alert_feeds():
    return {"results": fetch_all_enabled()}


@app.get("/api/alerts/items")
def list_alert_items(status: str | None = "new", feed_id: int | None = None):
    return {"items": repository.list_alert_items(status=status, feed_id=feed_id)}


@app.patch("/api/alerts/items/{item_id}")
def update_alert_item(item_id: int, body: ItemStatusUpdate):
    if body.status not in ("new", "processed", "skipped"):
        raise HTTPException(400, "Statut invalide")
    if not repository.update_alert_item_status(item_id, body.status):
        raise HTTPException(404, "Alerte introuvable")
    return {"ok": True}


@app.post("/api/alerts/items/mark-processed")
def mark_alert_items_processed(body: MarkProcessedRequest):
    repository.mark_items_processed(body.item_ids)
    return {"ok": True, "count": len(body.item_ids)}


# --- History ---


@app.get("/api/history")
def list_history(limit: int = 50, offset: int = 0):
    return {"runs": repository.list_runs(limit=limit, offset=offset)}


@app.get("/api/history/{run_id}")
def get_history_run(run_id: int):
    run = repository.get_run(run_id)
    if not run:
        raise HTTPException(404, "Analyse introuvable")
    signals = run.pop("signals", [])
    kept = signals
    return _build_response(
        kept=kept,
        rejected=run.pop("rejected_duplicates", []),
        result={
            "rejected_by_llm": run.pop("rejected_by_llm", []),
            "concurrents": run.get("concurrents", []),
            "tendances": run.get("tendances", []),
            "tokens_used": run.get("tokens_used"),
        },
        mode=run.get("mode", "ai"),
        run_id=run_id,
    ).model_dump() | {"meta": run}


@app.delete("/api/history/{run_id}")
def delete_history_run(run_id: int):
    if not repository.delete_run(run_id):
        raise HTTPException(404, "Analyse introuvable")
    return {"ok": True}


@app.post("/api/history/{run_id}/restore", response_model=AnalyzeResponse)
def restore_history_run(run_id: int):
    run = repository.get_run(run_id)
    if not run:
        raise HTTPException(404, "Analyse introuvable")
    signals = run.pop("signals", [])
    return _build_response(
        kept=signals,
        rejected=run.get("rejected_duplicates", []),
        result={
            "rejected_by_llm": run.get("rejected_by_llm", []),
            "concurrents": run.get("concurrents", []),
            "tendances": run.get("tendances", []),
            "tokens_used": run.get("tokens_used"),
        },
        mode=run.get("mode", "ai"),
        run_id=run_id,
    )


# --- Dashboard & Pipeline ---


@app.get("/api/dashboard")
def dashboard():
    return {
        "veille": repo_v2.veille_stats(),
        "inbox": repo_v2.inbox_count_by_status(),
        "sources": len(repo_v2.list_sources()),
        "lenses": len(repo_v2.list_lenses()),
        "last_pipeline": repo_v2.get_last_pipeline_run(),
    }


@app.post("/api/pipeline/run")
async def pipeline_run(body: PipelineRunRequest):
    mode = body.mode.lower()
    if mode not in ("ai", "offline"):
        raise HTTPException(400, "Mode pipeline : ai ou offline")
    try:
        return await run_full_pipeline(mode)
    except Exception as e:
        raise HTTPException(500, str(e)) from e


# --- Lenses ---


@app.get("/api/lenses")
def list_lenses_api():
    return {"lenses": repo_v2.list_lenses()}


@app.post("/api/lenses")
def create_lens_api(body: LensCreate):
    return repo_v2.create_lens(body.name, body.keywords, body.categories, body.min_score)


@app.delete("/api/lenses/{lens_id}")
def delete_lens_api(lens_id: int):
    if not repo_v2.delete_lens(lens_id):
        raise HTTPException(404, "Lentille introuvable")
    return {"ok": True}


# --- Monitoring Sources ---


@app.get("/api/sources")
def list_sources_api():
    return {"sources": repo_v2.list_sources()}


@app.post("/api/sources")
def create_source_api(body: SourceCreate):
    if body.source_type not in ("rss", "google_alerts", "web", "linkedin"):
        raise HTTPException(400, "Type : rss, google_alerts, web, linkedin")
    return repo_v2.create_source(body.name, body.source_type, body.url.strip(), body.lens_id)


@app.delete("/api/sources/{source_id}")
def delete_source_api(source_id: int):
    if not repo_v2.delete_source(source_id):
        raise HTTPException(404, "Source introuvable")
    return {"ok": True}


@app.post("/api/sources/{source_id}/fetch")
async def fetch_source_api(source_id: int):
    source = repo_v2.get_source(source_id)
    if not source:
        raise HTTPException(404, "Source introuvable")
    from services.ingestion_service import fetch_source
    from services.pipeline_service import match_lens

    try:
        entries = fetch_source(source)
        ingested = 0
        for entry in entries:
            text = f"{entry['title']} {entry.get('content', '')}"
            lens_id = source.get("lens_id")
            if lens_id:
                lens = repo_v2.get_lens(lens_id)
                if lens and not match_lens(text, lens):
                    continue
            if repo_v2.insert_inbox_article(
                source_id=source["id"],
                lens_id=lens_id,
                guid=entry["guid"],
                title=entry["title"],
                url=entry.get("url"),
                source_name=entry.get("source_name"),
                published_at=entry.get("published_at"),
                content=entry.get("content"),
                summary=entry.get("summary"),
                source_type=source["source_type"],
            ):
                ingested += 1
        repo_v2.update_source_fetched(source_id)
        return {"fetched": len(entries), "ingested": ingested}
    except Exception as e:
        raise HTTPException(502, str(e)) from e


# --- Inbox ---


@app.get("/api/inbox")
def list_inbox_api(status: str | None = "new"):
    return {"items": repo_v2.list_inbox(status=status)}


@app.post("/api/inbox/{inbox_id}/skip")
def skip_inbox_item(inbox_id: int):
    if not repo_v2.update_inbox_status(inbox_id, "skipped"):
        raise HTTPException(404, "Article introuvable")
    return {"ok": True}


# --- Veille Base ---


@app.get("/api/veille")
def list_veille_api(
    diffusion: str | None = None,
    category: str | None = None,
    min_score: int | None = None,
    search: str | None = None,
):
    return {
        "signals": repo_v2.list_veille_signals(
            diffusion=diffusion,
            category=category,
            min_score=min_score,
            search=search,
        ),
        "stats": repo_v2.veille_stats(),
    }


@app.put("/api/veille/{signal_id}")
def update_veille_api(signal_id: int, body: VeilleUpdate):
    updated = repo_v2.update_veille_signal(signal_id, body.signal)
    if not updated:
        raise HTTPException(404, "Signal introuvable")
    return updated


@app.delete("/api/veille/{signal_id}")
def delete_veille_api(signal_id: int):
    if not repo_v2.delete_veille_signal(signal_id):
        raise HTTPException(404, "Signal introuvable")
    return {"ok": True}


@app.post("/api/veille/import-reference")
def import_reference_api():
    count = repo_v2.import_from_excel_reference()
    return {"imported": count}


@app.get("/api/veille/export")
def export_veille_api():
    signals = repo_v2.list_veille_signals(limit=10000)
    signals.sort(key=lambda s: int(s.get("ID", 0)))
    import pandas as pd
    from services.excel_service import export_excel_bytes

    empty_df = pd.DataFrame(columns=COLUMNS)
    excel_bytes = export_excel_bytes(empty_df, signals)
    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=OFA-Veille-base.xlsx"},
    )


# --- Diffusion ---


@app.get("/api/diffusion/channels")
def diffusion_channels():
    return {"channels": DIFFUSION}


@app.get("/api/diffusion/{channel}")
def diffusion_pack(channel: str, min_score: int = 0):
    try:
        return build_diffusion_pack(channel, min_score)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/diffusion/mark")
def diffusion_mark(body: DiffusionMark):
    if body.channel not in DIFFUSION:
        raise HTTPException(400, "Canal invalide")
    count = repo_v2.mark_diffused(body.signal_ids, body.channel)
    return {"marked": count}


@app.get("/api/diffusion/email/config")
def diffusion_email_config():
    from services.email_service import get_smtp_config

    cfg = get_smtp_config()
    return {
        "configured": is_smtp_configured(),
        "from_email": cfg["from_email"] if is_smtp_configured() else None,
        "host": cfg["host"] if cfg["host"] else None,
    }


@app.get("/api/diffusion/recipients")
def list_diffusion_recipients(channel: str | None = None):
    return {"recipients": repo_v2.list_recipients(channel)}


@app.post("/api/diffusion/recipients")
def create_diffusion_recipient(body: RecipientCreate):
    if body.channel not in DIFFUSION:
        raise HTTPException(400, "Canal invalide")
    if "@" not in body.email:
        raise HTTPException(400, "Email invalide")
    try:
        return repo_v2.create_recipient(body.channel, body.email, body.name)
    except Exception as e:
        raise HTTPException(400, str(e)) from e


@app.delete("/api/diffusion/recipients/{recipient_id}")
def delete_diffusion_recipient(recipient_id: int):
    if not repo_v2.delete_recipient(recipient_id):
        raise HTTPException(404, "Destinataire introuvable")
    return {"ok": True}


@app.get("/api/diffusion/email/log")
def diffusion_email_log(limit: int = 20):
    return {"log": repo_v2.list_email_log(limit)}


@app.post("/api/diffusion/send")
def diffusion_send_email(body: DiffusionSendRequest):
    if body.channel not in DIFFUSION:
        raise HTTPException(400, "Canal invalide")
    if not is_smtp_configured():
        raise HTTPException(
            400,
            "SMTP non configuré. Ajoutez SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM dans backend/.env",
        )

    try:
        pack = build_diffusion_pack(body.channel, body.min_score)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e

    if pack["count"] == 0:
        raise HTTPException(400, f"Aucun signal pour le canal {body.channel}")

    recipients = [e.strip().lower() for e in body.to if e.strip()]
    if body.use_saved_recipients:
        saved = repo_v2.list_recipients(body.channel)
        recipients.extend(r["email"] for r in saved)
    recipients = list(dict.fromkeys(recipients))

    if not recipients:
        raise HTTPException(400, "Aucun destinataire. Ajoutez des emails ou configurez des destinataires enregistrés.")

    today = __import__("datetime").date.today().isoformat()
    subject = body.subject or f"Veille OFA — {body.channel} — {today}"

    html_body = build_html_email(pack, body.intro)
    plain_body = build_plain_email(pack, body.intro)

    try:
        send_email(recipients, subject, html_body, plain_body, body.cc)
        log_email_send(body.channel, recipients, subject, pack["count"], "sent")

        if body.mark_diffused:
            ids = [s["ID"] for s in pack["signals"] if s.get("ID")]
            repo_v2.mark_diffused(ids, body.channel)

        return {
            "ok": True,
            "recipients": recipients,
            "subject": subject,
            "signal_count": pack["count"],
        }
    except Exception as e:
        log_email_send(body.channel, recipients, subject, pack["count"], "error", str(e))
        raise HTTPException(502, f"Erreur envoi email : {e}") from e


setup_static(app)
