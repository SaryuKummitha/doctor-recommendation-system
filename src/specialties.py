"""Maps each predicted disease to the specialist who usually treats it."""

DISEASE_SPECIALTY = {
    # Cardiology
    "Heart attack": "Cardiologist",
    "Hypertension": "Cardiologist",
    # Neurology
    "Paralysis (brain hemorrhage)": "Neurologist",
    "Migraine": "Neurologist",
    "Paroxysmal Positional Vertigo": "Neurologist",
    # Dermatology
    "Acne": "Dermatologist",
    "Fungal infection": "Dermatologist",
    "Psoriasis": "Dermatologist",
    "Impetigo": "Dermatologist",
    "Drug Reaction": "Dermatologist",
    # Gastroenterology (digestive system and liver)
    "GERD": "Gastroenterologist",
    "Peptic ulcer disease": "Gastroenterologist",
    "Gastroenteritis": "Gastroenterologist",
    "Chronic cholestasis": "Gastroenterologist",
    "Jaundice": "Gastroenterologist",
    "Hepatitis A": "Gastroenterologist",
    "Hepatitis B": "Gastroenterologist",
    "Hepatitis C": "Gastroenterologist",
    "Hepatitis D": "Gastroenterologist",
    "Hepatitis E": "Gastroenterologist",
    "Alcoholic hepatitis": "Gastroenterologist",
    # Pulmonology (lungs)
    "Bronchial Asthma": "Pulmonologist",
    "Pneumonia": "Pulmonologist",
    "Tuberculosis": "Pulmonologist",
    # Endocrinology (hormones)
    "Diabetes": "Endocrinologist",
    "Hypothyroidism": "Endocrinologist",
    "Hyperthyroidism": "Endocrinologist",
    "Hypoglycemia": "Endocrinologist",
    # Orthopedics (bones and joints)
    "Arthritis": "Orthopedist",
    "Osteoarthritis": "Orthopedist",
    "Cervical spondylosis": "Orthopedist",
    # Infectious disease
    "Malaria": "Infectious Disease Specialist",
    "Dengue": "Infectious Disease Specialist",
    "Typhoid": "Infectious Disease Specialist",
    "AIDS": "Infectious Disease Specialist",
    "Chicken pox": "Infectious Disease Specialist",
    # Others
    "Urinary tract infection": "Urologist",
    "Varicose veins": "General Surgeon",
    "Hemorrhoids (piles)": "General Surgeon",
    "Common Cold": "General Physician",
    "Allergy": "General Physician",
}

ALL_SPECIALTIES = sorted(set(DISEASE_SPECIALTY.values()))


def get_specialty(disease, low_confidence=False):
    """When the model isn't confident, a general physician is the safest first stop."""
    if low_confidence:
        return "General Physician"
    return DISEASE_SPECIALTY.get(disease, "General Physician")
# Icon outlines for each specialty (SVG path data, drawn on a 24x24 grid)
SPECIALTY_ICONS = {
    "General Physician": "M6 3v6a4 4 0 0 0 8 0V3M10 13v3a5 5 0 0 0 10 0v-2M20 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
    "Dermatologist": "M12 3c3 4 6 7 6 11a6 6 0 0 1-12 0c0-4 3-7 6-11z",
    "Cardiologist": "M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8z",
    "Neurologist": "M9 3a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 3 3 3 3 0 0 0 3-3V6a3 3 0 0 0-3-3zM15 3a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-3 3 3 3 0 0 1-3-3",
    "Gastroenterologist": "M8 3v4a4 4 0 0 0 4 4h2a5 5 0 0 1 0 10h-3a6 6 0 0 1-6-6v-1",
    "Pulmonologist": "M12 3v8M12 11c-2 0-4 1-4 1V8c0-2-3-2-4 1s-1 7 0 9 4 2 5 0 1-3 1-5M12 11c2 0 4 1 4 1V8c0-2 3-2 4 1s1 7 0 9-4 2-5 0-1-3-1-5",
    "Endocrinologist": "M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7.5 15h9",
    "Orthopedist": "M17 5a2 2 0 1 1 2 2L7 19a2 2 0 1 1-2-2 2 2 0 1 1 2-2L17 5z",
    "Infectious Disease Specialist": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v4M12 18v4M2 12h4M18 12h4M5 5l3 3M16 16l3 3M5 19l3-3M16 8l3-3",
    "Urologist": "M9 4C6 4 4 7 4 11s2 9 6 9c2 0 3-2 3-4s-2-3-2-5 2-3 2-5-2-2-4-2zM15 4c3 0 5 3 5 7s-2 9-5 9",
    "General Surgeon": "M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12",
}