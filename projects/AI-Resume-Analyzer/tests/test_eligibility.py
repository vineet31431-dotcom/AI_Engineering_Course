import pytest

from eligibility import check_eligibility
from matcher import match_experience, match_skills
from models import Candidate, ExperienceMatchResult, JobRequirements, MatchResult


@pytest.fixture
def job() -> JobRequirements:
    return JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1,
        internship_required=True,
        minimum_internship_experience_years=0.5,
    )


def test_eligible_when_all_requirements_are_met(job: JobRequirements) -> None:
    skill_result = MatchResult(skill_match_percentage=80)
    experience_result = ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=True,
    )

    result = check_eligibility(job, skill_result, experience_result)

    assert result is True


def test_ineligible_when_skill_match_is_below_70(job: JobRequirements) -> None:
    skill_result = MatchResult(skill_match_percentage=69.99)
    experience_result = ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=True,
    )

    result = check_eligibility(job, skill_result, experience_result)

    assert result is False


def test_exactly_70_percent_skill_match_is_eligible(job: JobRequirements) -> None:
    skill_result = MatchResult(skill_match_percentage=70)
    experience_result = ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=True,
    )

    result = check_eligibility(job, skill_result, experience_result)

    assert result is True


def test_ineligible_when_professional_experience_not_met(
    job: JobRequirements,
) -> None:
    skill_result = MatchResult(skill_match_percentage=90)
    experience_result = ExperienceMatchResult(
        professional_experience_met=False,
        internship_experience_met=True,
    )

    result = check_eligibility(job, skill_result, experience_result)

    assert result is False


def test_ineligible_when_professional_experience_is_unknown(
    job: JobRequirements,
) -> None:
    skill_result = MatchResult(skill_match_percentage=90)
    experience_result = ExperienceMatchResult(
        professional_experience_met=None,
        internship_experience_met=True,
    )

    result = check_eligibility(job, skill_result, experience_result)

    assert result is False


def test_ineligible_when_required_internship_is_not_met(
    job: JobRequirements,
) -> None:
    skill_result = MatchResult(skill_match_percentage=90)
    experience_result = ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=False,
    )

    result = check_eligibility(job, skill_result, experience_result)

    assert result is False


def test_ineligible_when_required_internship_is_unknown(
    job: JobRequirements,
) -> None:
    skill_result = MatchResult(skill_match_percentage=90)
    experience_result = ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=None,
    )

    result = check_eligibility(job, skill_result, experience_result)

    assert result is False


def test_eligible_when_internship_is_not_required() -> None:
    job_without_internship = JobRequirements(
        job_role="Junior Python Developer",
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    skill_result = MatchResult(skill_match_percentage=90)
    experience_result = ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=None,
    )

    result = check_eligibility(
        job_without_internship,
        skill_result,
        experience_result,
    )

    assert result is True


def test_matcher_and_eligibility_accept_qualified_candidate() -> None:
    candidate = Candidate(
        skills=["Python", "SQL"],
        professional_experience_years=1.0,
        internship_experience_years=0.5,
    )

    job = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1.0,
        internship_required=True,
        minimum_internship_experience_years=0.5,
    )

    skill_result = match_skills(candidate, job)
    experience_result = match_experience(candidate, job)

    result = check_eligibility(job, skill_result, experience_result)

    assert skill_result.skill_match_percentage == 100
    assert experience_result.professional_experience_met is True
    assert experience_result.internship_experience_met is True
    assert result is True


def test_matcher_and_eligibility_reject_candidate_with_insufficient_skills() -> None:
    candidate = Candidate(
        skills=["Python"],
        professional_experience_years=2,
        internship_experience_years=1,
    )

    job = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1,
        internship_required=True,
        minimum_internship_experience_years=0.5,
    )

    skill_result = match_skills(candidate, job)
    experience_result = match_experience(candidate, job)

    result = check_eligibility(job, skill_result, experience_result)

    assert skill_result.skill_match_percentage == 50
    assert result is False


def test_matcher_and_eligibility_allow_missing_optional_internship() -> None:
    candidate = Candidate(
        skills=["Python", "SQL"],
        professional_experience_years=1,
        internship_experience_years=None,
    )

    job = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    skill_result = match_skills(candidate, job)
    experience_result = match_experience(candidate, job)

    result = check_eligibility(job, skill_result, experience_result)

    assert experience_result.internship_experience_met is None
    assert result is True


