from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

# Reusable validation for skill names
Skill = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
    ),
]


class AppBaseModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",  # Prevents unexpected fields being sliently accepted
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )


class Candidate(AppBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    skills: list[Skill] = Field(default_factory=list, max_length=100)
    professional_experience_years: float | None = Field(default=None, ge=0, le=80)
    internship_experience_years: float | None = Field(default=None, ge=0, le=80)
    experience_summary: str | None = Field(default=None, min_length=1, max_length=2000)


class JobRequirements(AppBaseModel):
    job_role: str = Field(min_length=1, max_length=150)
    required_skills: list[Skill] = Field(default_factory=list, max_length=100)
    minimum_professional_experience_years: float = Field(ge=0, le=80)
    internship_required: bool
    minimum_internship_experience_years: float = Field(ge=0, le=80)


class MatchResult(AppBaseModel):
    matched_skills: list[Skill] = Field(default_factory=list, max_length=100)
    missing_skills: list[Skill] = Field(default_factory=list, max_length=100)
    skill_match_percentage: float = Field(ge=0, le=100)


class ExperienceMatchResult(AppBaseModel):
    professional_experience_met: bool | None = None
    internship_experience_met: bool | None = None


class AnalysisResult(AppBaseModel):
    candidate: Candidate
    skill_match: MatchResult
    experience_match: ExperienceMatchResult
    is_eligible: bool
