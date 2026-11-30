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