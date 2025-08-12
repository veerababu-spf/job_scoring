import streamlit as st
from pydantic import BaseModel
from typing import List
import requests
import re
import pandas as pd
import json
from rapidfuzz import fuzz  # NLP fuzzy matching

# ======================
# Config
# ======================
st.set_page_config(page_title="Job Scoring App", layout="wide")

JOBS_API_URL = "https://ava-devpython.spfprojects.in/jobs/"
PROFILE_API_BASE = "https://ava-devpython.spfprojects.in/UserProfile/"

USER_IDS = [
    # "a59aeed0-605b-4e3c-8756-849693c502d3",
    # "40d20b47-6605-44bc-abe6-cafa8725bf6f",
    # "b7a5c72c-e610-40db-8659-ae0c868cc222",
    # "c8b5c72c-e610-40db-8659-ae0c868cc333",
    "d6f5c72c-e610-40db-8659-ae0c868cc605"
]

HEADERS = {
    "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJiZWhhbDkzOTIzQGNvZGVyZGlyLmNvbSIsInVzZXJfaWQiOiJkNmY1YzcyYy1lNjEwLTQwZGItODY1OS1hZTBjODY4Y2M2MDUiLCJleHAiOjQ5MDYzNDkyMTQsImlzX2FkbWluIjpmYWxzZX0.y2uH_XEfUsr5UPk7gcUbdZnaDdeW_B9ff34cARiBBCo"
    # "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhdmEtYWRtaW5AZ21haWwuY29tIiwiYWRtaW5faWQiOiIwYzNlY2Q5MS0xMjMzLTQxZjktOTRkNi0xYmM0NTBlYWYwMmMiLCJleHAiOjE3NTUwODA5NjMsImlzX2FkbWluIjp0cnVlfQ.B9OJhLbV6kfTXDLdzmmCQbNHfuXhJ9uQplzrg0i-VwI"
}

# ======================
# Models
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
# Weights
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
# Helpers
# ======================
def parse_skills(text: str) -> List[str]:
    skills_pattern = r"\b(SQL|Python|JavaScript|ReactJS?|React|Angular|TypeScript|HTML|CSS|Bootstrap|Django|Flask|FastAPI|AWS|Azure|GCP|RESTful APIs?|PostgreSQL|Oracle|PL/SQL|Shell Scripting|PHP|Laravel|Vue\.js|Docker|Jenkins|Redis|MongoDB|Git|OOP|Figma|UI/UX)\b"
    skills = re.findall(skills_pattern, text, re.IGNORECASE)
    return list(dict.fromkeys(s.strip() for s in skills))

def load_candidate_profile(user_id: str):
    try:
        r = requests.get(f"{PROFILE_API_BASE}{user_id}", headers=HEADERS, timeout=10)
        r.raise_for_status()
        data = r.json()

        # Extract skills
        skills = set()
        if data.get("bio", {}).get("bio"):
            skills.update(parse_skills(data["bio"]["bio"]))
        for cert in data.get("certifications", []):
            skills.update(parse_skills(cert.get("name", "")))
        for exp in data.get("experiences", []):
            for sub in exp.get("sub", []):
                skills.update(parse_skills(sub.get("description", "")))
                skills.update(parse_skills(sub.get("title", "")))

        profile = {
            "name": data.get("bio", {}).get("name", ""),
            "skills": list(skills) if skills else ["Python", "UI/UX"],
            "desired_role": data.get("bio", {}).get("designation", ""),
            "industry": "Information Technology",
            "activeness_score": 80,
            "location_preference": "Bangalore",
            "education": data.get("educations", [{}])[0].get("degree", ""),
            "has_referrals": False,
            "expected_salary": 900000
        }
        return profile
    except Exception as e:
        st.error(f"Error fetching profile for {user_id}: {e}")
        return None

def load_jobs():
    try:
        r = requests.get(JOBS_API_URL, headers=HEADERS, timeout=10)
        r.raise_for_status()
        jobs_data = r.json()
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

def score_job(job: Job, profile: dict):
    scores = {}
    matched_skills = []
    for skill in profile["skills"]:
        for req in job.required_skills:
            if fuzz.token_set_ratio(skill, req) >= 80:
                matched_skills.append(skill)
                break
    total_skills = max(len(job.required_skills), 1)
    scores["skills_match"] = (len(matched_skills) / total_skills) * 100
    scores["job_role"] = 100 if fuzz.token_set_ratio(profile["desired_role"], job.job_title) >= 60 else 0
    scores["industry_match"] = 100 if fuzz.token_set_ratio(profile["industry"], job.industry) >= 60 else 0
    scores["activeness"] = profile["activeness_score"]
    scores["location"] = 100 if fuzz.token_set_ratio(profile["location_preference"], job.location) >= 60 else 0
    scores["education"] = 100 if fuzz.token_set_ratio(profile["education"], job.education) >= 60 else 0
    scores["referrals"] = 100 if profile["has_referrals"] else 0
    try:
        salary_low, salary_high = [int(s.strip().replace(",", "")) for s in job.salary_range.split("-")]
        scores["salary"] = 100 if salary_low <= profile["expected_salary"] <= salary_high else 0
    except:
        scores["salary"] = 0
    scores["total_score"] = sum((scores[k] * weights[k] / 100) for k in weights)
    scores["matched_skills"] = ", ".join(matched_skills)
    return scores

# ======================
# UI
# ======================
st.title("Job Scoring App (Multi-User, NLP Enhanced)")

if st.button("Fetch & Score Jobs for 5 Users"):
    jobs = load_jobs()
    if not jobs:
        st.warning("No jobs found.")
    else:
        all_results_json = []
        for uid in USER_IDS:
            profile = load_candidate_profile(uid)
            if not profile:
                continue
            results = []
            for job in jobs:
                scores = score_job(job, profile)
                results.append({
                    "Job ID": job.id,
                    "Job Title": job.job_title,
                    "Company": job.company_name,
                    "Total Score": round(scores["total_score"], 2),
                    "Skills Match (%)": round(scores["skills_match"], 2),
                    "Matched Skills": scores["matched_skills"],
                    "Activeness": scores["activeness"],
                    "Education": scores["education"],
                    "Referrals": scores["referrals"],
                    "Industry Match": scores["industry_match"],
                    "Job Role": scores["job_role"],
                    "Location": scores["location"],
                    "Salary": scores["salary"],
                })
            df = pd.DataFrame(results).sort_values(by="Total Score", ascending=False).head(5)
            st.subheader(f"Top 5 Jobs for {profile['name']}")
            st.dataframe(df, use_container_width=True)
            all_results_json.append({
                "user_id": uid,
                "name": profile["name"],
                "top_jobs": df.to_dict(orient="records")
            })
        st.subheader("Final JSON Response for All Users")
        st.json(all_results_json)
