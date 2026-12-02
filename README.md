# doctor-recommendation-system
# CareRoute: Predictive Doctor Recommendation and Appointment Triage

A data-driven web application that predicts likely conditions from patient symptoms, assesses how urgent the case is, and recommends the right specialists with appointment slots matched to that urgency.

Built as the final project for my Master's in Information Systems, with a focus on **data analysis, machine learning, and visualization**.

> **Disclaimer:** CareRoute is a student project for decision support only. It is not a medical device and does not provide medical advice.

**Live demo:** https://careroute-lrxj.onrender.com (the free server may take up to a minute to wake up on the first visit)

![Home page](docs/screenshots/home.png)

---

## What it does

1. **Patients enter symptoms** through a searchable dropdown (at least three)
2. **A Random Forest model** predicts the three most likely conditions with confidence scores
3. **Triage rules** assign an urgency level (Emergency, Urgent, or Routine), with the reasons shown
4. **Doctors are recommended** from the right specialty, ranked by a score combining ratings, experience, and availability
5. **Patients book a slot** within a time window that matches their urgency
6. **Doctors get notified** by email and see new bookings on their dashboard, with urgent cases first
7. **Admins monitor demand** through an analytics dashboard

| Results and urgency | Doctor recommendations |
|---|---|
| ![Results](docs/screenshots/results.png) | ![Doctors](docs/screenshots/doctors.png) |

| Doctor dashboard | Analytics dashboard |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Analytics](docs/screenshots/analytics.png) |

---

## Key findings

The most valuable parts of this project were the problems found along the way, and how each one changed the design.

### 1. 94% of the dataset was duplicate rows
The original dataset had 4,920 rows, but only **304 were unique**. Training on the duplicates would have placed identical rows in both the training and test sets (**data leakage**), producing a misleading near-perfect score. All duplicates were removed before modeling.

### 2. Perfect accuracy was a warning sign, not a success
After removing duplicates, Random Forest and Logistic Regression still reached 100% cross-validated accuracy. Investigation showed the dataset is synthetic: each disease has a fixed symptom template, so the task is unrealistically easy. To measure realistic performance, I built a **robustness test** that hides most of each test patient's symptoms:

| Symptoms reported | Top-1 accuracy | Top-3 accuracy |
|---|---|---|
| 2 | 58% | 74% |
| 3 | 70% | **83%** |
| 5 | 88% | **97%** |

This shaped two design decisions: patients must enter **at least three symptoms**, and the app shows the **top three conditions** rather than a single guess.

### 3. The dataset's severity scores ranked a common cold above a heart attack
Summing the provided symptom severity weights produced a score with a **0.97 correlation** to the number of symptoms. It measured how many symptoms a disease lists, not how dangerous it is. Common Cold scored highest, while Heart Attack and Brain Hemorrhage scored among the lowest. The triage system was redesigned around disease-level urgency and red-flag symptoms instead.

### 4. The first triage rules over-triaged
Early tests sent a headache case to the emergency room because a brain hemorrhage appeared in the predictions at only 12% confidence. The fix: the model alone needs **at least 40% confidence** to trigger an Emergency, while red-flag symptoms (such as slurred speech) still escalate immediately.

### 5. The analytics pipeline recovers known patterns
The synthetic appointment data was generated with simple, documented demand assumptions (busier mornings and Mondays, higher demand for general physicians, more bookings for better-rated doctors). The dashboard correctly recovered them, including a **0.68 correlation** between doctor rating and schedule fullness, which validates the analysis pipeline before it would be trusted on real data.

---

## How it works

```mermaid
flowchart LR
    A[Patient symptoms] --> B[Random Forest model]
    B --> C[Top 3 conditions]
    A --> D[Red-flag symptom rules]
    C --> E[Triage]
    D --> E
    E -->|Emergency| F[Call 911 message, no booking]
    E -->|Urgent or Routine| G[Specialty mapping]
    G --> H[Doctor ranking]
    H --> I[Slots within urgency window]
    I --> J[Booking]
    J --> K[Email notifications]
    J --> L[Doctor dashboard]
    J --> M[Analytics dashboard]
```

### Triage logic
- **Red-flag symptoms** (e.g. slurred speech, one-sided weakness, chest pain with breathlessness) trigger Emergency or Urgent directly, as a safety net
- **Model predictions:** the most urgent condition among the top three (with at least 10% confidence) sets the level, so an uncertain model errs on the side of caution
- **Low confidence:** when the top prediction is below 40%, the app hides disease names (to avoid alarming patients) and refers them to a general physician

