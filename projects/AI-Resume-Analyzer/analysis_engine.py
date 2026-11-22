from ai_extractor import extract_candidate
from eligibility import check_eligibility
from matcher import match_experience, match_skills
from models import AnalysisResult, JobRequirements


def analyze_resume(
    resume_text: str,
    requirements: JobRequirements,
) -> AnalysisResult:

    # 1.Validate resume text
    if not resume_text.strip():
        raise ValueError("No extractable text found.")

    # 2. Extract candidate information
    candidate = extract_candidate(resume_text)

    # 3. Match skills
    skill_match_result = match_skills(candidate, requirements)

    # 4. Match experience
    experience_match_result = match_experience(candidate, requirements)
    # 5. check eligibility
    is_eligible = check_eligibility(
        requirements, skill_match_result, experience_match_result
    )

    # 6. Return AnalysisResult
    return AnalysisResult(
        candidate=candidate,
        skill_match=skill_match_result,
        experience_match=experience_match_result,
        is_eligible=is_eligible,
    )
