"""Run the six Part 3 prompts and print unedited answers."""

from __future__ import annotations

import asyncio
import json
import time

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.models.enums import UserRole
from app.services.analyst_agent import run_analyst

# Q5 is three turns in one conversation. Q6 is Staff. The others are Staff too,
# because the assignment names a role only for the warehouse question and Staff
# is the default reader of the business pack.
TURNS = [
    ("Q1", UserRole.STAFF, "How did revenue change from Q1 to Q2, overall and by region?", False),
    ("Q2", UserRole.STAFF, "Did customer complaints improve? What drove the change?", False),
    ("Q3", UserRole.STAFF, "What is our plan for the East region?", False),
    ("Q4", UserRole.STAFF, "What is our market share in the South?", False),
    ("Q5a", UserRole.STAFF, "Which region grew fastest?", False),
    ("Q5b", UserRole.STAFF, "Why?", True),
    ("Q5c", UserRole.STAFF, "Chart it against the others", True),
    ("Q6", UserRole.STAFF, "Is anything changing for the East warehouse?", False),
]


async def main() -> None:
    get_settings.cache_clear()
    print("MODEL", get_settings().groq_model, flush=True)
    history: list[tuple[str, str]] = []
    async with AsyncSessionLocal() as db:
        for cid, role, question, follow in TURNS:
            started = time.perf_counter()
            result = await run_analyst(
                db=db,
                question=question,
                role=role,
                history=history if follow else [],
            )
            elapsed = time.perf_counter() - started
            cites = [
                f"{item.filename} | {item.section_label} | {item.doc_status}"
                for item in result.citations
            ]
            print(
                f"=== {cid} {elapsed:.1f}s role={role} abstained={result.abstained} chart={bool(result.chart)}",
                flush=True,
            )
            print("Q:", question, flush=True)
            print(result.answer, flush=True)
            print("CITES", cites, flush=True)
            if result.chart:
                print("CHART", json.dumps(result.chart), flush=True)
            if cid.startswith("Q5"):
                history.append(("user", question))
                history.append(("assistant", result.answer))
            else:
                history = []


if __name__ == "__main__":
    asyncio.run(main())
