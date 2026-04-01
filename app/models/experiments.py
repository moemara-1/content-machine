from __future__ import annotations

from pydantic import Field, computed_field

from app.models.common import ModelBase, TimestampedModel, generate_id


class ExperimentDimension(ModelBase):
    name: str
    values: list[str]
    locked: bool = False


class ExperimentConfig(TimestampedModel):
    experiment_id: str = Field(default_factory=lambda: generate_id("exp"))
    project_id: str
    name: str
    description: str
    dimensions: list[ExperimentDimension]
    max_variants: int = Field(default=4, ge=1, le=20)
    active: bool = True

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id


class ExperimentResult(TimestampedModel):
    result_id: str = Field(default_factory=lambda: generate_id("expr"))
    experiment_id: str
    project_id: str
    episode_id: str
    variant_id: str | None = None
    labels: dict[str, str]
    outcome_metrics: dict[str, float] = Field(default_factory=dict)
    uplift_score: float | None = None
    winner: bool = False
    notes: list[str] = Field(default_factory=list)

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id
