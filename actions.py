"""Validation shared by the desktop and cloud APIs."""
from typing import Annotated, Literal
from pydantic import BaseModel, Field

Unit = Annotated[float, Field(ge=0, le=1)]


class Add(BaseModel):
    revision: int
    op: Literal["add"]
    a: tuple[Unit, Unit]
    b: tuple[Unit, Unit]


class Remove(BaseModel):
    revision: int
    op: Literal["remove"]
    fry: str


class Rate(BaseModel):
    revision: int
    op: Literal["rate"]
    fry: str
    rating: Annotated[int, Field(strict=True, ge=0, le=100)] | None
