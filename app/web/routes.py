import json
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.responses import HTMLResponse
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.auth_store import AuthError, AuthStore
from app.core.image_editing import UnsafeImageError, edit_product_image, validate_image_name
from app.core.job_store import JobStore
from app.core.models_catalog import get_models, model_exists

router = APIRouter()
auth_store = AuthStore()
store = JobStore()
templates = Jinja2Templates(directory="templates")
SESSION_COOKIE_NAME = "ai_model_swap_session"
ADMIN_2FA_COOKIE_NAME = "ai_model_swap_admin_2fa"
ADMIN_2FA_PENDING_COOKIE_NAME = "ai_model_swap_admin_2fa_pending"

ROOT_DIR = Path(__file__).resolve().parents[2]
IMAGE_INPUTS_DIR = ROOT_DIR / "storage" / "images" / "uploads"
IMAGE_OUTPUTS_DIR = ROOT_DIR / "storage" / "images" / "outputs"
IMAGE_INPUTS_DIR.mkdir(parents=True, exist_ok=True)
IMAGE_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def _current_user_email(request: Request) -> str | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    return auth_store.get_email_by_session(token)


def _require_user(request: Request) -> str | None:
    return _current_user_email(request)


def _is_admin_candidate(current_user: str | None) -> bool:
    if current_user is None:
        return False
    return auth_store.is_owner_user(current_user) or auth_store.is_admin_user(current_user)


def _is_admin_authorized(request: Request, current_user: str | None) -> bool:
    if not _is_admin_candidate(current_user):
        return False

    token = request.cookies.get(ADMIN_2FA_COOKIE_NAME, "")
    if current_user is None:
        return False
    return auth_store.is_admin_2fa_session_valid(token, current_user)


def _collect_job_stats() -> tuple[dict[str, int], list[dict[str, str]]]:
    jobs_dir = ROOT_DIR / "storage" / "jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)

    status_counts: dict[str, int] = {
        "queued": 0,
        "processing": 0,
        "completed": 0,
        "failed": 0,
    }
    jobs: list[dict[str, str]] = []

    for job_file in jobs_dir.glob("*.json"):
        try:
            data = json.loads(job_file.read_text(encoding="utf-8-sig"))
            status = str(data.get("status", "queued"))
            if status in status_counts:
                status_counts[status] += 1

            jobs.append(
                {
                    "id": str(data.get("id", "-")),
                    "status": status,
                    "model_id": str(data.get("model_id", "-")),
                    "updated_at": str(data.get("updated_at", "-")),
                }
            )
        except Exception:
            continue

    jobs.sort(key=lambda item: item["updated_at"], reverse=True)
    return status_counts, jobs[:10]


def _home_context(
    request: Request,
    current_user: str | None,
    error: str | None = None,
    values: dict[str, str] | None = None,
    image_error: str | None = None,
    image_values: dict[str, str] | None = None,
) -> dict:
    return {
        "models": get_models(),
        "current_user": current_user,
        "is_admin": _is_admin_authorized(request, current_user),
        "error": error,
        "values": values
        or {
            "model_id": "",
            "product_brief": "",
            "style_brief": "",
        },
        "image_error": image_error,
        "image_values": image_values
        or {
            "product_type": "",
            "style_prompt": "",
        },
    }


@router.get("/auth/register", response_class=HTMLResponse)
def register_page(request: Request):
    if _current_user_email(request):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(
        request,
        "register.html",
        {
            "error": None,
            "email": "",
        },
    )


@router.post("/auth/register", response_class=HTMLResponse)
def register_action(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
):
    clean_email = email.strip().lower()
    if password != confirm_password:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "error": "Şifreler eşleşmiyor.",
                "email": clean_email,
            },
            status_code=400,
        )

    try:
        auth_store.register_user(clean_email, password)
    except AuthError as exc:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "error": str(exc),
                "email": clean_email,
            },
            status_code=400,
        )

    return RedirectResponse(url="/auth/login", status_code=303)


