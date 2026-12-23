"""
Job recommendations for seekers. Mounted at /api/seeker.

core/scoring.py decides which jobs are eligible and how they rank. Jobs that
don't fit the profile are left out, even if that leaves the list empty.
"""
import asyncio
from typing import List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, Query

from core.embeddings import embed_text, embeddings_enabled, job_to_text, profile_to_text
from core.scoring import compute_match, seeker_profile
from core.seeker_ai import explain_matches
from core.seeker_deps import get_current_seeker
from core.skills import affinity, title_family
from database import applications_collection, job_seekers_collection, positions_collection
from models.job_seeker import MatchBreakdown, RecommendationItem
from routers.jobs_public import _applicant_counts, _company_map, _to_public

router = APIRouter()

OPEN_JOBS = {"is_published": True, "status": "Active"}


async def _seeker_vector(seeker: dict) -> Optional[list]:
    vec = seeker.get("profile_embedding")
    if not vec and embeddings_enabled():
        vec = await embed_text(profile_to_text(seeker))
        if vec:
            await job_seekers_collection.update_one(
                {"email": seeker["email"]}, {"$set": {"profile_embedding": vec}})
    return vec


async def _fill_job_vectors(positions: List[dict]) -> None:
    """Embed jobs that have no vector yet, a few at a time."""
    if not embeddings_enabled():
        return
    gate = asyncio.Semaphore(5)

    async def fill(pos: dict) -> None:
        async with gate:
            vec = await embed_text(job_to_text(pos, pos.get("jd") or {}))
        if vec:
            pos["jd_embedding"] = vec
            await positions_collection.update_one({"_id": pos["_id"]}, {"$set": {"jd_embedding": vec}})

    await asyncio.gather(*(fill(p) for p in positions if not p.get("jd_embedding")))


def _match_all(seeker: dict, seeker_vec: Optional[list], positions: List[dict]) -> List[tuple]:
    person = seeker_profile(seeker)
    return [(p, compute_match(seeker, seeker_vec, p, p.get("jd_embedding"), person)) for p in positions]


async def _to_items(seeker: dict, matches: List[tuple], reasons: Optional[dict] = None) -> List[RecommendationItem]:
    ids = [str(p["_id"]) for p, _ in matches]
    company, counts = await asyncio.gather(
        _company_map([p.get("user_id", "") for p, _ in matches]), _applicant_counts(ids))
    applied = {a["position_id"] async for a in applications_collection.find(
        {"seeker_id": seeker["id"]}, {"position_id": 1})}
    saved = set(seeker.get("saved_jobs") or [])
    return [RecommendationItem(
        job=_to_public(p, company.get(p.get("user_id", "")), counts.get(pid, 0)),
        match_percent=m["match_percent"],
        fit=m["fit"],
        matched_skills=m["matched_skills"],
        missing_skills=m["missing_skills"],
        reason=(reasons or {}).get(pid),
        already_applied=pid in applied,
        saved=pid in saved,
        days_ago=m["days_ago"],
        breakdown=MatchBreakdown(**m["breakdown"]),
    ) for pid, (p, m) in zip(ids, matches)]


@router.get("/recommendations", response_model=List[RecommendationItem])
async def get_recommendations(
    seeker: dict = Depends(get_current_seeker),
    limit: int = Query(20, ge=1, le=50),
    explain: bool = Query(True, description="attach a short 'why it fits' line to the top matches"),
    include_saved: bool = Query(True, description="include saved jobs in the mix"),
    min_score: int = Query(0, le=100),
):
    hidden = set(seeker.get("dismissed_jobs") or [])
    if not include_saved:
        hidden |= set(seeker.get("saved_jobs") or [])
    positions = [p async for p in positions_collection.find(OPEN_JOBS) if str(p["_id"]) not in hidden]

    seeker_vec = await _seeker_vector(seeker)
    if seeker_vec:
        await _fill_job_vectors(positions)

    matches = [(p, m) for p, m in _match_all(seeker, seeker_vec, positions)
               if m["eligible"] and m["match_percent"] >= min_score]
    matches.sort(key=lambda x: (-x[1]["match_percent"], x[1]["days_ago"]))
    matches = matches[:limit]

    reasons: dict = {}
    if explain and matches:
        reasons = await explain_matches(profile_to_text(seeker)[:1500], [{
            "id": str(p["_id"]),
            "title": p.get("title", ""),
            "matched_skills": m["matched_skills"],
            "missing_skills": m["missing_skills"],
        } for p, m in matches[:6]])
    return await _to_items(seeker, matches, reasons)


@router.get("/saved-jobs", response_model=List[RecommendationItem])
async def get_saved_jobs(seeker: dict = Depends(get_current_seeker)):
    """The seeker's saved jobs, newest saved first."""
    order = {sid: i for i, sid in enumerate(reversed(seeker.get("saved_jobs") or []))}
    oids = [ObjectId(s) for s in order if ObjectId.is_valid(s)]
    if not oids:
        return []
    positions = [p async for p in positions_collection.find({"_id": {"$in": oids}, "is_published": True})]
    positions.sort(key=lambda p: order[str(p["_id"])])
    return await _to_items(seeker, _match_all(seeker, seeker.get("profile_embedding"), positions))


@router.get("/similar-jobs/{job_id}", response_model=List[RecommendationItem])
async def similar_jobs(job_id: str, seeker: dict = Depends(get_current_seeker),
                       limit: int = Query(6, ge=1, le=20)):
    """Other jobs in the same line of work that also suit this seeker."""
    try:
        base = await positions_collection.find_one({"_id": ObjectId(job_id)})
    except InvalidId:
        return []
    if not base:
        return []
    family = title_family(base.get("title"))
    positions = [p async for p in positions_collection.find({**OPEN_JOBS, "_id": {"$ne": base["_id"]}})
                 if family and affinity(family, title_family(p.get("title")) or "") >= 0.5]
    matches = [(p, m) for p, m in _match_all(seeker, seeker.get("profile_embedding"), positions) if m["eligible"]]
    matches.sort(key=lambda x: -x[1]["match_percent"])
    return await _to_items(seeker, matches[:limit])
