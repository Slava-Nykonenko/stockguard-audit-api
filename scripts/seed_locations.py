import asyncio
from importlib import import_module

insert = import_module("sqlalchemy.dialects.postgresql").insert

from app.core.db import AsyncSessionLocal
from app.models.inventory import Location

FLOORS = ("A", "B")
AISLES = 20
RACKS = 20
SHELVES = 6
BATCH_SIZE = 1000


def build_location_rows() -> list[dict]:
    rows: list[dict] = []
    for floor in FLOORS:
        for aisle in range(1, AISLES + 1):
            for rack in range(1, RACKS + 1):
                for shelf in range(1, SHELVES + 1):
                    code = f"{floor}{aisle:02d}-{rack:03d}-{shelf:03d}"
                    rows.append(
                        {
                            "location_code": code,
                            "is_free": True,
                            "notes": f"Floor {floor}, Aisle {aisle:02d}, Rack {rack:03d}, Shelf {shelf:03d}",
                        }
                    )
    return rows


async def seed_locations() -> None:
    rows = build_location_rows()
    inserted_total = 0

    async with AsyncSessionLocal() as session:
        for i in range(0, len(rows), BATCH_SIZE):
            batch = rows[i : i + BATCH_SIZE]
            stmt = (
                insert(Location)
                .values(batch)
                .on_conflict_do_nothing(index_elements=["location_code"])
            )
            result = await session.execute(stmt)
            inserted_total += result.rowcount or 0
        await session.commit()

    print(f"Seeded {inserted_total} new locations (total catalog size: {len(rows)}).")


if __name__ == "__main__":
    asyncio.run(seed_locations())
