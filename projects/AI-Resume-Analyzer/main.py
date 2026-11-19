from pathlib import Path

from ai_extractor import extract_candidate
from eligibility import check_eligibility
from matcher import match_experience, match_skills
from models import (
    Candidate,
    ExperienceMatchResult,
    JobRequirements,
    MatchResult,
)
from resume_parser import extract_resume


# Experience check
def format_experience_status(label: str, status: bool | None) -> str:
    if status is True:
        return f"{label}: met"
    if status is False:
        return f"{label}: not met"
    return f"{label} status: Unknown"


def print_analysis_report(
    candidate: Candidate,
    hr: JobRequirements,
    skill_match_result: MatchResult,
    experience_match_result: ExperienceMatchResult,
    is_eligible: bool,
) -> None:
    print("=" * 40)
    print("          AI RESUME ANALYZER")
    print("=" * 40)

    print(f"Candidate: {candidate.name}")
    print(f"Job Role: {hr.job_role}")

    print("-" * 10 + " SKILL MATCHING " + "-" * 10)

    matched_skills = (
        ", ".join(skill_match_result.matched_skills)
        if skill_match_result.matched_skills
        else "None"
    )
    print(f"Matched Skills: {matched_skills}")

    missing_skills = (
        ", ".join(skill_match_result.missing_skills)
        if skill_match_result.missing_skills
        else "None"
    )
    print(f"Missing Skills: {missing_skills}")
    print(f"Skill Match: {skill_match_result.skill_match_percentage:.2f}%")

    print("-" * 10 + " EXPERIENCE CHECK " + "-" * 10)

    print(f"Professional Experience: {candidate.professional_experience_years} years")
    print(f"Required: {hr.minimum_professional_experience_years} years")

    print(
        format_experience_status(
            "Professional Experience",
            experience_match_result.professional_experience_met,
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
                experience_match_result.internship_experience_met,
            )
        )

    print("-" * 10 + " FINAL RESULT " + "-" * 10)
    print(f"Eligibility: {'ELIGIBLE' if is_eligible else 'NOT ELIGIBLE'}")


def main() -> None:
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
        r"C:\Users\Vineet\Ai_Engineering_course\projects\AI-Resume-Analyzer\samples\dummy_resume.txt"
    )

    # Extract resume text
    resume_text = extract_resume(file_path)

    # Checks whether text was extracted
    if not resume_text.strip():
        raise ValueError("No extractable text found in the resume.")

    # Extract candidate information using Groq
    candidate = extract_candidate(resume_text)

    # Match candidate skills with job requirements
    skill_match_result = match_skills(candidate, hr)

    # Match candidate experience with job requirements
    experience_match_result = match_experience(candidate, hr)

    is_eligible = check_eligibility(hr, skill_match_result, experience_match_result)

    print_analysis_report(
        candidate, hr, skill_match_result, experience_match_result, is_eligible
    )


if __name__ == "__main__":
    main()
