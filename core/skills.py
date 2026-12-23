"""
Skill and role vocabulary used by the job matcher.

Turns free text ("Hands-on with Java, Spring or similar") into canonical
skills, and job titles into role families. Pure functions, no I/O.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

# ── Skills ──────────────────────────────────────────────────────────
# "Canonical | aliases | role families it is evidence for"
_SKILL_TABLE = """
Java | java se, java ee, j2ee, core java, jdk, jvm | software
Python | python3, python 3 | software
JavaScript | js, ecmascript, es6, java script | web
TypeScript | ts | web
C++ | cpp, c plus plus | software
C# | c sharp, csharp | software
C | c language, c programming | software
Go | golang | software
Rust | | software
Ruby | | software
PHP | | software
Scala | | software
Kotlin | | software
Swift | | mobile
Objective-C | objective c | mobile
Dart | | mobile
R | r language, r programming | data_science
Perl | | software
OOP | object oriented programming, object-oriented programming, object oriented, object-oriented, oops | software
Data Structures & Algorithms | data structures, algorithms, dsa, data structures and algorithms | software
Microservices | microservice, micro services, micro-services | backend
System Design | distributed systems, software architecture | backend

Spring Boot | springboot, spring-boot | backend
Spring | spring framework, spring mvc, spring security, spring data, spring cloud, spring ai | backend
Hibernate | jpa | backend
Django | django rest framework, drf | backend
Flask | | backend
FastAPI | fast api | backend
Node.js | nodejs, node js, node | backend
Express | express.js, expressjs, express js | backend
NestJS | nest.js | backend
.NET | dotnet, .net core, asp.net, asp.net core, dot net | backend
Laravel | | backend
Ruby on Rails | rails, ror | backend
GraphQL | | backend
gRPC | | backend
REST API | rest apis, restful, restful api, restful apis, restful services, restful web services, rest, web services, api development, api design, api integration, apis | backend
Apache Kafka | kafka | backend
RabbitMQ | message queues, pub/sub | backend

SQL | relational databases, relational database, rdbms, relational, sql databases | database
PostgreSQL | postgres, psql | database
MySQL | my sql | database
Oracle | oracle db, oracle database, pl/sql | database
SQL Server | mssql, ms sql, t-sql | database
SQLite | | database
NoSQL | no sql, non-relational databases | database
MongoDB | mongo, mongo db | database
Redis | | database
Cassandra | | database
DynamoDB | dynamo db | database
Elasticsearch | elastic search | database
Firebase | firestore | database
Databases | database, database management, database management systems, dbms | database

HTML | html5 | frontend
CSS | css3 | frontend
React | react.js, reactjs, react js | frontend
Angular | angularjs, angular.js | frontend
Vue.js | vue, vuejs | frontend
Next.js | nextjs, next js | frontend
Svelte | sveltekit | frontend
Redux | redux toolkit | frontend
jQuery | | frontend
Tailwind CSS | tailwind, tailwindcss | frontend
Bootstrap | | frontend
Sass | scss | frontend
Responsive Design | responsive web design, mobile-first design, responsive | frontend
Web Performance | web performance optimization, core web vitals | frontend

Android | android sdk, android development, android studio | mobile
iOS | ios development, xcode | mobile
Flutter | | mobile
React Native | reactnative | mobile
Jetpack Compose | | mobile
SwiftUI | uikit | mobile
Mobile Development | mobile app development, mobile application development, mobile apps | mobile

Docker | containerization, containers, containerisation, docker compose | devops
Kubernetes | k8s, helm, container orchestration, orchestration platforms | devops
AWS | amazon web services, ec2, s3, aws lambda | devops
Azure | microsoft azure | devops
Google Cloud | gcp, google cloud platform, cloud run | devops
Cloud | cloud computing, cloud platforms, cloud services, cloud solutions, cloud environment | devops
Terraform | infrastructure as code, infrastructure-as-code, iac, cloudformation, pulumi | devops
Ansible | configuration management | devops
Chef | | devops
Puppet | | devops
Jenkins | | devops
CI/CD | ci cd, cicd, continuous integration, continuous delivery, continuous deployment, github actions, gitlab ci | devops
Linux | unix, linux/unix, ubuntu, linux administration | devops
Shell Scripting | bash, shell, shell script, bash scripting | devops
Prometheus | grafana, observability, opentelemetry | devops
Nginx | | devops
Networking | computer networks, tcp/ip, networking concepts, network administration | network

