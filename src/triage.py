"""Severity triage rules for the doctor recommendation system.

Decision support only, not medical advice.
"""

# Higher number = more urgent
LEVELS = {"Routine": 1, "Urgent": 2, "Emergency": 3}

# Booking window for each level
BOOKING_WINDOW = {
    "Emergency": "Seek emergency care immediately (call 911)",
    "Urgent": "Appointment within 1-2 days",
    "Routine": "Appointment within 2 weeks",
}

DISEASE_URGENCY = {
    # Emergency
    "Heart attack": "Emergency",
    "Paralysis (brain hemorrhage)": "Emergency",
    # Urgent
    "Pneumonia": "Urgent", "Dengue": "Urgent", "Malaria": "Urgent",
    "Typhoid": "Urgent", "Tuberculosis": "Urgent",
    "Hepatitis A": "Urgent", "Hepatitis B": "Urgent", "Hepatitis C": "Urgent",
    "Hepatitis D": "Urgent", "Hepatitis E": "Urgent",
    "Alcoholic hepatitis": "Urgent", "Jaundice": "Urgent",
    "Chronic cholestasis": "Urgent", "Hypoglycemia": "Urgent",
    "Bronchial Asthma": "Urgent", "Drug Reaction": "Urgent",
    "Urinary tract infection": "Urgent", "Gastroenteritis": "Urgent",
    "Chicken pox": "Urgent", "AIDS": "Urgent", "Hypertension": "Urgent",
    # Routine
    "Acne": "Routine", "Fungal infection": "Routine", "Allergy": "Routine",
    "Psoriasis": "Routine", "Impetigo": "Routine", "Common Cold": "Routine",
    "Migraine": "Routine", "Cervical spondylosis": "Routine",
    "Arthritis": "Routine", "Osteoarthritis": "Routine",
    "Varicose veins": "Routine", "Hemorrhoids (piles)": "Routine",
    "GERD": "Routine", "Peptic ulcer disease": "Routine",
    "Diabetes": "Routine", "Hyperthyroidism": "Routine",
    "Hypothyroidism": "Routine", "Paroxysmal Positional Vertigo": "Routine",
}

# Any one of these means Emergency
EMERGENCY_FLAGS = {
    "weakness_of_one_body_side", "altered_sensorium", "slurred_speech",
    "coma", "stomach_bleeding", "blood_in_sputum", "acute_liver_failure",
}

# Any one of these means at least Urgent
URGENT_FLAGS = {
    "chest_pain", "breathlessness", "high_fever", "bloody_stool",
    "fast_heart_rate", "yellowing_of_eyes",
}


def level_from_symptoms(symptoms):
    """Return the level suggested by red-flag symptoms, and the reasons."""
    symptoms = set(symptoms)
    reasons = []

    hits = symptoms & EMERGENCY_FLAGS
    if hits:
        reasons.append(f"Emergency symptom(s): {', '.join(sorted(hits))}")
        return "Emergency", reasons

    # Chest pain together with breathlessness or sweating is an emergency combination
    if "chest_pain" in symptoms and symptoms & {"breathlessness", "sweating"}:
        reasons.append("Chest pain combined with breathlessness or sweating")
        return "Emergency", reasons

    hits = symptoms & URGENT_FLAGS
    if hits:
        reasons.append(f"Urgent symptom(s): {', '.join(sorted(hits))}")
        return "Urgent", reasons

    return "Routine", reasons


# The model alone needs at least this much confidence to trigger Emergency
EMERGENCY_MIN_PROB = 40.0


def level_from_predictions(predictions, min_prob=10.0):
    """Use the most urgent disease among predictions with at least min_prob %."""
    level, reasons = "Routine", []
    for disease, prob in predictions:
        if prob < min_prob:
            continue
        d_level = DISEASE_URGENCY.get(disease, "Urgent")  # unknown disease: be cautious
        # A weak guess of an emergency condition is treated as Urgent, not Emergency
        if d_level == "Emergency" and prob < EMERGENCY_MIN_PROB:
            d_level = "Urgent"
        if LEVELS[d_level] > LEVELS[level]:
            level = d_level
            reasons = [f"Possible {disease} ({prob}%)"]
    return level, reasons


def triage(symptoms, predictions):
    """Combine both signals. The final level is the more urgent of the two."""
    s_level, s_reasons = level_from_symptoms(symptoms)
    p_level, p_reasons = level_from_predictions(predictions)

    final = s_level if LEVELS[s_level] >= LEVELS[p_level] else p_level
    return {
        "level": final,
        "booking_window": BOOKING_WINDOW[final],
        "reasons": s_reasons + p_reasons,
    }