"""Ranks doctors with a weighted score of reputation, experience, and availability."""

PRIOR_REVIEWS = 50   # every doctor starts with 50 "average" reviews


def bayesian_rating(rating, reviews, overall_mean, prior=PRIOR_REVIEWS):
    """Pull ratings with few reviews toward the overall average."""
    return (reviews * rating + prior * overall_mean) / (reviews + prior)


def rank_doctors(doctors, overall_mean):
    """Add a 0-100 'score' to each doctor dict and return them best first.

    Each dict needs: rating, review_count, experience_years, free_slots.
    """
    if not doctors:
        return []
    max_slots = max(d["free_slots"] for d in doctors) or 1

    for d in doctors:
        reputation = (bayesian_rating(d["rating"], d["review_count"], overall_mean) - 1) / 4  # 1-5 -> 0-1
        experience = min(d["experience_years"], 30) / 30
        availability = d["free_slots"] / max_slots
        d["score"] = round(100 * (0.6 * reputation + 0.2 * experience + 0.2 * availability), 1)

    return sorted(doctors, key=lambda d: d["score"], reverse=True)