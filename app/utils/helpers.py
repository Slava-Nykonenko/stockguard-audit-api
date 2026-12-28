from collections.abc import Sequence
from urllib.parse import urlencode

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.base import ExecutableOption
from sqlalchemy.sql.selectable import Select


async def generate_page_link(request: Request, page_number: int, per_page: int) -> str:
    params = dict(request.query_params)
    params["page"] = page_number  # type: ignore
    params["per_page"] = per_page  # type: ignore

    return f"{request.url.path}?{urlencode(params)}"


async def pagination_helper(
    request: Request,
    page: int,
    per_page: int,
    db: AsyncSession,
    stmt: Select,
    load_options: Sequence[ExecutableOption] = (),
    scalars: bool = True,
) -> dict:
    offset = (page - 1) * per_page
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total_items = (await db.execute(count_stmt)).scalar_one()
    total_pages = (total_items + per_page - 1) // per_page

    prev_page = (
        await generate_page_link(request, page - 1, per_page) if page > 1 else None
    )
    next_page = (
        await generate_page_link(request, page + 1, per_page)
        if page < total_pages
        else None
    )

    page_stmt = stmt.offset(offset).limit(per_page)
    if load_options:
        page_stmt = page_stmt.options(*load_options)

    result = await db.execute(page_stmt)

    return {
        "items": result.scalars().all() if scalars else result.all(),
        "total_pages": total_pages,
        "total_items": total_items,
        "prev_page": prev_page,
        "next_page": next_page,
    }
