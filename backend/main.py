"""
AcneScope — FastAPI Backend
Loads the YOLO model once at startup. All requests reuse the same instance.
"""
import asyncio
import io, logging, os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from services.analysis_service import AnalysisService

# ── Global service (loaded once) ──────────────────────────────────────────────
svc: Optional[AnalysisService] = None
logger = logging.getLogger("acnescope.api")

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_IMAGE_PIXELS = 12_000_000
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/jpg", "image/png"}


def _positive_int_env(name: str, default: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except ValueError:
        logger.warning("Invalid %s=%r. Falling back to %s.", name, raw, default)
        return default
    return max(1, value)


INFERENCE_CONCURRENCY = _positive_int_env("INFERENCE_CONCURRENCY", 1)
_inference_semaphore = asyncio.Semaphore(INFERENCE_CONCURRENCY)

# Keep Pillow's decompression guard aligned with the explicit upload policy.
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


async def _read_upload_image(upload: UploadFile, field_label: str) -> tuple[bytes, Image.Image]:
    content_type = (upload.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"{field_label} must be a JPG or PNG image.",
        )

    raw = await upload.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail=f"{field_label} is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"{field_label} is too large. Upload an image under 20 MB.",
        )

    try:
        with Image.open(io.BytesIO(raw)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw)) as img:
            pil = img.convert("RGB")
    except Image.DecompressionBombError:
        raise HTTPException(
            status_code=413,
            detail=f"{field_label} has too many pixels. Upload a smaller image.",
        )
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(
            status_code=400,
            detail=f"Could not open {field_label}. Upload a valid JPG or PNG.",
        )

    pixel_count = pil.width * pil.height
    if pixel_count > MAX_IMAGE_PIXELS:
        raise HTTPException(
            status_code=413,
            detail=f"{field_label} has too many pixels. Upload an image under 12 megapixels.",
        )

    return raw, pil


def _validate_threshold(name: str, value: float) -> None:
    if not 0.0 < value <= 1.0:
        raise HTTPException(
            status_code=422,
            detail=f"{name} must be greater than 0 and less than or equal to 1.",
        )


async def _run_with_inference_limit(func, *args, **kwargs):
    async with _inference_semaphore:
        return await run_in_threadpool(func, *args, **kwargs)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global svc
    model_path = os.environ.get("MODEL_PATH", "best.pt")
    print(f"[startup] Loading model from: {model_path}")
    svc = AnalysisService(model_path)
    print("[startup] Model ready.")
    yield
    print("[shutdown] Goodbye.")


app = FastAPI(title="AcneScope API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "model_loaded": svc is not None}


# ── Main analysis endpoint ────────────────────────────────────────────────────
@app.post("/analyze")
async def analyze(
    image:         UploadFile = File(...),
    conf:          float      = Form(0.40),
    iou:           float      = Form(0.45),
    skin_type:     str        = Form("oily"),
    show_masks:    bool       = Form(True),
    patient_label: str        = Form(""),
):
    if svc is None:
        raise HTTPException(503, "Model not initialised — check server logs.")

    _validate_threshold("conf", conf)
    _validate_threshold("iou", iou)
    raw, pil = await _read_upload_image(image, "image")

    try:
        result = await _run_with_inference_limit(
            svc.run,
            pil_image   = pil,
            image_bytes = raw,
            conf        = conf,
            iou         = iou,
            skin_type   = skin_type,
            show_masks  = show_masks,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Analysis failed: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="Analysis failed. Please try another image or check server logs.",
        )

    if "error" in result:
        raise HTTPException(422, result["error"])

    return result


# ── PDF report endpoint ───────────────────────────────────────────────────────
@app.post("/ingredients/extract")
async def ingredients_extract(label_image: UploadFile = File(...)):
    """
    Extract ingredients from a product label photo using Groq vision API.
    Returns: { status, ingredients, product_name, message }
    """
    _, pil = await _read_upload_image(label_image, "label image")

    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from utils.ocr_ingredients import extract_ingredients_via_api, OCRStatus

        ingr_list, prod_name, status = await run_in_threadpool(
            extract_ingredients_via_api,
            pil,
        )

        if status == OCRStatus.NO_KEY:
            return {"status": "no_key", "ingredients": [], "product_name": None,
                    "message": "GROQ_API_KEY not configured."}
        if status == OCRStatus.NOT_FOUND:
            return {"status": "not_found", "ingredients": [], "product_name": None,
                    "message": prod_name}
        if status == OCRStatus.API_ERROR:
            return {"status": "api_error", "ingredients": [], "product_name": None,
                    "message": prod_name}

        return {"status": "ok", "ingredients": ingr_list,
                "product_name": prod_name, "message": ""}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Ingredient extraction failed: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="Ingredient extraction failed. Please try again later.",
        )


@app.post("/ingredients/analyse")
async def ingredients_analyse(ingredients: str = Form(...)):
    """
    Analyse a confirmed ingredient list for conflicts and concerns.
    ingredients: JSON-encoded list of ingredient strings.
    Returns full IngredientReport as dict.
    """
    import json as _json
    try:
        ingr_list = _json.loads(ingredients)
    except Exception:
        raise HTTPException(400, "ingredients must be a JSON array of strings.")
    if not isinstance(ingr_list, list) or not all(isinstance(i, str) for i in ingr_list):
        raise HTTPException(400, "ingredients must be a JSON array of strings.")

    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from utils.ocr_ingredients import analyse_product, ConflictEntry

        report = await run_in_threadpool(analyse_product, ingr_list, "User-confirmed list")

        return {
            "product_name":        report.product_name,
            "ingredients":         report.ingredients,
            "total_ingredients":   report.total_ingredients,
            "verdict":             report.verdict,
            "verdict_reason":      report.verdict_reason,
            "conflict_severity":   report.conflict_severity,
            "conflicts": [
                {
                    "category_a":    c.category_a,
                    "category_b":    c.category_b,
                    "severity":      c.severity,
                    "explanation":   c.explanation,
                    "alternative":   c.alternative,
                    "ingredients_a": c.ingredients_a,
                    "ingredients_b": c.ingredients_b,
                }
                for c in report.conflicts
            ],
            "beneficial": [
                [name, note] for name, note in report.beneficial
            ],
            "potentially_harmful": [
                [name, note] for name, note in report.potentially_harmful
            ],
            "category_map": report.category_map,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Ingredient analysis failed: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="Ingredient analysis failed. Please try again later.",
        )


@app.post("/report")
async def report(
    image:        UploadFile = File(...),
    conf:         float      = Form(0.40),
    iou:          float      = Form(0.45),
    skin_type:    str        = Form("oily"),
    patient_name: str        = Form("Anonymous"),
):
    if svc is None:
        raise HTTPException(503, "Model not initialised.")

    _validate_threshold("conf", conf)
    _validate_threshold("iou", iou)
    raw, pil = await _read_upload_image(image, "image")

    try:
        result = await _run_with_inference_limit(svc.run, pil, raw, conf, iou, skin_type)
        if "error" in result:
            raise HTTPException(422, result["error"])
        pdf_bytes = await run_in_threadpool(
            svc.generate_pdf,
            pil,
            result,
            patient_name,
            conf_threshold=conf,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Report generation failed: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="Report generation failed. Please try another image or check server logs.",
        )

    return Response(
        content     = pdf_bytes,
        media_type  = "application/pdf",
        headers     = {"Content-Disposition": 'attachment; filename="acnescope_report.pdf"'},
    )