@router.get("/auth/login", response_class=HTMLResponse)
def login_page(request: Request):
    if _current_user_email(request):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "error": None,
            "email": "",
        },
    )


@router.get("/auth/2fa", response_class=HTMLResponse)
def admin_2fa_page(request: Request):
    current_user = _current_user_email(request)
    if current_user is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    if not _is_admin_candidate(current_user):
        return RedirectResponse(url="/", status_code=303)

    challenge_token = request.cookies.get(ADMIN_2FA_PENDING_COOKIE_NAME, "")
    if not challenge_token:
        return RedirectResponse(url="/auth/login", status_code=303)

    return templates.TemplateResponse(
        request,
        "admin_2fa.html",
        {
            "error": None,
            "current_user": current_user,
        },
    )


@router.post("/auth/2fa", response_class=HTMLResponse)
def admin_2fa_action(request: Request, code: str = Form(...)):
    current_user = _current_user_email(request)
    if current_user is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    challenge_token = request.cookies.get(ADMIN_2FA_PENDING_COOKIE_NAME, "")
    if not challenge_token:
        return RedirectResponse(url="/auth/login", status_code=303)

    admin_2fa_session = auth_store.verify_admin_2fa_challenge(challenge_token, code)
    if not admin_2fa_session:
        return templates.TemplateResponse(
            request,
            "admin_2fa.html",
            {
                "error": "Kod hatalı veya süresi dolmuş.",
                "current_user": current_user,
            },
            status_code=400,
        )

    response = RedirectResponse(url="/admin", status_code=303)
    response.set_cookie(
        key=ADMIN_2FA_COOKIE_NAME,
        value=admin_2fa_session,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=60 * 60 * 12,
    )
    response.delete_cookie(ADMIN_2FA_PENDING_COOKIE_NAME)
    return response


@router.post("/auth/login", response_class=HTMLResponse)
def login_action(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    clean_email = email.strip().lower()
    try:
        token = auth_store.login(clean_email, password)
    except AuthError as exc:
        return templates.TemplateResponse(
            request,
            "login.html",
            {
                "error": str(exc),
                "email": clean_email,
            },
            status_code=400,
        )

    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=60 * 60 * 24 * 7,
    )

    if auth_store.is_owner_user(clean_email) or auth_store.is_admin_user(clean_email):
        challenge_token, challenge_code = auth_store.create_admin_2fa_challenge(clean_email)
        print(f"[ADMIN-2FA] {clean_email} için kod: {challenge_code}")

        response = RedirectResponse(url="/auth/2fa", status_code=303)
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            secure=False,
            max_age=60 * 60 * 24 * 7,
        )
        response.set_cookie(
            key=ADMIN_2FA_PENDING_COOKIE_NAME,
            value=challenge_token,
            httponly=True,
            samesite="lax",
            secure=False,
            max_age=60 * 5,
        )

    return response


@router.get("/admin", response_class=HTMLResponse)
def admin_dashboard(request: Request):
    current_user = _require_user(request)
    if current_user is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    if not _is_admin_authorized(request, current_user):
        raise HTTPException(status_code=403, detail="Bu sayfaya erişim yetkiniz yok.")

    status_counts, recent_jobs = _collect_job_stats()
    image_inputs_count = len(list(IMAGE_INPUTS_DIR.glob("*")))
    image_outputs_count = len(list(IMAGE_OUTPUTS_DIR.glob("*.png")))

    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "current_user": current_user,
            "is_admin": True,
            "is_owner": auth_store.is_owner_user(current_user),
            "owner_email": auth_store.get_owner_email(),
            "user_count": auth_store.get_user_count(),
            "active_session_count": auth_store.get_active_session_count(),
            "all_users": auth_store.list_user_emails(),
            "admin_users": auth_store.list_admin_emails(),
            "job_total": sum(status_counts.values()),
            "job_status_counts": status_counts,
            "recent_jobs": recent_jobs,
            "image_inputs_count": image_inputs_count,
            "image_outputs_count": image_outputs_count,
        },
    )


