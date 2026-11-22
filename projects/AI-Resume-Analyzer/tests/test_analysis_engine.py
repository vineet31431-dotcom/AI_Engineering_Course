import pytest

import analysis_engine as engine
from models import (
    AnalysisResult,
    Candidate,
    ExperienceMatchResult,
    JobRequirements,
    MatchResult,
)

requirements = JobRequirements(
    job_role="Python Developer",
    required_skills=["Python", "SQL"],
    minimum_professional_experience_years=1.0,
    minimum_internship_experience_years=0.0,
    internship_required=False,
)

candidate = Candidate(
    name="Test Candidate",
    skills=["Python", "SQL"],
    professional_experience_years=2.0,
    internship_experience_years=0.0,
)

skill_result = MatchResult(
    matched_skills=["Python", "SQL"],
    missing_skills=[],
    skill_match_percentage=100.0,
)

experience_result = ExperienceMatchResult(
    professional_experience_met=True,
    internship_experience_met=None,
)


def test_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:

    def fake_match_skills(
        candidate: Candidate,
        requirements: JobRequirements,
    ) -> MatchResult:
        return skill_result

    monkeypatch.setattr(engine, "match_skills", fake_match_skills)

    def fake_match_experience(
        candidate: Candidate,
        requirements: JobRequirements,
    ) -> ExperienceMatchResult:
        return experience_result

    monkeypatch.setattr(engine, "match_experience", fake_match_experience)

    def fake_check_eligibility(
        requirements: JobRequirements,
        skill_match_result: MatchResult,
        experience_match_result: ExperienceMatchResult,
    ) -> bool:
        return True

    monkeypatch.setattr(engine, "check_eligibility", fake_check_eligibility)

    def fake_extract_candidate(resume_text: str) -> Candidate:
        return candidate

    monkeypatch.setattr(engine, "extract_candidate", fake_extract_candidate)
    result = engine.analyze_resume("Sample resume text", requirements)

    assert isinstance(result, AnalysisResult)
    assert result.candidate == candidate
    assert result.skill_match == skill_result
    assert result.experience_match == experience_result
    assert result.is_eligible is True


def test_empty_resume_text_raises_value_error() -> None:
    with pytest.raises(ValueError, match="No extractable text found."):
        engine.analyze_resume("", requirements)


def test_whitespace_resume_text_raises_value_error() -> None:
    with pytest.raises(ValueError, match="No extractable text found."):
        engine.analyze_resume("   \n\t", requirements)


def test_extraction_failure_stops_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    def fake_extract_candidate(resume_text: str) -> Candidate:
        raise RuntimeError("AI extraction failed")

    def unexpected_call(*args: object, **kwargs: object) -> None:
        pytest.fail("Pipeline should stop after extraction failure.")

    monkeypatch.setattr(engine, "extract_candidate", fake_extract_candidate)
    monkeypatch.setattr(engine, "match_skills", unexpected_call)
    monkeypatch.setattr(engine, "match_experience", unexpected_call)
    monkeypatch.setattr(engine, "check_eligibility", unexpected_call)

    with pytest.raises(RuntimeError, match="AI extraction failed"):
        engine.analyze_resume("Sample resume text", requirements)