| Level | Booking window |
|---|---|
| Emergency | No booking; directed to emergency care |
| Urgent | Next 2 working days |
| Routine | Next 2 weeks |

### Doctor ranking
Each doctor gets a 0 to 100 match score:

| Component | Weight |
|---|---|
| Reputation (Bayesian-adjusted rating) | 60% |
| Experience (capped at 30 years) | 20% |
| Availability within the urgency window | 20% |

The **Bayesian average** starts every doctor with 50 "average" reviews, so a doctor with a single 5-star review can't outrank one with hundreds of consistently high reviews.

### Security and privacy considerations
- Passwords are stored as **hashes**, never in plain text
- Login errors don't reveal whether the email or password was wrong
- Doctors can only see their own appointments
- Booking confirmations are read from the session, not the URL, so users can't view others' bookings by changing a number
- The database rejects double bookings of the same slot
- **Notification emails contain no symptoms or conditions**, since email isn't a secure channel for health information
- Secrets live in an untracked `.env` file

---

## Tech stack

| Area | Tools |
|---|---|
| Data analysis | Python, pandas, NumPy, Jupyter |
| Machine learning | scikit-learn (Random Forest, Logistic Regression, Naive Bayes, Decision Tree) |
| Visualization | Matplotlib, Seaborn, Chart.js |
| Web application | Flask, Jinja templates, HTML, CSS, JavaScript, Tom Select |
| Database | SQLite with Flask-SQLAlchemy |
| Synthetic data | Faker |
| Version control | Git and GitHub |

---

## Project structure

```
doctor-recommendation-system/
├── app/
│   ├── app.py              # Flask routes: patients, booking, doctors, demo
│   ├── admin.py            # Admin blueprint: login and analytics
│   ├── models.py           # Database tables: Doctor, Slot, Appointment
│   ├── seed.py             # Synthetic doctors, slots, and appointments
│   ├── notifications.py    # Email notifications (console or SMTP)
│   ├── templates/          # HTML pages
│   └── static/             # CSS
├── src/
│   ├── triage.py           # Urgency rules
│   ├── specialties.py      # Disease to specialty mapping
│   ├── recommender.py      # Doctor ranking
│   └── analytics.py        # Dashboard calculations
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_features_and_eda.ipynb
│   ├── 03_model_training.ipynb
│   └── 04_triage_testing.ipynb
├── data/                   # Raw and cleaned datasets
├── models/                 # Trained model
└── docs/figures/           # Charts from the notebooks
```

---

## Getting started

**Requirements:** Python 3.10 or newer, and Git.

```bash
# 1. Clone the repository
git clone https://github.com/SaryuKummitha/doctor-recommendation-system.git
cd doctor-recommendation-system

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your settings file
copy .env.example .env         # Windows
# cp .env.example .env         # macOS / Linux

# 5. Build the database with synthetic data
flask --app app/app.py seed-db

# 6. Run the app
python app/app.py
```

Then open **http://127.0.0.1:5000**.

### Demo accounts
Set `DEMO_MODE=1` and an `ADMIN_PASSWORD` in `.env`, then restart the app.

- **Doctors:** the **Demo logins** page lists every doctor. All demo doctors use the password `doctor123`
- **Admin:** use the `ADMIN_PASSWORD` you set in `.env`

Emails print to the terminal by default (`EMAIL_MODE=console`). To send real emails, set `EMAIL_MODE=smtp` and fill in the SMTP settings in `.env`.

---

## Limitations

- **Synthetic medical data:** the Kaggle dataset uses fixed symptom templates per disease, so model accuracy is far higher than would be possible on real patient data
- **Small sample:** only 5 to 10 unique cases per disease after removing duplicates
- **Urgency rules** were set using general clinical knowledge for this prototype; a real system would need review by medical professionals
- **Synthetic appointments:** analytics patterns reflect the assumptions used to generate the data
- **Not deployed or HIPAA compliant:** this is a local prototype

## Future improvements

- Train on real, de-identified clinical data with clinician-validated labels
- Let patients describe symptoms in their own words using natural language processing
- Patient accounts with appointment history and cancellations
- Calendar invites attached to confirmation emails
- Deploy with a production server and database

---

## Data source

Disease Symptom Prediction dataset by Pranay Patil, available on [Kaggle](https://www.kaggle.com/datasets/itachi9604/disease-symptom-description-dataset).

## Author

**Saryu Kummitha**
Master's in Information Systems
[LinkedIn](https://www.linkedin.com/in/saryu-kummitha-89a664214/) · [GitHub](https://github.com/SaryuKummitha)