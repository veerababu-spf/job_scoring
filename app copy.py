import streamlit as st
from pydantic import BaseModel
from typing import List
import requests
import re
import pandas as pd
import json

# Pydantic model
class Job(BaseModel):
    id: str
    job_title: str
    company_name: str
    location: str
    required_skills: List[str]

# Streamlit page configuration
st.set_page_config(page_title="Job Scoring App", layout="wide")

# API endpoint and headers
API_URL = "https://ava-devpython.spfprojects.in/jobs/"
HEADERS = {
    "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJuaWhhcmlrYS5jaGludGhhQHNwZWN0cmFmb3JjZS5jb20iLCJ1c2VyX2lkIjoiNmRmYjE3M2ItNDAzMS00NjcxLWFhNmYtZmQwNWJkZTRmNzM4IiwiZXhwIjo0OTAzMzE1MzY4LCJpc19hZG1pbiI6ZmFsc2V9.GMbMC2QP6vKMlhwL-OGq4DmdVIW5PKeTIljmadC7Xog"
}

# Load jobs from API
def load_jobs() -> List[Job]:
    try:
        response = requests.get(API_URL, headers=HEADERS, timeout=10)
        response.raise_for_status()
        jobs_data = response.json()

        # Handle different response formats
        if isinstance(jobs_data, str):
            try:
                jobs_data = json.loads(jobs_data)
            except json.JSONDecodeError:
                st.error("API returned a string that is not valid JSON.")
                return []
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
                    required_skills=parse_skills(job.get("job_qualifications", ""))
                ))
            except KeyError as e:
                st.warning(f"Skipping job due to missing key: {e}")
                continue
        return jobs
    except requests.RequestException as e:
        st.error(f"Failed to fetch jobs from API: {str(e)}")
        return []

# Parse skills from job_qualifications string
def parse_skills(qualifications: str) -> List[str]:
    skills_pattern = r"\b(SQL|Python|JavaScript|ReactJS?|React|Angular|TypeScript|HTML|CSS|Bootstrap|Django|Flask|FastAPI|AWS|Azure|GCP|RESTful APIs?|PostgreSQL|Oracle|PL/SQL|Shell Scripting|PHP|Laravel|Vue\.js|Docker|Jenkins|Redis|MongoDB|Git|OOP)\b"
    skills = re.findall(skills_pattern, qualifications, re.IGNORECASE)
    return list(dict.fromkeys(skills))

# Calculate hotness score based on skill match
def calculate_hotness_score(candidate_skills: List[str], job: Job) -> float:
    matched_skills = len(set(candidate_skills) & set(job.required_skills))
    total_skills = max(len(job.required_skills), 1)
    return (matched_skills / total_skills) * 100

# Generate summary for scoreCriteria
def generate_summary(job: Job, candidate_skills: List[str]) -> str:
    matched_skills = list(set(candidate_skills) & set(job.required_skills))
    matched_count = len(matched_skills)
    total_skills = len(job.required_skills)
    return (
        f"{job.job_title} at {job.company_name} in {job.location}. "
        f"You match {matched_count} out of {total_skills} required skills "
        f"({', '.join(matched_skills) if matched_skills else 'none'})."
    )

# Candidate skills (hardcoded)
CANDIDATE_SKILLS = ["ReactJS", "HTML", "CSS", "Bootstrap", "Angular", "JavaScript", "TypeScript"]

# Streamlit UI
st.title("Job Scoring App")
st.markdown("Click below to fetch and score jobs based on your skills.")

if st.button("Fetch Job Scores"):
    with st.spinner("Fetching jobs..."):
        jobs = load_jobs()
        if not jobs:
            st.warning("No jobs fetched. Check API availability or response format.")
        else:
            results = []
            for job in jobs:
                hotness_score = calculate_hotness_score(CANDIDATE_SKILLS, job)
                score_criteria = generate_summary(job, CANDIDATE_SKILLS)
                results.append({
                    "Job ID": job.id,
                    "Hotness Score": round(hotness_score, 2),
                    "Score Criteria": score_criteria
                })

            # Display table
            st.subheader("Job Scores - Table View")
            df = pd.DataFrame(results)
            st.dataframe(df, use_container_width=True)

            # Display card view
            st.subheader("Job Scores - Card View")
            for job_result in results:
                with st.container():
                    col1, col2 = st.columns([1, 4])
                    with col1:
                        st.metric(label="Score", value=f"{job_result['Hotness Score']}%")
                    with col2:
                        st.markdown(f"**{job_result['Score Criteria']}**")
                    st.markdown("---")
