import streamlit as st
from pydantic import BaseModel
from typing import List
import requests
import re
import pandas as pd
import json

# ======================
# Pydantic Model
# ======================
class Job(BaseModel):
    id: str
    job_title: str
    company_name: str
    location: str
    required_skills: List[str]
    industry: str
    education: str
    salary_range: str

# ======================
# Streamlit Config
# ======================
st.set_page_config(page_title="Job Scoring App", layout="wide")

API_URL = "https://ava-devpython.spfprojects.in/jobs/"
HEADERS = {
    "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJuaWhhcmlrYS5jaGludGhhQHNwZWN0cmFmb3JjZS5jb20iLCJ1c2VyX2lkIjoiNmRmYjE3M2ItNDAzMS00NjcxLWFhNmYtZmQwNWJkZTRmNzM4IiwiZXhwIjo0OTAzMzE1MzY4LCJpc19hZG1pbiI6ZmFsc2V9.GMbMC2QP6vKMlhwL-OGq4DmdVIW5PKeTIljmadC7Xog"
}

# ======================
# Sample Candidate Profile
# ======================
candidate_profile = {
    "skills": ["ReactJS", "HTML", "CSS", "Bootstrap", "Angular", "JavaScript", "TypeScript", "Python", "Django", "AWS"],
    "desired_role": "Frontend Developer",
    "industry": "Information Technology",
    "activeness_score": 80,  # percentage (clicks, saves, applies)
    "location_preference": "Bangalore",
    "education": "B.Tech",
    "has_referrals": True,
    "expected_salary": 900000  # in INR
}

# ======================
# Weights from the table
# ======================
weights = {
    "skills_match": 10,
    "job_role": 7.5,
    "industry_match": 10,
    "activeness": 15,
    "location": 1,
    "education": 5,
    "referrals": 2.5,
    "salary": 1
}

# ======================
# Fetch Jobs from API
# ======================
def load_jobs() -> List[Job]:
    try:
        response = requests.get(API_URL, headers=HEADERS, timeout=10)
        response.raise_for_status()
        jobs_data = response.json()

        if isinstance(jobs_data, str):
            jobs_data = json.loads(jobs_data)
        elif isinstance(jobs_data, dict):
            jobs_data = jobs_data.get("data", jobs_data.get("jobs", []))

        jobs = []
        for job in jobs_data:
            jobs.append(Job(
                id=str(job.get("id", "")),
                job_title=job.get("job_title", ""),
                company_name=job.get("company_name", ""),
                location=job.get("location", ""),
                required_skills=parse_skills(job.get("job_qualifications", "")),
                industry=job.get("industry", "Information Technology"),
                education=job.get("education", "B.Tech"),
                salary_range=job.get("salary_range", "800000-1000000")
            ))
        return jobs
    except Exception as e:
        st.error(f"Error fetching jobs: {e}")
        return []

# ======================
# Parse Skills
# ======================
def parse_skills(qualifications: str) -> List[str]:
    skills_pattern = r"\b(SQL|Python|JavaScript|ReactJS?|React|Angular|TypeScript|HTML|CSS|Bootstrap|Django|Flask|FastAPI|AWS|Azure|GCP|RESTful APIs?|PostgreSQL|Oracle|PL/SQL|Shell Scripting|PHP|Laravel|Vue\.js|Docker|Jenkins|Redis|MongoDB|Git|OOP)\b"
    skills = re.findall(skills_pattern, qualifications, re.IGNORECASE)
    return list(dict.fromkeys(skills))

# ======================
# Score Calculations
# ======================
def score_job(job: Job, profile: dict) -> dict:
    scores = {}

    # Skills Match Score
    matched_skills = len(set(profile["skills"]) & set(job.required_skills))
    total_skills = max(len(job.required_skills), 1)
    scores["skills_match"] = (matched_skills / total_skills) * 100

    # Job Role Match
    scores["job_role"] = 100 if profile["desired_role"].lower() in job.job_title.lower() else 0

    # Industry Match
    scores["industry_match"] = 100 if profile["industry"].lower() == job.industry.lower() else 0

    # Activeness
    scores["activeness"] = profile["activeness_score"]

    # Location Match
    scores["location"] = 100 if profile["location_preference"].lower() in job.location.lower() else 0

    # Education Match
    scores["education"] = 100 if profile["education"].lower() in job.education.lower() else 0

    # Referrals
    scores["referrals"] = 100 if profile["has_referrals"] else 0

    # Salary Match
    try:
        salary_low, salary_high = map(int, job.salary_range.split("-"))
        scores["salary"] = 100 if salary_low <= profile["expected_salary"] <= salary_high else 0
    except:
        scores["salary"] = 0

    # Weighted Total Score
    total_score = sum((scores[k] * weights[k] / 100) for k in weights)
    scores["total_score"] = total_score

    return scores

# ======================
# Streamlit UI
# ======================
st.title("Job Scoring App (Weighted Parameters)")
st.markdown("Scores are based on Skills, Role, Industry, Activeness, Location, Education, Referrals, and Salary.")

if st.button("Fetch & Score Jobs"):
    jobs = load_jobs()
    if not jobs:
        st.warning("No jobs found.")
    else:
        results = []
        for job in jobs:
            scores = score_job(job, candidate_profile)
            results.append({
                "Job ID": job.id,
                "Job Title": job.job_title,
                "Company": job.company_name,
                "Total Score": round(scores["total_score"], 2),
                "Skills Match": round(scores["skills_match"], 2),
                "Job Role": scores["job_role"],
                "Industry Match": scores["industry_match"],
                "Activeness": scores["activeness"],
                "Location": scores["location"],
                "Education": scores["education"],
                "Referrals": scores["referrals"],
                "Salary": scores["salary"]
            })

        # Card View
        for r in results:
            with st.container():
                col1, col2 = st.columns([1, 4])
                with col1:
                    st.metric(label="Total Score", value=f"{r['Total Score']}%")
                with col2:
                    st.markdown(f"**{r['Job Title']}** at {r['Company']}")
                    st.markdown(
                        f"Skills Match: {r['Skills Match']}%, Role: {r['Job Role']}%, "
                        f"Industry: {r['Industry Match']}%, Activeness: {r['Activeness']}%, "
                        f"Location: {r['Location']}%, Education: {r['Education']}%, "
                        f"Referrals: {r['Referrals']}%, Salary: {r['Salary']}%"
                    )
                st.markdown("---")

        # Table View
        df = pd.DataFrame(results)
        st.subheader("Job Scores Table")
        st.dataframe(df, use_container_width=True)
