from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


@dataclass
class PageParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def page_params(page: Annotated[int, Query(ge=1, le=100000)] = 1, page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 10) -> PageParams:
    return PageParams(page, page_size)


Pager = Annotated[PageParams, Depends(page_params)]


def paginate(db: Session, stmt: Select, pager: PageParams) -> tuple[list, int]:
    """Returns (rows for the page, total count). `stmt` must already be filtered and ordered."""
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(stmt.limit(pager.page_size).offset(pager.offset)).all()
    return rows, total
