"""One-time, idempotent migration helper from local sparelink.db to Supabase PostgreSQL.

Usage:
    set DATABASE_URL=postgresql://...
    python scripts/migrate_sqlite_to_supabase.py

Does NOT delete any existing records in SQLite or PostgreSQL.
Skips empty placeholder spare-part rows (blank name or part_number).
"""

import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import func, text  # noqa: E402

from backend import models  # noqa: E402
from backend.database import Base, DATABASE_BACKEND, SessionLocal, engine  # noqa: E402

SQLITE_PATH = ROOT / "sparelink.db"


def main() -> None:
    if DATABASE_BACKEND != "postgresql":
        raise SystemExit(
            "DATABASE_URL must point to Supabase PostgreSQL before running migration."
        )
    if not SQLITE_PATH.exists():
        raise SystemExit(f"Local SQLite file not found: {SQLITE_PATH}")

    Base.metadata.create_all(bind=engine)

    src = sqlite3.connect(SQLITE_PATH)
    src.row_factory = sqlite3.Row
    cur = src.cursor()

    sqlite_suppliers = cur.execute(
        "SELECT id, name, location, email, phone FROM suppliers ORDER BY id ASC"
    ).fetchall()
    sqlite_parts = cur.execute(
        "SELECT id, name, part_number, category, description, quantity, price, "
        "supplier_id, image_path FROM spare_parts ORDER BY id ASC"
    ).fetchall()
    src.close()

    db = SessionLocal()
    try:
        supplier_id_map: dict[int, int] = {}
        inserted_suppliers = 0

        for row in sqlite_suppliers:
            email = (row["email"] or "").strip()
            name = (row["name"] or "").strip()
            location = (row["location"] or "").strip()
            if not email or not name or not location:
                continue

            existing = (
                db.query(models.Supplier)
                .filter(func.lower(models.Supplier.email) == email.lower())
                .first()
            )
            if existing:
                supplier_id_map[row["id"]] = existing.id
                continue

            supplier = models.Supplier(
                name=name,
                location=location,
                email=email,
                phone=(row["phone"] or "").strip() or None,
            )
            db.add(supplier)
            db.flush()
            supplier_id_map[row["id"]] = supplier.id
            inserted_suppliers += 1

        inserted_parts = 0
        skipped_blank = 0
        skipped_existing = 0

        for row in sqlite_parts:
            name = (row["name"] or "").strip()
            part_number = (row["part_number"] or "").strip()
            if not name or not part_number:
                skipped_blank += 1
                continue

            target_supplier_id = supplier_id_map.get(row["supplier_id"])
            if not target_supplier_id:
                continue

            existing_part = (
                db.query(models.SparePart)
                .filter(
                    models.SparePart.supplier_id == target_supplier_id,
                    func.lower(models.SparePart.name) == name.lower(),
                    func.lower(models.SparePart.part_number) == part_number.lower(),
                    func.coalesce(models.SparePart.description, "")
                    == ((row["description"] or "").strip()),
                )
                .first()
            )
            if existing_part:
                skipped_existing += 1
                continue

            part = models.SparePart(
                name=name,
                part_number=part_number,
                category=(row["category"] or "").strip() or None,
                description=(row["description"] or "").strip() or None,
                quantity=int(row["quantity"] or 0),
                price=float(row["price"]) if row["price"] is not None else None,
                supplier_id=target_supplier_id,
                image_path=(row["image_path"] or "").strip() or None,
            )
            db.add(part)
            inserted_parts += 1

        db.commit()

        # Keep PostgreSQL sequences aligned after any manual inserts
        for table in ("suppliers", "spare_parts"):
            db.execute(
                text(
                    f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM {table}), 1), true)"
                )
            )
        db.commit()

        print(
            f"Migration complete: inserted {inserted_suppliers} supplier(s), "
            f"{inserted_parts} spare part(s) "
            f"(skipped {skipped_existing} duplicate(s), {skipped_blank} blank row(s))."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
