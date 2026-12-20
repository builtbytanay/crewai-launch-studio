from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Source(StrictModel):
    id: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,40}$')
    title: Text
    notes: Text


class Brief(StrictModel):
    product: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    audience: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    objective: Text
    sources: list[Source] = Field(min_length=1, max_length=8)

    @model_validator(mode='after')
    def unique_sources(self):
        if len({source.id for source in self.sources}) != len(self.sources):
            raise ValueError('Source IDs must be unique')
        return self


class Finding(StrictModel):
    statement: Text
    source_id: str
    quote: Text


class EvidenceReport(StrictModel):
    findings: list[Finding] = Field(min_length=1, max_length=12)
    gaps: list[Text] = Field(min_length=1, max_length=10)


class Experiment(StrictModel):
    action: Text
    success_metric: Text
    source_ids: list[str] = Field(min_length=1, max_length=8)


class LaunchPlan(StrictModel):
    title: Text
    summary: Text
    findings: list[Finding] = Field(min_length=1, max_length=12)
    experiments: list[Experiment] = Field(min_length=1, max_length=8)
    assumptions: list[Text] = Field(min_length=1, max_length=10)
    risks: list[Text] = Field(min_length=1, max_length=10)


class RunResult(StrictModel):
    run_id: str
    mode: Literal['demo', 'live']
    elapsed_ms: int
    plan: LaunchPlan


def validate_evidence(plan: LaunchPlan, brief: Brief):
    sources = {source.id: source.notes for source in brief.sources}
    for finding in plan.findings:
        if finding.source_id not in sources or finding.quote not in sources[finding.source_id]:
            raise ValueError('Finding must cite a supplied source with an exact quote')
    for experiment in plan.experiments:
        if any(source_id not in sources for source_id in experiment.source_ids):
            raise ValueError('Experiment cites an unknown source')
