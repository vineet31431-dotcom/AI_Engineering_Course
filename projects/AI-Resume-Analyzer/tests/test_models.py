import pytest
from pydantic import ValidationError

from models import (
    Candidate,
    ExperienceMatchResult,
    JobRequirements,
    MatchResult,
)

# Candidate validation tests


@pytest.mark.parametrize(
    "experience",
    [-1, float("nan"), float("inf"), float("-inf")],
)
def test_candidate_rejects_invalid_professional_experience(
    experience: float,
) -> None:
    with pytest.raises(ValidationError):
        Candidate(professional_experience_years=experience)


@pytest.mark.parametrize(
    "experience",
    [-1, float("nan"), float("inf"), float("-inf")],
)
def test_candidate_rejects_invalid_internship_experience(
    experience: float,
) -> None:
    with pytest.raises(ValidationError):
        Candidate(internship_experience_years=experience)


def test_candidate_rejects_empty_skill() -> None:
    with pytest.raises(ValidationError):
        Candidate(skills=["   "])


def test_candidate_rejects_unexpected_field() -> None:
    with pytest.raises(ValidationError):
        Candidate.model_validate({"unknown_field": "test"})


def test_candidate_rejects_experience_above_limit() -> None:
    with pytest.raises(ValidationError):
        Candidate(professional_experience_years=81)


def test_candidate_accepts_missing_optional_fields() -> None:
    candidate = Candidate()

    assert candidate.name is None
    assert candidate.email is None
    assert candidate.skills == []
    assert candidate.professional_experience_years is None
    assert candidate.internship_experience_years is None
    assert candidate.experience_summary is None


def test_candidate_accepts_valid_data() -> None:
    candidate = Candidate(
        name="Alex Morgan",
        email="alex@example.com",
        skills=["Python", "SQL"],
        professional_experience_years=2.5,
        internship_experience_years=0.5,
        experience_summary="Python developer with 2.5 years of experience.",
    )

    assert candidate.name == "Alex Morgan"
    assert candidate.professional_experience_years == 2.5
    assert candidate.skills == ["Python", "SQL"]


# Job requirements validation tests


def test_job_rejects_negative_professional_experience() -> None:
    with pytest.raises(ValidationError):
        JobRequirements(
            job_role="Python Developer",
            minimum_professional_experience_years=-1,
            minimum_internship_experience_years=0,
            internship_required=False,
        )


def test_job_rejects_unexpected_field() -> None:
    with pytest.raises(ValidationError):
        JobRequirements.model_validate(
            {
                "job_role": "Python Developer",
                "minimum_professional_experience_years": 1,
                "minimum_internship_experience_years": 0,
                "internship_required": False,
                "extra_field": "test",
            }
        )


def test_job_accepts_zero_experience_requirements() -> None:
    job = JobRequirements(
        job_role="Fresher Python Developer",
        minimum_professional_experience_years=0,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    assert job.minimum_professional_experience_years == 0
    assert job.minimum_internship_experience_years == 0


# Match result validation tests


def test_match_result_rejects_percentage_above_100() -> None:
    with pytest.raises(ValidationError):
        MatchResult(skill_match_percentage=101)


def test_match_result_rejects_negative_percentage() -> None:
    with pytest.raises(ValidationError):
        MatchResult(skill_match_percentage=-1)


def test_match_result_accepts_valid_percentage() -> None:
    result = MatchResult(skill_match_percentage=70)

    assert result.skill_match_percentage == 70


# Experience result validation tests


def test_experience_result_accepts_unknown_status() -> None:
    result = ExperienceMatchResult(
        professional_experience_met=None,
        internship_experience_met=None,
    )

    assert result.professional_experience_met is None
    assert result.internship_experience_met is None


# Boundary validation tests


@pytest.mark.parametrize("experience", [0, 80])
def test_candidate_accepts_experience_boundaries(experience: float) -> None:
    candidate = Candidate(professional_experience_years=experience)

    assert candidate.professional_experience_years == experience


@pytest.mark.parametrize("experience", [-0.01, 80.01])
def test_candidate_rejects_experience_outside_boundaries(
    experience: float,
) -> None:
    with pytest.raises(ValidationError):
        Candidate(professional_experience_years=experience)


def test_candidate_accepts_maximum_skill_length() -> None:
    candidate = Candidate(skills=["A" * 100])

    assert len(candidate.skills[0]) == 100


def test_candidate_rejects_excessive_skill_length() -> None:
    with pytest.raises(ValidationError):
        Candidate(skills=["A" * 101])


def test_candidate_rejects_more_than_100_skills() -> None:
    with pytest.raises(ValidationError):
        Candidate(skills=["Python"] * 101)


@pytest.mark.parametrize("percentage", [0, 70, 100])
def test_match_result_accepts_percentage_boundaries(percentage: float) -> None:
    result = MatchResult(skill_match_percentage=percentage)

    assert result.skill_match_percentage == percentage


@pytest.mark.parametrize(
    "percentage",
    [float("nan"), float("inf"), float("-inf")],
)
def test_match_result_rejects_non_finite_percentage(
    percentage: float,
) -> None:
    with pytest.raises(ValidationError):
        MatchResult(skill_match_percentage=percentage)


def test_job_rejects_empty_job_role() -> None:
    with pytest.raises(ValidationError):
        JobRequirements(
            job_role="   ",
            minimum_professional_experience_years=0,
            minimum_internship_experience_years=0,
            internship_required=False,
        )


def test_job_rejects_empty_required_skill() -> None:
    with pytest.raises(ValidationError):
        JobRequirements(
            job_role="Python Developer",
            required_skills=["   "],
            minimum_professional_experience_years=0,
            minimum_internship_experience_years=0,
            internship_required=False,
        )


def test_job_accepts_required_internship() -> None:
    job = JobRequirements(
        job_role="Python Developer",
        minimum_professional_experience_years=0,
        minimum_internship_experience_years=1,
        internship_required=True,
    )

    assert job.internship_required is True
