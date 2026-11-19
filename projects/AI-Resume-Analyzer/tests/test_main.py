from pathlib import Path
from typing import NoReturn

import pytest

import main as app
from models import (
    Candidate,
    ExperienceMatchResult,
    JobRequirements,
    MatchResult,
)


def make_candidate() -> Candidate:
    return Candidate(
        name="John Doe",
        email="john@example.com",
        skills=["Python", "SQL"],
        professional_experience_years=2.0,
        internship_experience_years=1.0,
        experience_summary="Python developer with internship experience.",
    )


def make_skill_result() -> MatchResult:
    return MatchResult(
        matched_skills=["Python", "SQL"],
        missing_skills=["FastAPI", "Git"],
        skill_match_percentage=50.0,
    )


def make_experience_result() -> ExperienceMatchResult:
    return ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=True,
    )


def test_main_runs_complete_pipeline_in_correct_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    candidate = make_candidate()
    skill_result = make_skill_result()
    experience_result = make_experience_result()

    def fake_extract_resume(file_path: Path) -> str:
        calls.append("extract_resume")
        return "Extracted resume text"

    def fake_extract_candidate(resume_text: str) -> Candidate:
        calls.append("extract_candidate")
        assert resume_text == "Extracted resume text"
        return candidate

    def fake_match_skills(candidate_arg: Candidate, hr: JobRequirements) -> MatchResult:
        calls.append("match_skills")
        assert candidate_arg is candidate
        return skill_result

    def fake_match_experience(
        candidate_arg: Candidate, hr: JobRequirements
    ) -> ExperienceMatchResult:
        calls.append("match_experience")
        assert candidate_arg is candidate
        return experience_result

    def fake_check_eligibility(
        hr: JobRequirements,
        skill_result_arg: MatchResult,
        experience_result_arg: ExperienceMatchResult,
    ) -> bool:
        calls.append("check_eligibility")
        assert skill_result_arg is skill_result
        assert experience_result_arg is experience_result
        return True

    def fake_print_report(
        candidate: Candidate,
        hr: JobRequirements,
        skill_match_result: MatchResult,
        experience_match_result: ExperienceMatchResult,
        is_eligible: bool,
    ) -> None:
        calls.append("print_analysis_report")

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "extract_candidate", fake_extract_candidate)
    monkeypatch.setattr(app, "match_skills", fake_match_skills)
    monkeypatch.setattr(app, "match_experience", fake_match_experience)
    monkeypatch.setattr(app, "check_eligibility", fake_check_eligibility)
    monkeypatch.setattr(app, "print_analysis_report", fake_print_report)

    app.main()

    assert calls == [
        "extract_resume",
        "extract_candidate",
        "match_skills",
        "match_experience",
        "check_eligibility",
        "print_analysis_report",
    ]


def test_empty_resume_text_stops_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_extract_resume(_file_path: Path) -> str:
        return "   "

    def unexpected_call(*args: object, **kwargs: object) -> NoReturn:
        pytest.fail("A later pipeline step should not be called.")

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "extract_candidate", unexpected_call)
    monkeypatch.setattr(app, "match_skills", unexpected_call)
    monkeypatch.setattr(app, "match_experience", unexpected_call)
    monkeypatch.setattr(app, "check_eligibility", unexpected_call)
    monkeypatch.setattr(app, "print_analysis_report", unexpected_call)

    with pytest.raises(ValueError, match="No extractable text"):
        app.main()


def test_resume_parser_error_stops_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_extract_resume(file_path: Path) -> NoReturn:
        raise ValueError("Invalid PDF file")

    def unexpected_call(*args: object, **kwargs: object) -> NoReturn:
        pytest.fail("AI extraction should not run after parser failure.")

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "extract_candidate", unexpected_call)

    with pytest.raises(ValueError, match="Invalid PDF file"):
        app.main()


def test_ai_extraction_error_stops_matching(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_extract_resume(_file_path: Path) -> str:
        return "Valid resume text"

    def fake_extract_candidate(resume_text: str) -> NoReturn:
        raise ValueError("AI extraction failed")

    def unexpected_call(*args: object, **kwargs: object) -> NoReturn:
        pytest.fail("Matching should not run after AI extraction failure.")

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "extract_candidate", fake_extract_candidate)
    monkeypatch.setattr(app, "match_skills", unexpected_call)
    monkeypatch.setattr(app, "match_experience", unexpected_call)
    monkeypatch.setattr(app, "check_eligibility", unexpected_call)
    monkeypatch.setattr(app, "print_analysis_report", unexpected_call)

    with pytest.raises(ValueError, match="AI extraction failed"):
        app.main()


def test_report_displays_internship_as_not_required(
    capsys: pytest.CaptureFixture[str],
) -> None:
    candidate = make_candidate()

    hr = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1.0,
        minimum_internship_experience_years=1.0,
        internship_required=False,
    )

    app.print_analysis_report(
        candidate,
        hr,
        make_skill_result(),
        make_experience_result(),
        True,
    )

    output = capsys.readouterr().out

    assert "Candidate: John Doe" in output
    assert "Job Role: Python Developer" in output
    assert "Matched Skills: Python, SQL" in output
    assert "Missing Skills: FastAPI, Git" in output
    assert "Internship Experience: Not Required" in output
    assert "Eligibility: ELIGIBLE" in output


@pytest.mark.parametrize(
    ("internship_status", "expected_output"),
    [
        (True, "Internship Experience: met"),
        (False, "Internship Experience: not met"),
        (None, "Internship Experience status: Unknown"),
    ],
)
def test_report_displays_required_internship_status(
    internship_status: bool | None,
    expected_output: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    hr = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python"],
        minimum_professional_experience_years=1.0,
        minimum_internship_experience_years=1.0,
        internship_required=True,
    )

    experience_result = ExperienceMatchResult(
        professional_experience_met=True,
        internship_experience_met=internship_status,
    )

    app.print_analysis_report(
        make_candidate(),
        hr,
        make_skill_result(),
        experience_result,
        False,
    )

    output = capsys.readouterr().out

    assert expected_output in output
    assert "Eligibility: NOT ELIGIBLE" in output


def test_report_displays_none_when_no_skills_match(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hr = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python"],
        minimum_professional_experience_years=1.0,
        minimum_internship_experience_years=1.0,
        internship_required=False,
    )

    empty_skill_result = MatchResult(
        matched_skills=[],
        missing_skills=[],
        skill_match_percentage=0.0,
    )

    app.print_analysis_report(
        make_candidate(),
        hr,
        empty_skill_result,
        make_experience_result(),
        False,
    )

    output = capsys.readouterr().out

    assert "Matched Skills: None" in output
    assert "Missing Skills: None" in output
    assert "Skill Match: 0.00%" in output
    assert "Eligibility: NOT ELIGIBLE" in output
