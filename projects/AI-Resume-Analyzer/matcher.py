from models import Candidate, ExperienceMatchResult, JobRequirements, MatchResult


def match_skills(candidate: Candidate, job: JobRequirements) -> MatchResult:
    candidate_skills_set = {skill.strip().casefold() for skill in candidate.skills}

    # Remove duplicate required skills while preversing their original names.
    unique_required_skills: dict[str, str] = {}
    for skill in job.required_skills:
        normalized_skill = skill.strip().casefold()
        unique_required_skills.setdefault(normalized_skill, skill)

    matched_skills = [
        skill
        for normalized_skill, skill in unique_required_skills.items()
        if normalized_skill in candidate_skills_set
    ]

    missing_skills = [
        skill
        for normalized_skill, skill in unique_required_skills.items()
        if normalized_skill not in candidate_skills_set
    ]

    if unique_required_skills:
        skill_match_percentage = len(matched_skills) / len(unique_required_skills) * 100

    else:
        skill_match_percentage = 0

    return MatchResult(
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        skill_match_percentage=skill_match_percentage,
    )


def match_experience(
    candidate: Candidate, job: JobRequirements
) -> ExperienceMatchResult:

    if candidate.professional_experience_years is None:
        prof_experience_met = None

    else:
        prof_experience_met = (
            candidate.professional_experience_years
            >= job.minimum_professional_experience_years
        )

    if candidate.internship_experience_years is None:
        intern_experience_met = None

    else:
        intern_experience_met = (
            candidate.internship_experience_years
            >= job.minimum_internship_experience_years
        )

    return ExperienceMatchResult(
        professional_experience_met=prof_experience_met,
        internship_experience_met=intern_experience_met,
    )
