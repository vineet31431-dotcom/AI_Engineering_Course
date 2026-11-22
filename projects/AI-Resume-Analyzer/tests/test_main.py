from pathlib import Path
from typing import NoReturn
from unittest.mock import MagicMock, patch

import httpx
import pytest
from groq import (
    APIConnectionError,
    APITimeoutError,
    PermissionDeniedError,
    RateLimitError,
)

import main as app
from models import (
    AnalysisResult,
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

    def fake_analyze_resume(
        resume_text: str,
        requirements: JobRequirements,
    ) -> AnalysisResult:
        calls.append("analyze_resume")

        assert resume_text == "Extracted resume text"

        return AnalysisResult(
            candidate=candidate,
            skill_match=skill_result,
            experience_match=experience_result,
            is_eligible=True,
        )

    def fake_print_report(
        analysis_result: AnalysisResult,
        hr: JobRequirements,
    ) -> None:
        calls.append("print_analysis_report")

        assert analysis_result.candidate == candidate
        assert analysis_result.skill_match == skill_result
        assert analysis_result.experience_match == experience_result
        assert analysis_result.is_eligible is True

        assert hr.job_role == "Python_developer"
        assert hr.required_skills == ["Python", "FastAPI", "SQL", "Git"]

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "analyze_resume", fake_analyze_resume)
    monkeypatch.setattr(app, "print_analysis_report", fake_print_report)

    app.main()

    assert calls == [
        "extract_resume",
        "analyze_resume",
        "print_analysis_report",
    ]


def test_empty_resume_text_stops_pipeline(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_extract_resume(_file_path: Path) -> str:
        return "   "

    def unexpected_call(*args: object, **kwargs: object) -> NoReturn:
        pytest.fail("A later pipeline step should not be called.")

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "analyze_resume", unexpected_call)
    monkeypatch.setattr(app, "print_analysis_report", unexpected_call)

    exit_code = app.main()
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "No extractable text" in captured.out


def test_resume_parser_error_stops_pipeline(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_extract_resume(file_path: Path) -> NoReturn:
        raise ValueError("Invalid PDF file")

    def unexpected_call(*args: object, **kwargs: object) -> NoReturn:
        pytest.fail("AI extraction should not run after parser failure.")

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "analyze_resume", unexpected_call)

    exit_code = app.main()
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "Invalid PDF file" in captured.out


def test_ai_extraction_error_stops_matching(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_extract_resume(_file_path: Path) -> str:
        return "Valid resume text"

    def fake_analyze_resume(
        resume_text: str,
        requirements: JobRequirements,
    ) -> NoReturn:
        raise ValueError("AI extraction failed")

    def unexpected_call(*args: object, **kwargs: object) -> NoReturn:
        pytest.fail("Report should not run after AI extraction failure.")

    monkeypatch.setattr(app, "extract_resume", fake_extract_resume)
    monkeypatch.setattr(app, "analyze_resume", fake_analyze_resume)
    monkeypatch.setattr(app, "print_analysis_report", unexpected_call)

    exit_code = app.main()
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "AI extraction failed" in captured.out


def test_report_displays_internship_as_not_required(
    capsys: pytest.CaptureFixture[str],
) -> None:
    hr = JobRequirements(
        job_role="Python Developer",
        required_skills=["Python", "SQL"],
        minimum_professional_experience_years=1.0,
        minimum_internship_experience_years=1.0,
        internship_required=False,
    )

    analysis_result = make_analysis_result(is_eligible=True)

    app.print_analysis_report(analysis_result, hr)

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

    analysis_result = make_analysis_result(
        experience_result=experience_result,
        is_eligible=False,
    )

    app.print_analysis_report(analysis_result, hr)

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

    analysis_result = make_analysis_result(
        skill_result=empty_skill_result,
        is_eligible=False,
    )

    app.print_analysis_report(analysis_result, hr)

    output = capsys.readouterr().out

    assert "Matched Skills: None" in output
    assert "Missing Skills: None" in output
    assert "Skill Match: 0.00%" in output
    assert "Eligibility: NOT ELIGIBLE" in output


def test_main_handles_api_timeout(capsys: pytest.CaptureFixture[str]):
    with patch(
        "analysis_engine.extract_candidate",
        side_effect=APITimeoutError(request=MagicMock()),
    ):
        exit_code = app.main()

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "taking longer than expected" in captured.out


def test_main_handles_api_connection_error(capsys: pytest.CaptureFixture[str]):
    with patch(
        "analysis_engine.extract_candidate",
        side_effect=APIConnectionError(request=MagicMock()),
    ):
        exit_code = app.main()

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "couldn't connect to our resume analysis service" in captured.out


def test_main_handles_rate_limit_error(capsys: pytest.CaptureFixture[str]):
    response = httpx.Response(
        429,
        request=httpx.Request("POST", "https://api.groq.com"),
    )

    with patch(
        "analysis_engine.extract_candidate",
        side_effect=RateLimitError(
            message="Rate limit exceeded", response=response, body=None
        ),
    ):
        exit_code = app.main()

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "busy" in captured.out.lower()


def test_main_handles_permission_error(capsys: pytest.CaptureFixture[str]):
    response = httpx.Response(
        403,
        request=httpx.Request("POST", "https://api.groq.com"),
    )

    with patch(
        "analysis_engine.extract_candidate",
        side_effect=PermissionDeniedError(
            message="Permission denied", response=response, body=None
        ),
    ):
        exit_code = app.main()

        captured = capsys.readouterr()

        assert exit_code == 1
        assert "try again" in captured.out.lower()


def test_main_handles_unexpected_error(capsys: pytest.CaptureFixture[str]):
    with patch(
        "analysis_engine.extract_candidate",
        side_effect=RuntimeError("Internal unexpected error"),
    ):
        exit_code = app.main()

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "Internal unexpected error" not in captured.out
    assert "try again" in captured.out.lower()


def make_analysis_result(
    candidate: Candidate | None = None,
    skill_result: MatchResult | None = None,
    experience_result: ExperienceMatchResult | None = None,
    is_eligible: bool = False,
) -> AnalysisResult:
    return AnalysisResult(
        candidate=candidate if candidate is not None else make_candidate(),
        skill_match=skill_result if skill_result is not None else make_skill_result(),
        experience_match=(
            experience_result
            if experience_result is not None
            else make_experience_result()
        ),
        is_eligible=is_eligible,
    )