Machine Learning | ml, machine learning algorithms | data_science
Deep Learning | neural networks | data_science
NLP | natural language processing | data_science
Computer Vision | opencv | data_science
Generative AI | llm, llms, genai, gen ai, large language models, rag, langchain | data_science
TensorFlow | keras | data_science
PyTorch | | data_science
Scikit-learn | sklearn, scikit learn | data_science
Statistics | statistical analysis, statistical modeling, statistical modelling | data_science
Pandas | | data
NumPy | numpy | data
Data Analysis | data analytics | data_analyst
Data Visualization | data visualisation, dashboards, dashboarding | data_analyst
Power BI | powerbi | data_analyst
Tableau | | data_analyst
Looker | looker studio | data_analyst
Apache Spark | spark, pyspark | data_engineering
Hadoop | apache hive, hdfs, big data | data_engineering
Airflow | apache airflow | data_engineering
ETL | elt, data pipelines, data pipeline, etl processes | data_engineering
Data Warehousing | snowflake, redshift, bigquery, data warehouse, dbt, databricks | data_engineering

Manual Testing | functional testing, regression testing, test cases, software testing | qa
Test Automation | automation testing, selenium, cypress, playwright, appium, automated testing | qa
Unit Testing | junit, jest, pytest, mockito, unit tests | software
Penetration Testing | pentesting, ethical hacking, vulnerability assessment, burp suite | security
Cybersecurity | cyber security, information security, network security, siem | security
Embedded Systems | embedded c, firmware, rtos, microcontrollers, arduino | embedded

UI/UX Design | ui design, ux design, ui/ux, user experience design, wireframing, ui prototyping, user research | design
Figma | | design
Adobe XD | | design
Photoshop | adobe photoshop | graphic
Illustrator | adobe illustrator, coreldraw | graphic
Graphic Design | branding, typography | graphic
Video Editing | premiere pro, after effects | graphic

Product Management | product strategy, product roadmap, roadmapping, product management tools | product
A/B Testing | ab testing | product
Project Management | project planning, pmp, ms project, project management software | project
Business Analysis | requirements gathering, requirement gathering, brd | business_analyst

AutoCAD | auto cad | mechanical, civil
SolidWorks | solid works | mechanical
CATIA | | mechanical
ANSYS | finite element analysis, fea | mechanical
Creo | pro/e | mechanical
CNC | cnc machining, cnc programming, machining | mechanical
Thermodynamics | heat transfer, fluid mechanics | mechanical
HVAC | | mechanical
Manufacturing | production engineering, lean manufacturing, six sigma, gd&t | mechanical
Mechanical Design | machine design, product design engineering | mechanical
STAAD Pro | staad.pro, staad, etabs, sap2000 | civil
Revit | bim | civil
Structural Analysis | structural design, rcc design, structural engineering | civil
Surveying | quantity surveying, quantity estimation, site supervision, construction management | civil
MATLAB | simulink | electrical
PLC | plc programming, scada | electrical
Power Systems | electrical machines, switchgear, transformers | electrical
Circuit Design | pcb design, analog circuits, digital electronics | electrical
VLSI | verilog, vhdl, fpga | electrical
Chemical Process Engineering | process engineering, aspen plus, aspen hysys, hysys, process simulation, mass transfer | chemical
Analytical Chemistry | hplc, gas chromatography, chromatography, spectroscopy, titration | chemical
Process Safety | hazop, chemical safety | chemical

SEO | search engine optimization, search engine optimisation | marketing
SEM | google ads, ppc, facebook ads, paid marketing | marketing
Digital Marketing | social media marketing, content marketing, email marketing, performance marketing | marketing
Google Analytics | | marketing
Copywriting | content writing, technical writing, blog writing | content
Sales | lead generation, cold calling, b2b sales, business development, inside sales | sales
CRM | salesforce, hubspot, zoho crm | sales
Accounting | bookkeeping, general ledger, financial accounting, accounts payable, accounts receivable | finance
Tally | tally erp, tally prime | finance
Taxation | gst, income tax, tds, tax filing | finance
Auditing | internal audit, statutory audit | finance
Financial Analysis | financial modeling, financial modelling, valuation, financial reporting | finance
SAP | sap fico, sap mm, sap sd | finance
Recruitment | talent acquisition, sourcing candidates, technical recruiting | hr
HR Operations | payroll, employee engagement, hris, onboarding | hr
Customer Support | customer service, technical support, zendesk, help desk | support
Supply Chain | logistics, procurement, inventory management, warehouse management | operations
Nursing | patient care, clinical care, icu | healthcare
Pharmacy | pharmacology, pharmacovigilance | healthcare
Teaching | lesson planning, curriculum development, classroom management | education
Legal Research | contract drafting, litigation, legal drafting | legal

