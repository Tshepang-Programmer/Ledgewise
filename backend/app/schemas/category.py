from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.category import Classification

IconKey = Literal[
    "cart",
    "home",
    "car",
    "heart",
    "book",
    "film",
    "shield",
    "lightning",
    "briefcase",
    "credit-card",
    "dollar",
    "tag",
]

ColourKey = Literal[
    "emerald",
    "blue",
    "violet",
    "amber",
    "rose",
    "teal",
    "orange",
    "sky",
    "indigo",
]

CategoryName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
CategoryDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500)
]


class CategoryCreate(BaseModel):
    name: CategoryName
    classification: Classification
    icon: IconKey = "tag"
    colour: ColourKey = "emerald"
    description: CategoryDescription | None = None


class CategoryUpdate(BaseModel):
    # Slice 2.1 only renames. Icon, colour and description join in slice 2.4.
    name: CategoryName


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    classification: Classification
    parent_id: int | None
    icon: str
    colour: str
    description: str | None
    is_archived: bool
    is_default: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime
