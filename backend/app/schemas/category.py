from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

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
    """Every field is optional: only the ones sent are changed.

    `parent_id` and `description` accept an explicit null (move to the top
    level, clear the description), so "not sent" and "null" mean different things.
    """

    name: CategoryName | None = None
    icon: IconKey | None = None
    colour: ColourKey | None = None
    description: CategoryDescription | None = None
    parent_id: int | None = None

    @model_validator(mode="after")
    def check_fields_sent(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change")
        for field in ("name", "icon", "colour"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class CategoryOrder(BaseModel):
    # Every category in one group of siblings, in the order they should appear.
    ids: list[int] = Field(min_length=1)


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


class CategoryImpact(BaseModel):
    """What deleting a category would touch, so the screen can warn first."""

    transaction_count: int
