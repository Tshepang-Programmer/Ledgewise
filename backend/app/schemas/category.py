from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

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
    # Required for a top-level category. A subcategory takes its parent's section.
    classification: Classification | None = None
    parent_id: int | None = None
    icon: IconKey = "tag"
    colour: ColourKey = "emerald"
    description: CategoryDescription | None = None

    @model_validator(mode="after")
    def top_level_needs_a_classification(self) -> Self:
        if self.parent_id is None and self.classification is None:
            raise ValueError("classification is required for a top-level category")
        return self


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