@router.post("/auth/logout")
def logout_action(request: Request):
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        auth_store.logout(token)

    admin_2fa_token = request.cookies.get(ADMIN_2FA_COOKIE_NAME)
    if admin_2fa_token:
        auth_store.remove_admin_2fa_session(admin_2fa_token)

    pending_token = request.cookies.get(ADMIN_2FA_PENDING_COOKIE_NAME)
    if pending_token:
        auth_store.remove_admin_2fa_challenge(pending_token)

    response = RedirectResponse(url="/auth/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE_NAME)
    response.delete_cookie(ADMIN_2FA_COOKIE_NAME)
    response.delete_cookie(ADMIN_2FA_PENDING_COOKIE_NAME)
    return response


@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    current_user = _current_user_email(request)
    if current_user is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    return templates.TemplateResponse(
        request,
        "index.html",
        _home_context(request=request, current_user=current_user),
    )


@router.post("/web/jobs", response_class=HTMLResponse)
async def create_job_from_web(
    request: Request,
    model_id: str = Form(...),
    product_brief: str = Form(...),
    style_brief: str | None = Form(None),
    video: UploadFile = File(...),
):
    current_user = _require_user(request)
    if current_user is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    clean_product_brief = product_brief.strip()
    clean_style_brief = (style_brief or "").strip()

    if not model_exists(model_id):
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                **_home_context(
                    request=request,
                    current_user=current_user,
                    error="Seçilen model bulunamadı.",
                    values={
                        "model_id": model_id,
                        "product_brief": clean_product_brief,
                        "style_brief": clean_style_brief,
                    },
                ),
            },
            status_code=400,
        )

    if not clean_product_brief:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                **_home_context(
                    request=request,
                    current_user=current_user,
                    error="Ürün açıklaması boş olamaz.",
                    values={
                        "model_id": model_id,
                        "product_brief": clean_product_brief,
                        "style_brief": clean_style_brief,
                    },
                ),
            },
            status_code=400,
        )

    if not store.validate_video_name(video.filename or ""):
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                **_home_context(
                    request=request,
                    current_user=current_user,
                    error="Desteklenmeyen video formatı. (mp4, mov, webm, mkv)",
                    values={
                        "model_id": model_id,
                        "product_brief": clean_product_brief,
                        "style_brief": clean_style_brief,
                    },
                ),
            },
            status_code=400,
        )

    extension = Path(video.filename or "input.mp4").suffix.lower()
    job = store.create_job(
        model_id=model_id,
        product_brief=clean_product_brief,
        style_brief=clean_style_brief or None,
        source_extension=extension,
    )

    source_path = Path(job.source_video_path)
    source_path.write_bytes(await video.read())

    return templates.TemplateResponse(
        request,
        "job_result.html",
        {
            "job": job,
            "current_user": current_user,
            "is_admin": _is_admin_authorized(request, current_user),
        },
        status_code=201,
    )


@router.get("/web/jobs/{job_id}", response_class=HTMLResponse)
def job_details(request: Request, job_id: str):
    current_user = _require_user(request)
    if current_user is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    return templates.TemplateResponse(
        request,
        "job_result.html",
        {
            "job": job,
            "current_user": current_user,
            "is_admin": _is_admin_authorized(request, current_user),
        },
    )


@router.get("/web/jobs/{job_id}/preview")
def preview_output_video(request: Request, job_id: str):
    if _require_user(request) is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    if job.status != "completed":
        raise HTTPException(status_code=409, detail="Video henüz hazır değil.")

    output_path = Path(job.output_video_path or "")
    if not output_path.exists() or not output_path.is_file():
        raise HTTPException(status_code=404, detail="Çıktı videosu bulunamadı.")

    return FileResponse(
        path=output_path,
        media_type="video/mp4",
        filename=output_path.name,
    )


