from models import ExperienceMatchResult, JobRequirements, MatchResult


def check_eligibility(
    job: JobRequirements,
    skill_match_result: MatchResult,
    experience_match_result: ExperienceMatchResult,
) -> bool:

    skill_condition = skill_match_result.skill_match_percentage >= 70

    professional_experience_condition = (
        experience_match_result.professional_experience_met is True
    )

    internship_not_required = not job.internship_required

    internship_experience_condition = (
        experience_match_result.internship_experience_met is True
        or internship_not_required
    )

    is_eligible = (
        skill_condition
        and professional_experience_condition
        and (internship_experience_condition)
    )

    return is_eligible
