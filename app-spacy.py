import streamlit as st
from pydantic import BaseModel
from typing import List
import requests
import re
import pandas as pd
import json
import spacy

# Load NLP model once
nlp = spacy.load("en_core_web_sm")

# ------------------ Data Model ------------------
class Job(BaseModel):
    id: str
    job_title: str
    company_name: str
    location: str
    job_description: str
    required_skills: List[str]

# ------------------ Config ------------------
st.set_page_config(page_title="Job Scoring App", layout="wide")

API_URL = "https://ava-devpython.spfprojects.in/jobs/"
HEADERS = {
    "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJuaWhhcmlrYS5jaGludGhhQHNwZWN0cmFmb3JjZS5jb20iLCJ1c2VyX2lkIjoiNmRmYjE3M2ItNDAzMS00NjcxLWFhNmYtZmQwNWJkZTRmNzM4IiwiZXhwIjo0OTAzMzE1MzY4LCJpc19hZG1pbiI6ZmFsc2V9.GMbMC2QP6vKMlhwL-OGq4DmdVIW5PKeTIljmadC7Xog"
}

# ------------------ Skills List ------------------
skills_list = [
    "SQL", "Python", "JavaScript", "ReactJS", "React", "Angular", "TypeScript",
    "HTML", "CSS", "Bootstrap", "Django", "Flask", "FastAPI", "AWS", "Azure",
    "GCP", "RESTful API", "PostgreSQL", "Oracle", "PL/SQL", "Shell Scripting",
    "PHP", "Laravel", "Vue.js", "Docker", "Jenkins", "Redis", "MongoDB", "Git", "OOP"
]
skills_pattern = r"\b(" + "|".join(re.escape(skill) for skill in skills_list) + r")\b"

# ------------------ Helpers ------------------
def parse_skills(text: str) -> List[str]:
    skills = re.findall(skills_pattern, text, re.IGNORECASE)
    return list(dict.fromkeys(skills))

def extract_keywords(text, top_n=10):
    doc = nlp(text)
    keywords = [token.text for token in doc if token.is_alpha and not token.is_stop]
    return list(dict.fromkeys(keywords))[:top_n]

def calculate_hotness_score(candidate_skills, job: Job, profile_summary: str) -> float:
    # 1. Try regex skill matching
    matched_skills = list(set(candidate_skills) & set(job.required_skills))
    if matched_skills:
        return (len(matched_skills) / max(len(job.required_skills), 1)) * 100

    # 2. NLP fallback (profile summary + job description)
    user_keywords = extract_keywords(profile_summary)
    job_keywords = extract_keywords(job.job_description)
    overlap = set(user_keywords) & set(job_keywords)
    if overlap:
        return (len(overlap) / max(len(user_keywords), 1)) * 100

    # 3. No match at all → base score
    return 10

def generate_summary(job: Job, candidate_skills: List[str], profile_summary: str) -> str:
    matched_skills = list(set(candidate_skills) & set(job.required_skills))
    if matched_skills:
        return (
            f"{job.job_title} at {job.company_name} in {job.location}. "
            f"You match {len(matched_skills)} out of {len(job.required_skills)} skills "
            f"({', '.join(matched_skills)})."
        )
    # If no direct skill match, mention keyword match
    user_keywords = extract_keywords(profile_summary)
    job_keywords = extract_keywords(job.job_description)
    overlap = set(user_keywords) & set(job_keywords)
    if overlap:
        return (
            f"{job.job_title} at {job.company_name} in {job.location}. "
            f"No direct skill match, but profile keywords match {len(overlap)} "
            f"terms: {', '.join(overlap)}."
        )
    return f"{job.job_title} at {job.company_name} in {job.location}. No relevant matches found."

# ------------------ API Loader ------------------
def load_jobs() -> List[Job]:
    try:
        response = requests.get(API_URL, headers=HEADERS, timeout=10)
        response.raise_for_status()
        jobs_data = response.json()

        if isinstance(jobs_data, str):
            jobs_data = json.loads(jobs_data)
        elif isinstance(jobs_data, dict):
            jobs_data = jobs_data.get("data", jobs_data.get("jobs", []))
        elif not isinstance(jobs_data, list):
            st.error(f"Unexpected API response format: {type(jobs_data)}")
            return []

        jobs = []
        for job in jobs_data:
            try:
                jobs.append(Job(
                    id=str(job["id"]),
                    job_title=job["job_title"],
                    company_name=job["company_name"],
                    location=job["location"],
                    job_description=job.get("job_description", ""),
                    required_skills=parse_skills(job.get("job_qualifications", ""))
                ))
            except KeyError as e:
                st.warning(f"Skipping job due to missing key: {e}")
        return jobs
    except requests.RequestException as e:
        st.error(f"Failed to fetch jobs: {str(e)}")
        return []

# ------------------ Candidate Info ------------------
PROFILE_SUMMARY = """
Full-stack web developer with experience in ReactJS, TypeScript, Node.js, and cloud platforms.
Skilled in building scalable applications, REST APIs, and working with modern CI/CD tools like Docker and Jenkins.
"""

CANDIDATE_SKILLS = ["ReactJS", "HTML", "CSS", "Bootstrap", "Angular", "JavaScript", "TypeScript", "Python", "Django", "Docker", "Jenkins"]

# ------------------ UI ------------------
st.title("Job Scoring App")
st.markdown("Click below to fetch and score jobs based on your skills & profile.")

if st.button("Fetch Job Scores"):
    with st.spinner("Fetching jobs..."):
        jobs = load_jobs()
        if not jobs:
            st.warning("No jobs fetched.")
        else:
            results = []
            for job in jobs:
                hotness_score = calculate_hotness_score(CANDIDATE_SKILLS, job, PROFILE_SUMMARY)
                score_criteria = generate_summary(job, CANDIDATE_SKILLS, PROFILE_SUMMARY)
                results.append({
                    "Job ID": job.id,
                    "Hotness Score": round(hotness_score, 2),
                    "Score Criteria": score_criteria
                })
                
            # Card view
            st.subheader("Job Scores - Card View")
            for job_result in results:
                with st.container():
                    col1, col2 = st.columns([1, 4])
                    with col1:
                        st.metric(label="Score", value=f"{job_result['Hotness Score']}%")
                    with col2:
                        st.markdown(f"**{job_result['Score Criteria']}**")
                    st.markdown("---")
                    
            # Table view
            st.subheader("Job Scores - Table View")
            df = pd.DataFrame(results)
            st.dataframe(df, use_container_width=True)
