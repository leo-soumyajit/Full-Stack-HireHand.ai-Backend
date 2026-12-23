"""
Job ↔ candidate matching.

Two separate steps, in this order:
  1. Eligibility — is this job in the person's line of work, do they have the
     skills it is really about, and is the seniority realistic? Any "no" drops
     the job. There is no fallback that pads the list.
  2. Ranking — eligible jobs are ordered by a weighted score.

The score only orders the list; it is not shown to candidates.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

from core.embeddings import cosine_similarity
from core.skills import (
    COMMON_SKILLS, SKILL_FAMILIES, TECH, affinity, canonical_skill, clean_text,
    degree_family, equivalents, expand_skills, families_from_skills, find_skills, title_family,
)

# ── Ranking weights (sum to 1.0) ────────────────────────────────────
W_SKILLS = 0.40
W_ROLE = 0.20
W_EXPERIENCE = 0.15
W_SEMANTIC = 0.15
W_LOCATION = 0.05
W_RECENCY = 0.05

# ── Eligibility limits ──────────────────────────────────────────────
MIN_AFFINITY = 0.5        # job must be in, or next to, the person's field
MIN_COVERAGE = 0.34       # share of the JD's skill requirements they meet
MAX_YEARS_SHORT = 2       # stretch roles allowed up to this gap
MAX_YEARS_SHORT_SENIOR = 1
MAX_YEARS_OVER = 4
TITLE_SKILL_BONUS = 10    # "Java Developer" outranks "Backend Engineer" for a Java person
STRONG_FIT = 72

_LEVEL_YEARS = {"junior": (0, 2), "mid": (2, 5), "senior": (5, 10), "executive": (10, 25)}

_ANY_OF_CUE = re.compile(
    r"\bsuch as\b|\blike\b|\be\.?g\b\.?|\bincluding\b|\bsimilar\b|\bat least one\b|\betc\b|\bpreferably\b|\(", re.I)
_OR_SIMILAR = re.compile(r"\b(?:equivalent|similar|comparable)\b", re.I)
_OR = re.compile(r"\bor\b", re.I)
_AT_LEAST_ONE = re.compile(r"\bat least one\b|\bone or more\b|\bany of\b", re.I)


class Requirement(NamedTuple):
    skills: Tuple[str, ...]
    any_of: bool
    weight: float
    or_similar: bool = False

    def has(self, skill: str, have: Set[str]) -> bool:
        return skill in have or (self.or_similar and bool(equivalents(skill) & have))

    def met(self, have: Set[str]) -> float:
        hits = sum(self.has(s, have) for s in self.skills)
        return float(hits > 0) if self.any_of else hits / len(self.skills)


# ── Reading a job ───────────────────────────────────────────────────
def _segments(line: str) -> List[Tuple[Tuple[str, ...], bool]]:
    """Split 'Java and a framework such as Spring or Quarkus' into
    [(Java,) all-of, (Spring, ...) any-of]."""
    line = clean_text(line)
    if _AT_LEAST_ONE.search(line):
        return [(find_skills(line), True)]
    cue = _ANY_OF_CUE.search(line)
    head, tail = (line[:cue.start()], line[cue.start():]) if cue else (line, "")
    return [(find_skills(head), bool(_OR.search(head))), (find_skills(tail), True)]


def _line_requirements(line: str, family: Optional[str], boost: float = 1.0) -> List[Requirement]:
    segs = [(s, any_of) for s, any_of in _segments(line) if s]
    if not segs:
        return []
    out = []
    for skills, any_of in segs:
        core = any(_is_core(s, family) for s in skills)
        out.append(Requirement(skills, any_of, boost * (1.0 if core else 0.3) / len(segs),
                               bool(_OR_SIMILAR.search(line))))
    return out


def _is_core(skill: str, family: Optional[str]) -> bool:
    if skill in COMMON_SKILLS:
        return False
    if family is None:
        return True
    fams = SKILL_FAMILIES[skill]
    if family in TECH:
        return bool(fams & (TECH | {"web", "database", "data"})) or family in fams
    return family in fams


def job_profile(pos: dict) -> dict:
    """Everything the matcher needs to know about a job."""
    jd = pos.get("jd") or {}
    title = clean_text(pos.get("title"))
    family = title_family(title)

    skill_lines = [str(x) for x in jd.get("skills") or []]
    must_lines = [str(x) for x in jd.get("non_negotiables") or []]
    reqs = [r for ln in skill_lines for r in _line_requirements(ln, family)]
    reqs += [r for ln in must_lines for r in _line_requirements(ln, family, 1.5)]

    # Some JDs only list soft skills; read the rest of the JD instead.
    if sum(r.weight >= 0.5 for r in reqs) < 2:
        for key in ("experience", "responsibilities"):
            reqs += [r for ln in jd.get(key) or [] for r in _line_requirements(ln, family)]

    if family is None and reqs:
        found = families_from_skills(expand_skills(s for r in reqs for s in r.skills if r.weight >= 0.5))
        family = max(found, key=found.get) if found else None

    return {
        "title": title,
        "family": family,
        # "Java Developer" really means Java. "Digital Marketing Executive" just names the field.
        "title_skills": tuple(s for s in find_skills(title) if s not in COMMON_SKILLS) if family in TECH else (),
        "requirements": reqs,
        "text": clean_text(" ".join(skill_lines + must_lines)).lower(),
        "years": _job_years(pos, jd),
        "senior": str(pos.get("level") or "").lower() in ("senior", "executive"),
    }


def job_key_skills(pos: dict, limit: int = 10) -> List[str]:
    """Short skill names for display, the most important first."""
    prof = job_profile(pos)
    ranked = sorted(prof["requirements"], key=lambda r: -r.weight)
    names = list(dict.fromkeys(list(prof["title_skills"]) + [s for r in ranked for s in r.skills]))
    if names:
        return names[:limit]
    return [s for s in (pos.get("jd") or {}).get("skills") or [] if len(str(s).split()) <= 4][:limit]


def _parse_years(s: Optional[str]) -> Optional[Tuple[float, float]]:
    s = clean_text(s)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1)), float(m.group(1)) + 3
    return None


def _job_years(pos: dict, jd: dict) -> Tuple[float, float]:
    explicit = _parse_years(pos.get("years_of_experience"))
    if explicit:
        return explicit
    return _LEVEL_YEARS.get(str(pos.get("level") or "mid").lower(), (2, 5))


# ── Reading a candidate ─────────────────────────────────────────────
def seeker_profile(seeker: dict) -> dict:
    listed = [str(s) for s in seeker.get("skills") or [] if s]
    known = {c for s in listed for c in canonical_skill(s)}
    other = [clean_text(s).lower() for s in listed if not canonical_skill(s) and len(clean_text(s)) > 2]
    if not known and not other:
        text = " ".join(filter(None, [seeker.get("summary"), (seeker.get("resume_text") or "")[:6000]]))
        known = set(find_skills(text))
    skills = expand_skills(known)

    prefs = seeker.get("preferences") or {}
    jobs = seeker.get("work_experience") or []
    declared: Dict[str, float] = {}
    for title, conf in (
        [(r, 1.0) for r in prefs.get("desired_roles") or []]
        + [(seeker.get("current_role"), 1.0), (seeker.get("headline"), 1.0)]
        + [((j or {}).get("title"), 0.9) for j in jobs[:3]]
    ):
        fam = title_family(title)
        if fam:
            declared[fam] = max(declared.get(fam, 0), conf)

    inferred = families_from_skills(skills)
    if not declared and "software" in inferred and not (set(inferred) & (TECH - {"software"})) \
            and set(inferred) - TECH:
        # A mechanical engineer who knows some Python is still a mechanical engineer.
        del inferred["software"]
    if declared:
        fields = {_field(f) for f in declared}
        inferred = {f: c * 0.9 for f, c in inferred.items() if _field(f) in fields}
    families = {f: max(declared.get(f, 0), inferred.get(f, 0)) for f in {*declared, *inferred}}
    if not families:
        for e in seeker.get("education") or []:
            fam = degree_family((e or {}).get("degree"))
            if fam:
                families[fam] = 0.8
                break

    return {"skills": skills, "other_skills": other, "families": families,
            "years": seeker.get("total_experience_years") or 0}


def _field(family: str) -> str:
    return "tech" if family in TECH else family


# ── Factors ─────────────────────────────────────────────────────────
def _score_experience(years: float, target: Tuple[float, float]) -> Tuple[float, str]:
    low, high = target
    span = f"{low:g}-{high:g} years"
    if years < low:
        return max(0.2, 1 - 0.25 * (low - years)), f"Asks for {span}; you have {years:g}"
    if years > high:
        return max(0.4, 1 - 0.15 * (years - high)), f"Asks for {span}; you have {years:g}"
    return 1.0, f"Your experience fits the {span} they want"


_CITY_ALIASES = {"bangalore": "bengaluru", "calcutta": "kolkata", "bombay": "mumbai", "gurgaon": "gurugram",
                 "madras": "chennai", "new delhi": "delhi"}


def _city(loc: Optional[str]) -> str:
    c = clean_text(loc).lower().split(",")[0].strip()
    return _CITY_ALIASES.get(c, c)


def _score_location(seeker: dict, job_location: Optional[str]) -> Tuple[float, str]:
    job = clean_text(job_location)
    if not job or re.search(r"remote|anywhere|\bany\b|work from home|\bwfh\b", job, re.I):
        remote = re.search(r"remote|work from home|\bwfh\b", job, re.I)
        return 1.0, "Remote role" if remote else "No fixed location"
    prefs = (seeker.get("preferences") or {}).get("preferred_locations") or []
    if _city(seeker.get("location")) == _city(job):
        return 1.0, f"In your city, {job}"
    if any(_city(p) == _city(job) for p in prefs):
        return 1.0, f"In {job}, one of your preferred locations"
    return 0.4, f"Based in {job}"


def score_recency(published_at: Optional[str]) -> Tuple[float, int]:
    """Returns (score, days_since_posted)."""
    try:
        dt = datetime.fromisoformat(str(published_at).replace("Z", "+00:00"))
    except ValueError:
        return 0.5, 999
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    days = max(0, (datetime.now(timezone.utc) - dt).days)
    for limit, s in ((1, 1.0), (7, 0.9), (14, 0.75), (30, 0.6), (60, 0.4)):
        if days <= limit:
            return s, days
    return 0.2, days


# ── Match ───────────────────────────────────────────────────────────
def compute_match(seeker: dict, seeker_vec: Optional[list], pos: dict, job_vec: Optional[list],
                  person: Optional[dict] = None) -> dict:
    """Score one job for one person. `eligible` says whether to recommend it."""
    person = person or seeker_profile(seeker)
    job = job_profile(pos)
    have = person["skills"]

    # Skills
    reqs: List[Requirement] = job["requirements"]
    total = sum(r.weight for r in reqs)
    phrase_hits = [s for s in person["other_skills"]
                   if re.search(rf"(?<!\w){re.escape(s)}(?!\w)", job["text"])]
    got = sum(r.weight * r.met(have) for r in reqs) + len(phrase_hits)
    total += len(phrase_hits)
    coverage = got / total if total else None
    core_hit = bool(phrase_hits) or any(r.weight >= 0.5 and r.met(have) > 0 for r in reqs)

    # Role
    role = max((c * affinity(f, job["family"]) for f, c in person["families"].items()), default=0.0) \
        if job["family"] else 0.0
    title_skills_ok = all(s in have for s in job["title_skills"])
    specialist = bool(job["title_skills"]) and title_skills_ok

    years = person["years"]
    low, high = job["years"]
    exp_s, exp_reason = _score_experience(years, job["years"])
    loc_s, loc_reason = _score_location(seeker, pos.get("location"))
    rec_s, days_ago = score_recency(pos.get("published_at"))
    has_semantic = bool(seeker_vec and job_vec)
    sem_s = min(1.0, max(0.0, (cosine_similarity(seeker_vec, job_vec) - 0.35) / 0.5)) if has_semantic else 0.0

    # Eligibility
    if job["family"]:
        in_field = role >= MIN_AFFINITY
    else:  # unknown kind of job: only a clear skill match can vouch for it
        in_field = coverage is not None and coverage >= 0.5
    if coverage is None:
        skills_ok = role >= 0.8
    else:
        skills_ok = coverage >= MIN_COVERAGE and core_hit
    max_short = MAX_YEARS_SHORT_SENIOR if job["senior"] else MAX_YEARS_SHORT
    seniority_ok = low - years <= max_short and years - high <= MAX_YEARS_OVER
    eligible = in_field and title_skills_ok and skills_ok and seniority_ok

    skill_s = coverage if coverage is not None else 0.5
    parts = [(W_SKILLS, skill_s), (W_ROLE, role), (W_EXPERIENCE, exp_s),
             (W_LOCATION, loc_s), (W_RECENCY, rec_s)]
    if has_semantic:
        parts.append((W_SEMANTIC, sem_s))
    score = 100 * sum(w * s for w, s in parts) / sum(w for w, _ in parts)
    score = min(100, round(score + TITLE_SKILL_BONUS * specialist))

    matched, missing = _skill_lists(job, have)
    return {
        "eligible": eligible,
        "match_percent": score,
        "fit": "strong" if score >= STRONG_FIT else "good",
        "matched_skills": list(dict.fromkeys(matched + phrase_hits)),
        "missing_skills": missing,
        "days_ago": days_ago,
        "breakdown": {
            "skills": {"score": round(skill_s * 100), "weight": round(W_SKILLS * 100)},
            "semantic": {"score": round(sem_s * 100), "weight": round(W_SEMANTIC * 100), "available": has_semantic},
            "experience": {"score": round(exp_s * 100), "weight": round(W_EXPERIENCE * 100), "reason": exp_reason},
            "title": {"score": round(role * 100), "weight": round(W_ROLE * 100)},
            "location": {"score": round(loc_s * 100), "weight": round(W_LOCATION * 100), "reason": loc_reason},
            "recency": {"score": round(rec_s * 100), "weight": round(W_RECENCY * 100), "days_ago": days_ago},
        },
    }


def _skill_lists(job: dict, have: Set[str]) -> Tuple[List[str], List[str]]:
    matched = [s for s in job["title_skills"] if s in have]
    missing = [s for s in job["title_skills"] if s not in have]
    for r in sorted(job["requirements"], key=lambda r: -r.weight):
        hits = [s for s in r.skills if s in have]
        matched += hits
        if not r.any_of:
            missing += [s for s in r.skills if not r.has(s, have)]
        elif not r.met(have) and not set(r.skills) & set(missing):
            # "SQL with PostgreSQL or MySQL" is simply a missing SQL
            general = [s for s in r.skills if all(s in expand_skills([o]) for o in r.skills)]
            missing.append(general[0] if general else " / ".join(r.skills[:3]))
    return list(dict.fromkeys(matched)), list(dict.fromkeys(missing))


# ── Profile strength (Naukri-style) ─────────────────────────────────
PROFILE_CHECKS = [
    ("name", "Full name", 5),
    ("headline", "Professional headline", 10),
    ("current_role", "Current role", 5),
    ("location", "Location", 5),
    ("total_experience_years", "Years of experience", 10),
    ("summary", "Professional summary", 10),
    ("skills", "At least 3 skills", 15),
    ("resume_url", "Resume uploaded", 15),
    ("phone", "Phone number", 5),
    ("avatar_url", "Profile photo", 5),
    ("education", "Education", 5),
    ("work_experience", "Work experience", 5),
    ("preferences.desired_roles", "Desired roles", 3),
    ("preferences.preferred_locations", "Preferred locations", 2),
]


def profile_strength(seeker: dict) -> dict:
    """Return {percent, missing: [{field, label, points}], tips: [...]}"""
    score = 0
    missing = []
    for path, label, pts in PROFILE_CHECKS:
        val = seeker
        for part in path.split("."):
            val = (val or {}).get(part) if isinstance(val, dict) else None
        ok = False
        if path == "skills":
            ok = isinstance(val, list) and len(val) >= 3
        elif path in ("education", "work_experience",
                      "preferences.desired_roles", "preferences.preferred_locations"):
            ok = isinstance(val, list) and len(val) > 0
        else:
            ok = bool(val)
        if ok:
            score += pts
        else:
            missing.append({"field": path, "label": label, "points": pts})
    percent = min(100, score)
    # Top 3 tips (highest point value)
    tips = sorted(missing, key=lambda x: -x["points"])[:3]
    return {"percent": percent, "missing": missing, "tips": tips}
