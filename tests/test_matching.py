"""Matching behaviour against the real JDs in fixtures/positions.json plus a few
non-IT jobs. Run: python -m pytest tests -q"""
import json
import re
from pathlib import Path

import pytest

from core.scoring import compute_match, job_key_skills
from core.skills import canonical_skill, find_skills, title_family

REAL = json.loads((Path(__file__).parent / "fixtures/positions.json").read_text())


def job(title, skills, level="Mid", yoe=None, location="Kolkata", **jd):
    return {"id": title, "title": title, "level": level, "years_of_experience": yoe, "location": location,
            "jd": {"skills": skills, **jd}}


OTHER = [
    job("Mechanical Design Engineer", ["Proficiency in AutoCAD and SolidWorks.", "Knowledge of GD&T and manufacturing processes.", "Strong communication skills."], "Junior"),
    job("Civil Site Engineer", ["AutoCAD", "STAAD Pro", "Quantity surveying", "Site supervision"], "Junior"),
    job("Chemical Process Engineer", ["Experience with Aspen HYSYS or Aspen Plus", "Understanding of HAZOP and process safety", "Mass transfer fundamentals"], "Junior"),
    job("Accountant", ["Tally ERP", "GST and TDS filing", "Advanced Excel", "Bookkeeping"], "Junior"),
    job("HR Recruiter", ["Talent acquisition", "Sourcing candidates", "Excellent communication"], "Junior"),
    job("Digital Marketing Executive", ["SEO", "Google Ads", "Social media marketing"], "Junior"),
    job("Android Developer", ["Kotlin", "Jetpack Compose", "REST APIs", "Git"], "Junior"),
    job("QA Engineer", ["Selenium", "Manual testing", "Java or Python"], "Junior"),
    job("Beekeeper", ["Hive inspection", "Honey extraction"], "Junior"),
]
ALL = REAL + OTHER


def person(skills, years=0, **kw):
    return {"skills": skills, "total_experience_years": years, "location": "Kolkata, India", **kw}


def feed(p, jobs=ALL):
    hits = [(m["match_percent"], re.sub(r"\s+", " ", j["title"]), m) for j in jobs
            for m in [compute_match(p, None, j, None)] if m["eligible"]]
    return [t for _, t, _ in sorted(hits, key=lambda h: -h[0])]


JAVA_STUDENT = person(["Java", "HTML", "CSS", "JavaScript", "Spring Boot", "AWS", "Render", "Vercel", "Git",
                       "GitHub", "Swagger", "IntelliJ IDEA", "VS Code", "React"], 4)
FOUNDER = person(["Java", "Kotlin", "Python", "JavaScript", "C", "SQL", "Bash", "Spring Boot", "Hibernate",
                  "Apache Kafka", "Microservices", "RESTful APIs", "React", "HTML5", "CSS3", "PostgreSQL",
                  "MongoDB", "Redis", "AWS", "Docker", "Kubernetes", "Terraform", "Jenkins", "Linux", "Git"], 2,
                 current_role="Founder and CTO", work_experience=[{"title": "Software Development Engineer Intern"}])
RIYA = person(["React", "TypeScript", "Next.js", "Tailwind CSS", "JavaScript", "Redux"], 5,
              headline="Frontend Engineer • React & TypeScript", current_role="Frontend Engineer")
ARJUN = person(["Python", "FastAPI", "MongoDB", "Docker", "AWS", "REST APIs"], 3, current_role="Backend Developer")

NON_TECH = {"Mid Mechanical Engineer", "Senior Product Manager", "Mid Project Manager", *(j["title"] for j in OTHER)}


def test_java_developer_gets_java_jobs_first():
    f = feed(JAVA_STUDENT)
    assert set(f[:2]) == {"Mid Java Developer", "Junior Full Stack Java Developer"}, f
    assert {"Junior Backend Engineer", "Junior Software Engineer", "Mid Backend Engineer"} <= set(f)


def test_java_is_not_javascript_and_not_python():
    f = feed(JAVA_STUDENT)
    assert "Backend Engineer (Python)" not in f
    assert "Mid Java Developer" not in feed(RIYA)
    assert find_skills("JavaScript only") == ("JavaScript",)


@pytest.mark.parametrize("p", [JAVA_STUDENT, FOUNDER, RIYA, ARJUN])
def test_developers_never_see_other_professions(p):
    allowed = {"Android Developer", "QA Engineer"} if p is FOUNDER else set()
    assert not (set(feed(p)) & NON_TECH) - allowed


def test_single_letter_skill_does_not_match_everything():
    assert not set(feed(person(["C"], 2))) & NON_TECH
    assert not feed(person(["R"], 0), [j for j in ALL if title_family(j["title"]) in ("project", "product")])


def test_frontend_developer():
    f = feed(RIYA)
    assert f[0] == "Senior Frontend Engineer"
    assert not any(re.search("Backend|Data|DevOps|Devops|App", t) for t in f), f


def test_python_backend_developer():
    f = feed(ARJUN)
    assert f[0] == "Backend Engineer (Python)"
    assert not any(re.search("Frontend|Data|Java", t) for t in f), f