def test_matcher_and_eligibility_reject_insufficient_required_internship() -> None:
    candidate = Candidate(
        skills=["Python", "SQL"],
        professional_experience_years=2,
        internship_experience_years=0.25,
    )

    job = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1,
        internship_required=True,
        minimum_internship_experience_years=0.5,
    )

    skill_result = match_skills(candidate, job)
    experience_result = match_experience(candidate, job)

    result = check_eligibility(job, skill_result, experience_result)

    assert experience_result.internship_experience_met is False
    assert result is False


def test_match_skills_is_case_insensitive() -> None:
    candidate = Candidate(
        skills=["python", "SQL"],
        professional_experience_years=2,
        internship_experience_years=1,
    )
    job = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "sql"],
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    result = match_skills(candidate, job)

    assert result.matched_skills == ["Python", "sql"]
    assert result.missing_skills == []
    assert result.skill_match_percentage == 100


def test_match_skills_handles_whitespace() -> None:
    candidate = Candidate(
        skills=[" Python ", " SQL "],
        professional_experience_years=2,
    )
    job = JobRequirements(
        job_role="Python Developer",
        required_skills=[" Python ", "SQL"],
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    result = match_skills(candidate, job)

    assert result.skill_match_percentage == 100
    assert result.missing_skills == []


def test_candidate_with_no_skills_is_ineligible() -> None:
    candidate = Candidate(
        skills=[],
        professional_experience_years=2,
    )
    job = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    skill_result = match_skills(candidate, job)
    experience_result = match_experience(candidate, job)

    assert skill_result.skill_match_percentage == 0
    assert skill_result.missing_skills == ["Python", "SQL"]
    assert check_eligibility(job, skill_result, experience_result) is False


def test_job_with_no_required_skills_has_zero_match() -> None:
    candidate = Candidate(
        skills=["Python"],
        professional_experience_years=2,
    )
    job = JobRequirements(
        job_role="General Developer",
        required_skills=[],
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    result = match_skills(candidate, job)

    assert result.skill_match_percentage == 0
    assert result.matched_skills == []
    assert result.missing_skills == []


def test_duplicate_required_skills_do_not_inflate_match_percentage() -> None:
    candidate = Candidate(
        skills=["Python"],
        professional_experience_years=2,
    )
    job = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "Python", "SQL"],
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    result = match_skills(candidate, job)

    # Python is one unique requirement, not two.
    assert result.skill_match_percentage == 50


def test_professional_experience_exactly_at_minimum_is_met() -> None:
    candidate = Candidate(
        professional_experience_years=2,
    )
    job = JobRequirements(
        job_role="Developer",
        minimum_professional_experience_years=2,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    result = match_experience(candidate, job)

    assert result.professional_experience_met is True


def test_professional_experience_just_below_minimum_is_not_met() -> None:
    candidate = Candidate(
        professional_experience_years=1.99,
    )
    job = JobRequirements(
        job_role="Developer",
        minimum_professional_experience_years=2,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    result = match_experience(candidate, job)

    assert result.professional_experience_met is False


def test_missing_professional_experience_returns_unknown() -> None:
    candidate = Candidate(
        professional_experience_years=None,
    )
    job = JobRequirements(
        job_role="Developer",
        minimum_professional_experience_years=1,
        internship_required=False,
        minimum_internship_experience_years=0,
    )

    result = match_experience(candidate, job)

    assert result.professional_experience_met is None


def test_internship_experience_exactly_at_minimum_is_met() -> None:
    candidate = Candidate(
        internship_experience_years=0.5,
    )
    job = JobRequirements(
        job_role="Developer",
        minimum_professional_experience_years=0,
        internship_required=True,
        minimum_internship_experience_years=0.5,
    )

    result = match_experience(candidate, job)

    assert result.internship_experience_met is True


def test_internship_experience_just_below_minimum_is_not_met() -> None:
    candidate = Candidate(
        internship_experience_years=0.49,
    )
    job = JobRequirements(
        job_role="Developer",
        minimum_professional_experience_years=0,
        internship_required=True,
        minimum_internship_experience_years=0.5,
    )

    result = match_experience(candidate, job)

    assert result.internship_experience_met is False
