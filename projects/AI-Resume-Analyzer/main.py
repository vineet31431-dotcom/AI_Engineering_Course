from pathlib import Path

from groq import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    PermissionDeniedError,
    RateLimitError,
)

from ai_extractor import ConfigurationError
from analysis_engine import analyze_resume
from models import (
    AnalysisResult,
    JobRequirements,
)
from resume_parser import ResumeExtractionError, extract_resume


def handle_api_error(error_type: str) -> str:
    messages = {
        "configuration": (
            "We're couldn't process your request right now. Please try again later."
        ),
        "authentication": (
            "Our resume analysis service is temporarily unavailable. "
            "Please try again later."
        ),
        "permission": (
            "We're experiencing a problem with our resume analysis service. "
            "Please try again later."
        ),
        "rate_limit": (
            "Our resume analysis service is currently busy. "
            "Please wait a few minutes and try again."
        ),
        "connection": (
            "We couldn't connect to our resume analysis service. "
            "Please check your internet connection and try again."
        ),
        "timeout": (
            "Resume analysis is taking longer than expected. Please try again."
        ),
        "general": (
            "Something went wrong while analyzing your resume. Please try again later."
        ),
    }

    return messages[error_type]


# Experience check
def format_experience_status(label: str, status: bool | None) -> str:
    if status is True:
        return f"{label}: met"
    if status is False:
        return f"{label}: not met"
    return f"{label} status: Unknown"


def print_analysis_report(
    analysis_result: AnalysisResult,
    hr: JobRequirements,
) -> None:
    candidate = analysis_result.candidate
    skill_match = analysis_result.skill_match
    experience_match = analysis_result.experience_match

    print("=" * 40)
    print("          AI RESUME ANALYZER")
    print("=" * 40)

    print(f"Candidate: {candidate.name or 'Unknown'}")
    print(f"Job Role: {hr.job_role}")

    print("-" * 10 + " SKILL MATCHING " + "-" * 10)

    matched_skills = (
        ", ".join(skill_match.matched_skills) if skill_match.matched_skills else "None"
    )
    print(f"Matched Skills: {matched_skills}")

    missing_skills = (
        ", ".join(skill_match.missing_skills) if skill_match.missing_skills else "None"
    )
    print(f"Missing Skills: {missing_skills}")

    print(f"Skill Match: {skill_match.skill_match_percentage:.2f}%")

    print("-" * 10 + " EXPERIENCE CHECK " + "-" * 10)

    print(f"Professional Experience: {candidate.professional_experience_years} years")
    print(f"Required: {hr.minimum_professional_experience_years} years")

    print(
        format_experience_status(
            "Professional Experience",
            experience_match.professional_experience_met,
        )
    )

    print(f"Internship Experience: {candidate.internship_experience_years} years")
    print(f"Required: {hr.minimum_internship_experience_years} years")

    if not hr.internship_required:
        print("Internship Experience: Not Required")
    else:
        print(
            format_experience_status(
                "Internship Experience",
                experience_match.internship_experience_met,
            )
        )

    print("-" * 10 + " FINAL RESULT " + "-" * 10)
    print(
        f"Eligibility: {'ELIGIBLE' if analysis_result.is_eligible else 'NOT ELIGIBLE'}"
    )


def main() -> int:
    # Job requirements
    hr = JobRequirements(
        job_role="Python_developer",
        required_skills=["Python", "FastAPI", "SQL", "Git"],
        minimum_professional_experience_years=1.0,
        minimum_internship_experience_years=1.0,
        internship_required=True,
        # allow_internship_substitution=False
    )

    # resume file path
    file_path = Path(
        r"C:\Users\Vineet\Ai_Engineering_course\projects\AI-Resume-Analyzer\samples\dummy_resume.docx"
    )

    try:
        # Extract resume text
        resume_text = extract_resume(file_path)

        # Checks whether text was extracted
        if not resume_text.strip():
            raise ValueError("No extractable text found in the resume.")

        analysis_result = analyze_resume(resume_text, hr)

        print_analysis_report(analysis_result, hr)

        return 0

    except FileNotFoundError:
        print(f"\n[Error] Resume file not found: {file_path}")
        print("Please check the file path and try again.")
        return 1

    except ResumeExtractionError as e:
        # Catches all your custom PDF/DOCX validation errors

        # (size, encryption, empty text, etc.)

        print(f"\n[Resume Error] {e}")
        return 1

    except APITimeoutError:
        print(f"\n[Error]: {handle_api_error('timeout')}")
        return 1
    except AuthenticationError:
        print(f"\n[Error]: {handle_api_error('authentication')}")
        return 1
    except APIConnectionError:
        print(f"\n[Error]: {handle_api_error('connection')}")
        return 1
    except RateLimitError:
        print(f"\n[Error]: {handle_api_error('rate_limit')}")
        return 1
    except PermissionDeniedError:
        print(f"\n[Error]: {handle_api_error('permission')}")
        return 1
    except ConfigurationError:
        print(f"\n[Error]: {handle_api_error('configuration')}")
        return 1

    except ValueError as e:
        # Catches unsupported file formats (e.g., .txt, .jpg)
        print(f"\n[Invalid Input] {e}")
        return 1

    except Exception:
        print(f"\n[Error]: {handle_api_error('general')}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