@pytest.mark.parametrize("skills, title", [
    (["AutoCAD", "SolidWorks", "ANSYS"], "Mechanical Design Engineer"),
    (["AutoCAD", "SolidWorks", "Python", "MATLAB"], "Mechanical Design Engineer"),
    (["STAAD Pro", "AutoCAD", "Revit"], "Civil Site Engineer"),
    (["Aspen HYSYS", "HAZOP", "Process Simulation"], "Chemical Process Engineer"),
    (["Tally", "GST", "MS Excel"], "Accountant"),
    (["Recruitment", "Payroll"], "HR Recruiter"),
    (["SEO", "Google Ads"], "Digital Marketing Executive"),
])
def test_other_professions_see_only_their_field(skills, title):
    f = feed(person(skills, 1))
    assert title in f
    assert not set(f) - {title, "Mechanical Design Engineer", "Mid Mechanical Engineer", "Civil Site Engineer"}, f


def test_declared_mechanical_engineer_with_python_sees_no_software():
    p = person(["Python", "SolidWorks", "AutoCAD"], 1, headline="Mechanical Engineer")
    assert feed(p) == ["Mechanical Design Engineer"]


def test_no_match_means_empty_not_padded():
    assert feed(person(["Nursing", "Patient care"], 3)) == []
    assert feed(person([], 0)) == []


def test_fresher_never_sees_senior_or_manager_roles():
    f = feed(person(["Java", "Spring Boot", "MySQL", "HTML", "CSS"], 0))
    assert "Junior Full Stack Java Developer" in f
    assert not any(re.search("Senior|Manager", t) for t in f), f


def test_data_roles():
    f = feed(person(["Python", "Pandas", "Machine Learning", "SQL", "Tableau"], 3))
    assert re.search("data scientist", f[0], re.I), f
    assert not any(re.search("Frontend|Java|Backend", t) for t in f), f
    assert "Data Analyst" in feed(person(["SQL", "Excel", "Power BI"], 0))


def test_devops():
    f = feed(person(["Linux", "Docker", "Kubernetes", "Jenkins", "Git", "Ansible"], 1))
    assert f and all("devops" in t.lower() for t in f), f


def test_android_needs_mobile_skills():
    assert "Android Developer" in feed(person(["Android", "Kotlin", "Git"], 1))
    assert "Android Developer" not in feed(JAVA_STUDENT)
    assert "Junior App Developer" not in feed(JAVA_STUDENT)


def test_skill_outside_the_vocabulary_still_matches():
    assert feed(person(["honey extraction"], 1)) == ["Beekeeper"]


def test_spelling_variants():
    for a, b in [("reactjs", "React"), ("SPRINGBOOT", "Spring Boot"), ("c", "C"), ("node js", "Node.js"),
                 ("k8s", "Kubernetes"), ("html5", "HTML"), ("golang", "Go")]:
        assert canonical_skill(a) == (b,)
    assert find_skills("willing to go above and express ideas; excel at rest") == ()


def test_key_skills_are_short_names_not_sentences():
    for j in REAL:
        ks = job_key_skills(j)
        assert ks, j["title"]
        assert all(len(k.split()) <= 4 for k in ks), ks


def test_better_profile_never_loses_a_job():
    base = person(["Java", "Spring Boot", "MySQL"], 2)
    more = person(["Java", "Spring Boot", "MySQL", "Docker", "Git", "React", "Python"], 2)
    assert set(feed(base)) <= set(feed(more))


def test_location_wording_and_city_match():
    def reason(seeker_loc, job_loc):
        m = compute_match({**JAVA_STUDENT, "location": seeker_loc}, None, job("Java Developer", ["Java"], location=job_loc), None)
        return m["breakdown"]["location"]
    assert reason("Haldia, India", "Bengaluru, India")["score"] < 100
    assert reason("Bangalore", "Bengaluru, India")["score"] == 100
    assert reason("Haldia", "Any")["reason"] == "No fixed location"
    assert reason("Haldia", "Remote (India)")["reason"] == "Remote role"


@pytest.mark.parametrize("word, text, hit", [
    ("java", "JavaScript and React", False), ("java", "Java 11+ (core)", True), ("front", "Senior Frontend Engineer", True),
    ("c", "CSS and C++", False), ("c++", "Java, Python, or C++.", True), ("react", "React.js", True),
])
def test_board_search(word, text, hit):
    pytest.importorskip("motor")
    from routers.jobs_public import _word_pattern
    assert bool(re.search(_word_pattern(word), text, re.I)) == hit


@pytest.mark.parametrize("skills, years, shown", [
    (["CATIA", "GD&T", "Manufacturing"], 4, True), (["AutoCAD", "SolidWorks", "ANSYS"], 3, True),
    (["Creo", "ANSYS"], 5, True), (["SolidWorks", "ANSYS"], 0, False), (["STAAD Pro", "Revit"], 4, False),
])
def test_mechanical_job_accepts_equivalent_tools(skills, years, shown):
    assert ("Mid Mechanical Engineer" in feed(person(skills, years))) == shown


def test_equivalent_only_when_the_jd_says_so():
    strict, loose = job("React Developer", ["React"]), job("Frontend Developer", ["React or similar", "HTML"])
    angular = person(["Angular"], 3)
    assert feed(angular, [strict, loose]) == ["Frontend Developer"]