Git | github, gitlab, bitbucket, version control, version control systems, version control system | -
Agile | scrum, kanban, agile methodologies, sdlc, software development life cycle, software development lifecycle | -
Jira | trello, asana, confluence | -
Microsoft Excel | excel, advanced excel, ms excel | -
Microsoft Office | ms office, powerpoint, ms word | -
Postman | | -
Swagger | openapi | -
VS Code | visual studio code, intellij idea, intellij, eclipse, pycharm | -
Vercel | netlify, render, heroku | -
"""

# Everyday-word names only count when written with their proper capitals
# (or when they are a whole entry in a skills list).
_CASE_SENSITIVE = {
    "c": "C", "r": "R", "go": "Go", "rust": "Rust", "swift": "Swift", "dart": "Dart",
    "express": "Express", "spark": "Spark", "chef": "Chef", "puppet": "Puppet",
    "excel": "Excel", "rails": "Rails", "spring": "Spring",
    "node": "Node", "helm": "Helm", "creo": "Creo", "eclipse": "Eclipse",
    "flask": "Flask", "sass": "Sass", "ts": "TS", "js": "JS", "ml": "ML", "rest": "REST",
    "shell": "Shell", "icu": "ICU", "rag": "RAG", "tally": "Tally", "sem": "SEM",
    "oracle": "Oracle", "scala": "Scala", "ruby": "Ruby", "looker": "Looker", "jest": "Jest",
    "onboarding": "Onboarding", "branding": "Branding", "responsive": "Responsive",
    "networking": "Networking", "render": "Render",
}

# Knowing the left implies knowing the right.
_IMPLIES: Dict[str, List[str]] = {
    "Spring Boot": ["Spring", "Java", "REST API"], "Spring": ["Java"], "Hibernate": ["Java", "SQL"],
    "Java": ["OOP"], "C++": ["OOP"], "C#": ["OOP"],
    "Django": ["Python", "REST API"], "Flask": ["Python", "REST API"], "FastAPI": ["Python", "REST API"],
    "Node.js": ["JavaScript"], "Express": ["Node.js", "REST API"], "NestJS": ["Node.js", "TypeScript", "REST API"],
    ".NET": ["C#"], "Laravel": ["PHP"], "Ruby on Rails": ["Ruby"], "Swagger": ["REST API"], "Postman": ["REST API"],
    "TypeScript": ["JavaScript"], "React": ["JavaScript", "HTML", "CSS"], "Angular": ["TypeScript", "HTML", "CSS"],
    "Vue.js": ["JavaScript", "HTML", "CSS"], "Next.js": ["React"], "Svelte": ["JavaScript", "HTML", "CSS"],
    "Redux": ["React"], "jQuery": ["JavaScript"], "Tailwind CSS": ["CSS", "Responsive Design"],
    "Bootstrap": ["CSS", "Responsive Design"], "Sass": ["CSS"],
    "PostgreSQL": ["SQL"], "MySQL": ["SQL"], "Oracle": ["SQL"], "SQL Server": ["SQL"], "SQLite": ["SQL"],
    "SQL": ["Databases"], "NoSQL": ["Databases"], "MongoDB": ["NoSQL"], "Redis": ["NoSQL"],
    "Cassandra": ["NoSQL"], "DynamoDB": ["NoSQL"], "Firebase": ["NoSQL"],
    "Kubernetes": ["Docker"], "AWS": ["Cloud"], "Azure": ["Cloud"], "Google Cloud": ["Cloud"],
    "Terraform": ["Cloud"], "Jenkins": ["CI/CD"], "Shell Scripting": ["Linux"],
    "Flutter": ["Dart", "Mobile Development"], "React Native": ["React", "Mobile Development"],
    "Android": ["Mobile Development"], "iOS": ["Mobile Development"], "Jetpack Compose": ["Android", "Kotlin"],
    "SwiftUI": ["iOS", "Swift"],
    "TensorFlow": ["Deep Learning", "Python"], "PyTorch": ["Deep Learning", "Python"],
    "Scikit-learn": ["Machine Learning", "Python"], "Deep Learning": ["Machine Learning"],
    "NLP": ["Machine Learning"], "Computer Vision": ["Machine Learning"], "Pandas": ["Python", "Data Analysis"],
    "NumPy": ["Python"], "Power BI": ["Data Visualization"], "Tableau": ["Data Visualization"],
    "SolidWorks": ["Mechanical Design"], "CATIA": ["Mechanical Design"], "Creo": ["Mechanical Design"],
    "Looker": ["Data Visualization"], "Figma": ["UI/UX Design"], "Adobe XD": ["UI/UX Design"],
}

# Tools that count for each other when a JD says "or equivalent" / "or similar".
_EQUIVALENTS: List[Set[str]] = [
    {"SolidWorks", "CATIA", "Creo"}, {"STAAD Pro", "Revit"},
    {"React", "Angular", "Vue.js", "Svelte"}, {"PostgreSQL", "MySQL", "Oracle", "SQL Server"},
    {"AWS", "Azure", "Google Cloud"}, {"Power BI", "Tableau", "Looker"}, {"TensorFlow", "PyTorch"},
    {"Apache Kafka", "RabbitMQ"}, {"Ansible", "Chef", "Puppet"}, {"Figma", "Adobe XD"},
]


def equivalents(skill: str) -> Set[str]:
    return next((g for g in _EQUIVALENTS if skill in g), {skill})


SKILL_FAMILIES: Dict[str, FrozenSet[str]] = {}
_ALIAS: Dict[str, str] = {}

for _line in filter(str.strip, _SKILL_TABLE.splitlines()):
    _name, _aliases, _fams = (p.strip() for p in _line.split("|"))
    SKILL_FAMILIES[_name] = frozenset(f.strip() for f in _fams.split(",") if f.strip() != "-")
    for _a in [_name] + [a.strip() for a in _aliases.split(",") if a.strip()]:
        _ALIAS[_a.lower()] = _name

COMMON_SKILLS = {n for n, f in SKILL_FAMILIES.items() if not f}

_DASHES = re.compile(r"[\u2010-\u2015\u2212]")
_LB, _RB = r"(?<![A-Za-z0-9+#.&])", r"(?![A-Za-z0-9+#&])"


# Longest alias first, so "Spring Boot" is never also read as "Spring".
_SKILL_RE = re.compile(_LB + "(?:" + "|".join(
    re.escape(_CASE_SENSITIVE[a]) if a in _CASE_SENSITIVE else f"(?i:{re.escape(a)})"
    for a in sorted(_ALIAS, key=len, reverse=True)
) + ")" + _RB)


def clean_text(s: object) -> str:
    return re.sub(r"\s+", " ", _DASHES.sub("-", str(s or "")).replace("\u00a0", " ")).strip()


@lru_cache(maxsize=8192)
def find_skills(text: str) -> Tuple[str, ...]:
    """Canonical skills mentioned in free text, in order, without duplicates."""
    return tuple(dict.fromkeys(_ALIAS[m.group(0).lower()] for m in _SKILL_RE.finditer(clean_text(text))))


def canonical_skill(entry: str) -> Tuple[str, ...]:
    """Skills named by one entry of a skills list ('java', 'C', 'HTML/CSS')."""
    key = clean_text(entry).lower().strip(" .,;")
    if key in _ALIAS:
        return (_ALIAS[key],)
    parts = [p.strip() for p in re.split(r"[/,;|]| & ", key) if p.strip()]
    if len(parts) > 1 and all(p in _ALIAS for p in parts):
        return tuple(dict.fromkeys(_ALIAS[p] for p in parts))
    return find_skills(clean_text(entry))


def is_known_skill(word: str) -> bool:
    return clean_text(word).lower() in _ALIAS


def expand_skills(skills) -> Set[str]:
    """Add everything implied by the given canonical skills."""
    out, stack = set(), list(skills)
    while stack:
        s = stack.pop()
        if s not in out:
            out.add(s)
            stack.extend(_IMPLIES.get(s, []))
    return out


# ── Role families ───────────────────────────────────────────────────
_TITLE_RULES: List[Tuple[str, str]] = [
    ("fullstack", r"full[\s-]*stack|mern|mean stack|web developer|web engineer"),
    ("frontend", r"front[\s-]*end|ui developer|ui engineer|react(?:\.?js)? developer|angular developer"),
    ("mobile", r"\bandroid\b|\bios\b|\bmobile\b|\bapp(?:lication)? developer|flutter"),
    ("devops", r"dev\s?ops|site reliability|\bsre\b|cloud engineer|cloud architect|platform engineer|infrastructure engineer|system administrator|sysadmin"),
    ("data_engineering", r"data\s+engineer|etl developer|big data"),
    ("data_science", r"data\s+scien|machine learning|\bml\b|\bai\b|deep learning|\bnlp\b"),
    ("data_analyst", r"data\s+analy|\bbi\b|business intelligence|reporting analyst"),
    ("qa", r"\bqa\b|\bsdet\b|quality assurance|test engineer|tester|automation engineer"),
    ("security", r"security|penetration|ethical hack"),
    ("network", r"network engineer|network admin"),
    ("embedded", r"embedded|firmware"),
    ("backend", r"back[\s-]*end|server[\s-]*side|api developer"),
    ("product", r"product (?:manager|owner|lead|head)|head of product"),
    ("project", r"(?:project|program|programme|delivery) manager|scrum master|project (?:lead|coordinator)"),
    ("business_analyst", r"business analyst|business systems analyst"),
    ("design", r"\bui\b|\bux\b|product designer|interaction designer|web designer"),
    ("graphic", r"graphic|visual designer|video editor|animator|motion designer"),
    ("mechanical", r"mechanical|production engineer|manufacturing|maintenance engineer|automobile|automotive|cad engineer|hvac"),
    ("civil", r"\bcivil\b|structural|site engineer|quantity surveyor|architectural"),
    ("chemical", r"chemical|\bchemist|chemistry|process engineer|petroleum|laboratory"),
    ("electrical", r"electrical|electronics|vlsi|power engineer|instrumentation"),
    ("content", r"content|copywriter|technical writer|editor\b"),
    ("marketing", r"marketing|\bseo\b|social media|growth manager|brand manager"),
    ("sales", r"\bsales\b|business development|account (?:executive|manager)"),
    ("finance", r"accountant|accounting|finance|financial|auditor|chartered|\btax\b|banking"),
    ("hr", r"\bhr\b|human resource|recruiter|talent acquisition|people operations"),
    ("support", r"customer (?:support|service|success)|technical support|help\s?desk|support engineer"),
    ("operations", r"operations|supply chain|logistics|procurement|warehouse"),
    ("healthcare", r"nurse|nursing|doctor|physician|pharmac|medical|clinical"),
    ("education", r"teacher|teaching|lecturer|professor|tutor|trainer"),
    ("legal", r"lawyer|legal|advocate|attorney|paralegal"),
    ("software", r"software|programmer|developer|\bsde\b|\bswe\b|coding"),
]
_TITLE_RES = [(f, re.compile(p, re.I)) for f, p in _TITLE_RULES]

TECH = {"software", "frontend", "backend", "fullstack", "mobile", "devops", "data_engineering",
        "data_science", "data_analyst", "qa", "security", "network", "embedded"}

# How well a person in one family suits a job in another (same family = 1).
_AFFINITY: Dict[Tuple[str, str], float] = {
    ("software", "backend"): .8, ("software", "frontend"): .7, ("software", "fullstack"): .8,
    ("backend", "software"): .9, ("backend", "fullstack"): .75,
    ("frontend", "software"): .7, ("frontend", "fullstack"): .75,
    ("fullstack", "software"): .9, ("fullstack", "backend"): .9, ("fullstack", "frontend"): .9,
    ("mobile", "software"): .8, ("embedded", "software"): .7, ("data_engineering", "software"): .6,
    ("qa", "software"): .5, ("devops", "network"): .6, ("network", "devops"): .6,
    ("network", "security"): .6, ("security", "network"): .6,
    ("data_science", "data_analyst"): .8, ("data_analyst", "data_science"): .5,
    ("data_engineering", "data_analyst"): .6, ("data_science", "data_engineering"): .5,
    ("data_analyst", "business_analyst"): .6, ("business_analyst", "data_analyst"): .5,
    ("business_analyst", "product"): .5, ("product", "business_analyst"): .7,
    ("product", "project"): .6, ("project", "product"): .5,
    ("design", "graphic"): .6, ("graphic", "design"): .6,
    ("marketing", "content"): .7, ("content", "marketing"): .6,
    ("electrical", "embedded"): .6, ("embedded", "electrical"): .6,
    ("support", "sales"): .5,
}


def affinity(person: str, job: str) -> float:
    return 1.0 if person == job else _AFFINITY.get((person, job), 0.0)


def title_family(title: Optional[str]) -> Optional[str]:
    title = clean_text(title)
    if not title:
        return None
    for fam, rx in _TITLE_RES:
        if rx.search(title):
            if fam != "software":
                return fam
            break
    else:
        fam = None
    named = {f for s in find_skills(title) for f in SKILL_FAMILIES[s]}
    looks_like_role = fam == "software" or re.search(r"engineer|architect|consultant|specialist", title, re.I)
    if looks_like_role:
        for f in ("mobile", "frontend", "data_science", "devops", "backend"):
            if f in named:
                return f
        if "software" in named:
            return "backend"
    return fam


_DEGREE_RULES = [
    ("mechanical", r"mechanical|automobile|production eng"), ("civil", r"\bcivil\b"),
    ("chemical", r"chemical|chemistry|petroleum"), ("electrical", r"electrical|electronics|instrumentation"),
    ("software", r"computer|information technology|software|\bmca\b|\bbca\b|\bcse?\b"),
    ("finance", r"commerce|\bb\.?com\b|accounting|finance"), ("healthcare", r"nursing|pharm|mbbs"),
    ("legal", r"\bllb\b|\blaw\b"),
]


def degree_family(degree: Optional[str]) -> Optional[str]:
    for fam, p in _DEGREE_RULES:
        if re.search(p, clean_text(degree), re.I):
            return fam
    return None


_FRAMEWORKS_FE = {"React", "Angular", "Vue.js", "Next.js", "Svelte"}
_FRAMEWORKS_BE = {"Spring Boot", "Spring", "Django", "Flask", "FastAPI", "Node.js", "Express",
                  "NestJS", ".NET", "Laravel", "Ruby on Rails"}


def families_from_skills(skills: Set[str]) -> Dict[str, float]:
    """Infer role families from what somebody can do. Values are confidence 0..1."""
    by_fam: Dict[str, int] = {}
    for s in skills:
        for f in SKILL_FAMILIES.get(s, ()):
            by_fam[f] = by_fam.get(f, 0) + 1

    out: Dict[str, float] = {}
    if skills & _FRAMEWORKS_FE or {"HTML", "CSS", "JavaScript"} <= skills:
        out["frontend"] = .9
    if skills & _FRAMEWORKS_BE:
        out["backend"] = .95
    elif by_fam.get("software") and "Databases" in skills:
        out["backend"] = .8
    if "frontend" in out and "backend" in out:
        out["fullstack"] = .95
    if by_fam.get("software", 0) - ("OOP" in skills) >= 1:
        out["software"] = .8
    if skills & {"Android", "iOS", "Flutter", "React Native", "Swift"}:
        out["mobile"] = .95
    if len(skills & {"Docker", "Kubernetes", "Terraform", "Ansible", "Jenkins", "CI/CD", "Linux",
                     "Prometheus", "Chef", "Puppet"}) >= 3:
        out["devops"] = .85
    if "Machine Learning" in skills:
        out["data_science"] = .95
    if by_fam.get("data_engineering", 0) >= 2:
        out["data_engineering"] = .9
    if "Data Visualization" in skills or ("Data Analysis" in skills and "SQL" in skills):
        out["data_analyst"] = .9
    if "Embedded Systems" in skills:
        out["embedded"] = .9
    if skills & {"Test Automation", "Manual Testing"}:
        out["qa"] = .85
    for f in ("security", "design", "graphic", "product", "project", "business_analyst", "mechanical",
              "civil", "electrical", "chemical", "marketing", "content", "sales", "finance", "hr",
              "support", "operations", "healthcare", "education", "legal"):
        if by_fam.get(f):
            out[f] = .7 if by_fam[f] == 1 else .9
    return out
