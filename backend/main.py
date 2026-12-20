from io import BytesIO
import logging
import os
from pathlib import Path
import uuid

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
import requests
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from ai_engine.matching import match_spare_parts
from backend import models, schemas
from backend.database import (
    Base,
    DATABASE_BACKEND,
    _clean_env,
    engine,
    get_db,
    is_production_env,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("sparelink.api")


def init_db() -> None:
    """Create missing database tables without deleting existing records."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified successfully (backend=%s).", DATABASE_BACKEND)
    except SQLAlchemyError as exc:
        logger.error(
            "Failed to initialize database tables (backend=%s, error=%s).",
            DATABASE_BACKEND,
            type(exc).__name__,
        )
        raise


init_db()


app = FastAPI(
    title="Industrial SpareLink AI",
    description="AI-powered industrial spare parts discovery platform",
    version="1.0.0",
)

# Image storage configuration (uses Supabase Storage in production)
UPLOAD_DIR = "uploads"
SUPABASE_URL = _clean_env(os.getenv("SUPABASE_URL")).rstrip("/")
SUPABASE_KEY = _clean_env(os.getenv("SUPABASE_KEY"))
SUPABASE_BUCKET = _clean_env(os.getenv("SUPABASE_BUCKET")) or "sparepart-images"
IS_PRODUCTION = is_production_env()

if SUPABASE_URL and SUPABASE_KEY:
    logger.info(
        "Image storage configured: backend=supabase bucket=%s",
        SUPABASE_BUCKET,
    )
elif IS_PRODUCTION:
    logger.error(
        "Supabase Storage is NOT fully configured on Render/production. "
        "Set SUPABASE_URL, SUPABASE_KEY, and SUPABASE_BUCKET."
    )
else:
    logger.warning(
        "Supabase Storage is not configured; using local '%s/' folder "
        "for development only.",
        UPLOAD_DIR,
    )

os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


def _sanitize_error_text(text_value: str) -> str:
    cleaned = (text_value or "").strip()
    if SUPABASE_KEY and SUPABASE_KEY in cleaned:
        cleaned = cleaned.replace(SUPABASE_KEY, "[REDACTED]")
    return cleaned[:300]


# Home Route
@app.get("/")
def home():
    return {"message": "Industrial SpareLink AI is running", "status": "Success"}


# Health Check (verifies live database connectivity)
@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.error("Health check database failure: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Database connection failed.",
        )

    return {
        "status": "healthy",
        "database": DATABASE_BACKEND,
        "storage": "supabase" if (SUPABASE_URL and SUPABASE_KEY) else "local",
    }


# Add Supplier
@app.post("/suppliers", response_model=schemas.SupplierResponse)
def add_supplier(supplier: schemas.SupplierCreate, db: Session = Depends(get_db)):
    try:
        existing_supplier = (
            db.query(models.Supplier)
            .filter(func.lower(models.Supplier.email) == supplier.email.lower())
            .first()
        )

        if existing_supplier:
            raise HTTPException(
                status_code=400, detail="Supplier email already registered"
            )

        new_supplier = models.Supplier(**supplier.model_dump())
        db.add(new_supplier)
        db.commit()
        db.refresh(new_supplier)
        return new_supplier

    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400, detail="Supplier email already registered"
        )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Failed to create supplier: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Database error while registering supplier."
        )


# Get All Suppliers
@app.get("/suppliers", response_model=list[schemas.SupplierResponse])
def get_suppliers(db: Session = Depends(get_db)):
    try:
        return db.query(models.Supplier).order_by(models.Supplier.id.asc()).all()
    except SQLAlchemyError as exc:
        logger.error("Failed to retrieve suppliers: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Database error while retrieving suppliers."
        )


# Add Spare Part
@app.post("/parts", response_model=schemas.SparePartResponse)
def add_spare_part(part: schemas.SparePartCreate, db: Session = Depends(get_db)):
    try:
        supplier = (
            db.query(models.Supplier)
            .filter(models.Supplier.id == part.supplier_id)
            .first()
        )

        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found")

        new_part = models.SparePart(**part.model_dump())
        db.add(new_part)
        db.commit()
        db.refresh(new_part)
        return new_part

    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Failed to add spare part: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Database error while adding spare part."
        )


# Get All Spare Parts
@app.get("/parts", response_model=list[schemas.SparePartResponse])
def get_parts(db: Session = Depends(get_db)):
    try:
        return db.query(models.SparePart).order_by(models.SparePart.id.asc()).all()
    except SQLAlchemyError as exc:
        logger.error("Failed to retrieve spare parts: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Database error while retrieving inventory."
        )


@app.delete("/parts/{part_id}")
def delete_part(part_id: int, db: Session = Depends(get_db)):
    try:
        part = (
            db.query(models.SparePart).filter(models.SparePart.id == part_id).first()
        )

        if not part:
            raise HTTPException(status_code=404, detail="Spare part not found")

        db.delete(part)
        db.commit()
        return {"message": "Spare part deleted successfully"}

    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Failed to delete spare part %s: %s", part_id, type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Database error while deleting spare part."
        )


# Intelligent Spare Part Search
@app.get("/search")
def search_spare_parts(query: str, db: Session = Depends(get_db)):
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return {"query": query, "total_matches": 0, "results": []}

    try:
        spare_parts = (
            db.query(models.SparePart)
            .options(joinedload(models.SparePart.supplier))
            .filter(models.SparePart.quantity > 0)
            .all()
        )
        results = match_spare_parts(cleaned_query, spare_parts)
        return {"query": query, "total_matches": len(results), "results": results}
    except SQLAlchemyError as exc:
        logger.error("Failed to search spare parts: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Database error while searching inventory."
        )


@app.post("/upload-image")
async def upload_image(file: UploadFile = File(...)):
    allowed_extensions = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }

    extension = Path(file.filename or "").suffix.lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG, PNG and WEBP images are allowed.",
        )

    contents = await file.read()

    if len(contents) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="Image size must be less than 5 MB.",
        )

    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    try:
        image = Image.open(BytesIO(contents))
        image.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise HTTPException(status_code=400, detail="Invalid image file.")

    filename = f"{uuid.uuid4().hex}{extension}"

    if SUPABASE_URL and SUPABASE_KEY:
        if not SUPABASE_URL.startswith(("https://", "http://")):
            logger.error("SUPABASE_URL does not start with http:// or https://")
            raise HTTPException(
                status_code=500,
                detail="Supabase Storage URL is misconfigured on the server.",
            )

        content_type = allowed_extensions[extension]
        headers = {
            "apikey": SUPABASE_KEY,
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        if not SUPABASE_KEY.startswith(("sb_secret_", "sb_publishable_")):
            headers["Authorization"] = f"Bearer {SUPABASE_KEY}"
        elif SUPABASE_KEY.startswith("sb_publishable_"):
            logger.warning(
                "SUPABASE_KEY appears to be a publishable key; server-side "
                "uploads usually require a secret/service_role key."
            )

        upload_url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{filename}"

        try:
            supabase_response = requests.post(
                upload_url,
                headers=headers,
                data=contents,
                timeout=30,
            )
        except requests.exceptions.RequestException as exc:
            logger.error(
                "Supabase Storage request failed: %s", type(exc).__name__
            )
            raise HTTPException(
                status_code=502,
                detail="Could not connect to image storage service.",
            )

        if not supabase_response.ok:
            safe_body = _sanitize_error_text(supabase_response.text)
            logger.error(
                "Supabase Storage upload failed: status=%s bucket=%s body=%s",
                supabase_response.status_code,
                SUPABASE_BUCKET,
                safe_body,
            )
            hint = ""
            if supabase_response.status_code in (401, 403):
                hint = " Check SUPABASE_KEY and bucket storage policies."
            elif supabase_response.status_code == 404:
                hint = f" Verify bucket '{SUPABASE_BUCKET}' exists."
            raise HTTPException(
                status_code=502,
                detail=f"Image storage upload failed ({supabase_response.status_code}).{hint}",
            )

        public_url = (
            f"{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_BUCKET}/{filename}"
        )
        return {
            "message": "Image uploaded successfully",
            "image_path": public_url,
        }

    if IS_PRODUCTION:
        logger.error(
            "Image upload rejected: SUPABASE_URL or SUPABASE_KEY missing on production."
        )
        raise HTTPException(
            status_code=500,
            detail=(
                "Supabase Storage is not configured on the server. "
                "Set SUPABASE_URL, SUPABASE_KEY, and SUPABASE_BUCKET."
            ),
        )

    file_path = os.path.join(UPLOAD_DIR, filename)
    with open(file_path, "wb") as buffer:
        buffer.write(contents)

    return {
        "message": "Image uploaded successfully",
        "image_path": f"/uploads/{filename}",
    }
