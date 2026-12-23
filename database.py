from motor.motor_asyncio import AsyncIOMotorClient
import os
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

MONGO_DETAILS = os.getenv("MONGO_URI", "mongodb+srv://hirehand:721154@cluster0.yeg2mwi.mongodb.net/?appName=Cluster0")

client = AsyncIOMotorClient(MONGO_DETAILS)
database = client["hirehand"]

user_collection = database.get_collection("users")
positions_collection = database.get_collection("positions")
candidates_collection = database.get_collection("candidates")

# EOS-IA Psychometric collections
psychometric_profiles_collection = database.get_collection("psychometric_profiles")
psychometric_scores_collection = database.get_collection("psychometric_scores")
psychometric_reports_collection = database.get_collection("psychometric_reports")

# Assessment Collections
assessment_tests_collection = database.get_collection("assessment_tests")
assessment_links_collection = database.get_collection("assessment_links")
assessment_submissions_collection = database.get_collection("assessment_submissions")

# Schedules Collection
schedules_collection = database.get_collection("schedules")

# InterviewIQ — AI Interview Intelligence
interview_analyses_collection = database.get_collection("interview_analyses")

# AI Interview — Autonomous AI-conducted interviews
ai_interview_sessions_collection = database.get_collection("ai_interview_sessions")

# ── Job Seeker Portal (isolated from HR `users`) ──
job_seekers_collection = database.get_collection("job_seekers")
applications_collection = database.get_collection("applications")


async def init_db():
    """Create all indexes on startup for O(1) / low-latency queries."""
    # Users
    await user_collection.create_index("email", unique=True)

    # Positions
    await positions_collection.create_index([("user_id", 1), ("updated_at", -1)])
    await positions_collection.create_index([("user_id", 1), ("status", 1), ("updated_at", -1)])

    # Candidates
    await candidates_collection.create_index([("position_id", 1), ("user_id", 1)])
    await candidates_collection.create_index([("position_id", 1), ("added_date", -1)])

    # EOS-IA Psychometric — unique per position/candidate
    await psychometric_profiles_collection.create_index(
        [("position_id", 1), ("user_id", 1)], unique=True
    )
    await psychometric_scores_collection.create_index(
        [("candidate_id", 1), ("user_id", 1)], unique=True
    )
    await psychometric_reports_collection.create_index(
        [("candidate_id", 1), ("position_id", 1)], unique=True
    )

    # Assessments
    await assessment_tests_collection.create_index([("position_id", 1)], unique=True)
    await assessment_links_collection.create_index([("token", 1)], unique=True)
    await assessment_links_collection.create_index([("candidate_id", 1), ("position_id", 1)])
    await assessment_submissions_collection.create_index([("candidate_id", 1), ("position_id", 1)], unique=True)

    # Schedules
    await schedules_collection.create_index([("user_id", 1), ("scheduled_at", 1)])
    await schedules_collection.create_index([("candidate_id", 1)])

    # InterviewIQ — AI Interview Intelligence
    await interview_analyses_collection.create_index([("schedule_id", 1)], unique=True)
    await interview_analyses_collection.create_index([("position_id", 1), ("user_id", 1)])
    await interview_analyses_collection.create_index([("candidate_id", 1)])

    # AI Interview Sessions
    await ai_interview_sessions_collection.create_index("token", unique=True)
    await ai_interview_sessions_collection.create_index([("candidate_id", 1), ("position_id", 1)])
    await ai_interview_sessions_collection.create_index("status")

    # ── Job Seeker Portal ──
    await job_seekers_collection.create_index("email", unique=True)
    await applications_collection.create_index([("seeker_id", 1), ("created_at", -1)])
    await applications_collection.create_index([("position_id", 1)])
    # One application per seeker per position
    await applications_collection.create_index(
        [("seeker_id", 1), ("position_id", 1)], unique=True
    )

    # ── One-time migration: backfill interview_round for old data ──
    migrated_schedules = await schedules_collection.update_many(
        {"interview_round": {"$exists": False}},
        {"$set": {"interview_round": 1}}
    )
    migrated_analyses = await interview_analyses_collection.update_many(
        {"interview_round": {"$exists": False}},
        {"$set": {"interview_round": 1}}
    )
    if migrated_schedules.modified_count > 0 or migrated_analyses.modified_count > 0:
        print(f"📦 Migration: backfilled interview_round=1 → {migrated_schedules.modified_count} schedules, {migrated_analyses.modified_count} analyses")

    # Jobs that got a JD before saving one started publishing it. HR's explicit
    # unpublish is stored as False, so those are left alone.
    now = datetime.now(timezone.utc).isoformat()
    published = await positions_collection.update_many(
        {"is_published": None, "status": "Active", "jd": {"$ne": None}},
        {"$set": {"is_published": True, "published_at": now}},
    )
    if published.modified_count:
        print(f"📦 Migration: published {published.modified_count} open positions that already had a JD")

    # ── RBAC Migration: backfill role + org_id for existing users ──
    await user_collection.create_index("org_id")
    users_without_role = await user_collection.count_documents({"role": {"$exists": False}})
    if users_without_role > 0:
        async for user in user_collection.find({"role": {"$exists": False}}):
            await user_collection.update_one(
                {"_id": user["_id"]},
                {"$set": {"role": "owner", "org_id": str(user["_id"])}}
            )
        print(f"📦 RBAC Migration: backfilled role=owner + org_id for {users_without_role} existing users")
