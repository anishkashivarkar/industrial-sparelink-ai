from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from ai_engine.matching import match_spare_parts

from backend.database import engine, Base, get_db
from backend import models, schemas

import os
import uuid
import shutil

from pathlib import Path
from fastapi import UploadFile, File
from PIL import Image
from fastapi.staticfiles import StaticFiles

from supabase import create_client

# Create database tables
Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="Industrial SpareLink AI",
    description="AI-powered industrial spare parts discovery platform",
    version="1.0.0",
)

# Image storage configuration

UPLOAD_DIR = "uploads"

os.makedirs(UPLOAD_DIR, exist_ok=True)

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


# Home Route
@app.get("/")
def home():

    return {"message": "Industrial SpareLink AI is running", "status": "Success"}


# Health Check
@app.get("/health")
def health_check():

    return {"status": "healthy"}


# Add Supplier
@app.post("/suppliers", response_model=schemas.SupplierResponse)
def add_supplier(supplier: schemas.SupplierCreate, db: Session = Depends(get_db)):

    existing_supplier = (
        db.query(models.Supplier)
        .filter(models.Supplier.email == supplier.email)
        .first()
    )

    if existing_supplier:
        raise HTTPException(status_code=400, detail="Supplier email already registered")

    new_supplier = models.Supplier(**supplier.model_dump())

    db.add(new_supplier)

    db.commit()

    db.refresh(new_supplier)

    return new_supplier


# Get All Suppliers
@app.get("/suppliers")
def get_suppliers(db: Session = Depends(get_db)):

    return db.query(models.Supplier).all()


# Add Spare Part
@app.post("/parts", response_model=schemas.SparePartResponse)
def add_spare_part(part: schemas.SparePartCreate, db: Session = Depends(get_db)):

    supplier = (
        db.query(models.Supplier).filter(models.Supplier.id == part.supplier_id).first()
    )

    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    new_part = models.SparePart(**part.model_dump())

    db.add(new_part)

    db.commit()

    db.refresh(new_part)

    return new_part


# Get All Spare Parts
@app.get("/parts")
def get_parts(db: Session = Depends(get_db)):

    return db.query(models.SparePart).all()


@app.delete("/parts/{part_id}")
def delete_part(part_id: int, db: Session = Depends(get_db)):

    part = db.query(models.SparePart).filter(models.SparePart.id == part_id).first()

    if not part:
        raise HTTPException(status_code=404, detail="Spare part not found")

    db.delete(part)
    db.commit()

    return {"message": "Spare part deleted successfully"}


# Intelligent Spare Part Search


@app.get("/search")
def search_spare_parts(query: str, db: Session = Depends(get_db)):

    spare_parts = db.query(models.SparePart).filter(models.SparePart.quantity > 0).all()

    results = match_spare_parts(query, spare_parts)

    return {"query": query, "total_matches": len(results), "results": results}


@app.post("/upload-image")
async def upload_image(file: UploadFile = File(...)):

    allowed_extensions = [".jpg", ".jpeg", ".png", ".webp"]

    extension = Path(file.filename).suffix.lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400, detail="Only JPG, JPEG, PNG and WEBP images are allowed."
        )

    try:
        contents = await file.read()

        if len(contents) > 5 * 1024 * 1024:
            raise HTTPException(
                status_code=400, detail="Image size must be less than 5 MB."
            )

        from io import BytesIO

        image = Image.open(BytesIO(contents))
        image.verify()

        filename = f"{uuid.uuid4().hex}{extension}"

        content_types = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
        }

        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_KEY")

        if not supabase_url or not supabase_key:
            raise HTTPException(
                status_code=500, detail="Supabase credentials are missing."
            )

        supabase = create_client(supabase_url, supabase_key)

        supabase.storage.from_("spare-part-images").upload(
            filename,
            contents,
            file_options={"content-type": content_types[extension], "upsert": "false"},
        )

        image_url = supabase.storage.from_("spare-part-images").get_public_url(filename)

        return {"message": "Image uploaded successfully", "image_path": image_url}

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image upload failed: {str(e)}")