@router.post("/web/jobs/{job_id}/simulate-complete")
def simulate_complete_from_web(request: Request, job_id: str):
    if _require_user(request) is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    job = store.simulate_complete(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    return RedirectResponse(url=f"/web/jobs/{job_id}", status_code=303)


@router.get("/web/jobs/{job_id}/download")
def download_output_video(request: Request, job_id: str):
    if _require_user(request) is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")

    if job.status != "completed":
        raise HTTPException(status_code=409, detail="Video henüz hazır değil.")

    output_path = Path(job.output_video_path or "")
    if not output_path.exists() or not output_path.is_file():
        raise HTTPException(status_code=404, detail="Çıktı videosu bulunamadı.")

    return FileResponse(
        path=output_path,
        filename=f"model_swap_{job.id}.mp4",
        media_type="video/mp4",
    )


@router.post("/web/images/edit", response_class=HTMLResponse)
async def edit_product_image_from_web(
    request: Request,
    product_type: str = Form(...),
    style_prompt: str = Form(...),
    image: UploadFile = File(...),
):
    current_user = _require_user(request)
    if current_user is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    clean_product_type = product_type.strip()
    clean_style_prompt = style_prompt.strip()

    if not clean_product_type or not clean_style_prompt:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                **_home_context(
                    request=request,
                    current_user=current_user,
                    image_error="Ürün türü ve stil açıklaması boş bırakılamaz.",
                    image_values={
                        "product_type": clean_product_type,
                        "style_prompt": clean_style_prompt,
                    },
                ),
            },
            status_code=400,
        )

    if not validate_image_name(image.filename or ""):
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                **_home_context(
                    request=request,
                    current_user=current_user,
                    image_error="Desteklenmeyen görsel formatı. (png, jpg, jpeg, webp)",
                    image_values={
                        "product_type": clean_product_type,
                        "style_prompt": clean_style_prompt,
                    },
                ),
            },
            status_code=400,
        )

    image_id = str(uuid4())
    extension = Path(image.filename or "input.png").suffix.lower()
    source_path = IMAGE_INPUTS_DIR / f"{image_id}{extension}"
    output_path = IMAGE_OUTPUTS_DIR / f"{image_id}.png"
    source_path.write_bytes(await image.read())

    try:
        edit_product_image(
            source_path=source_path,
            output_path=output_path,
            product_type=clean_product_type,
            style_prompt=clean_style_prompt,
        )
    except UnsafeImageError as exc:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                **_home_context(
                    request=request,
                    current_user=current_user,
                    image_error=str(exc),
                    image_values={
                        "product_type": clean_product_type,
                        "style_prompt": clean_style_prompt,
                    },
                ),
            },
            status_code=400,
        )

    return templates.TemplateResponse(
        request,
        "image_result.html",
        {
            "image_id": image_id,
            "product_type": clean_product_type,
            "style_prompt": clean_style_prompt,
            "source_url": f"/media/images/uploads/{image_id}{extension}",
            "output_url": f"/media/images/outputs/{image_id}.png",
            "current_user": current_user,
            "is_admin": _is_admin_authorized(request, current_user),
        },
        status_code=201,
    )


@router.get("/web/images/{image_id}/download")
def download_edited_image(request: Request, image_id: str):
    if _require_user(request) is None:
        return RedirectResponse(url="/auth/login", status_code=303)

    output_path = IMAGE_OUTPUTS_DIR / f"{image_id}.png"
    if not output_path.exists() or not output_path.is_file():
        raise HTTPException(status_code=404, detail="Düzenlenen görsel bulunamadı.")

    return FileResponse(
        path=output_path,
        filename=f"product_style_{image_id}.png",
        media_type="image/png",
    )
