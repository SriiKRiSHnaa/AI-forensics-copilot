import json
import logging
from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from sqlalchemy.orm import Session
from app.core.db import get_db, SessionLocal
from app.models.case import Case as DBModelCase
from app.models.agent_run import AgentRun
from app.agent.investigator import run_investigation_agent
from app.api.v1.dependencies import get_current_user, get_owned_case

logger = logging.getLogger(__name__)

router = APIRouter()

class InvestigateRequest(BaseModel):
    goal: Optional[str] = "Investigate this case and produce findings"


def background_agent_task(run_id: int, case_id: int, goal: str):
    """
    Background worker thread function for running the agent loop.
    Creates a new DB session for background execution.
    """
    db = SessionLocal()
    try:
        run_investigation_agent(db=db, run_id=run_id, case_id=case_id, goal=goal)
    except Exception as e:
        logger.error(f"Background agent execution error for run {run_id}: {e}", exc_info=True)
    finally:
        db.close()


@router.post("/cases/{case_id}/investigate", status_code=status.HTTP_202_ACCEPTED)
def start_investigation(
    case_id: int,
    req: InvestigateRequest,
    background_tasks: BackgroundTasks,
    case = Depends(get_owned_case),
    db: Session = Depends(get_db)
):
    """
    Starts an autonomous AI investigation run for the specified case in the background.
    """
    goal_str = req.goal.strip() if req.goal and req.goal.strip() else "Investigate this case and produce findings"

    # Create AgentRun record in database
    run = AgentRun(
        case_id=case_id,
        goal=goal_str,
        status="running"
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    # Launch background agent loop
    background_tasks.add_task(background_agent_task, run_id=run.id, case_id=case_id, goal=goal_str)

    return {
        "run_id": run.id,
        "case_id": case_id,
        "status": "running",
        "message": "Investigation agent run initiated successfully."
    }


def _verify_run_belongs_to_user(run_id: int, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    case = db.query(DBModelCase).filter(DBModelCase.id == run.case_id, DBModelCase.owner_id == current_user.id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run


@router.get("/agent-runs/{run_id}")
def get_agent_run(run: AgentRun = Depends(_verify_run_belongs_to_user)):
    """
    Returns current status and full step-by-step trail for an investigation run.
    """
    steps_data = []
    for step in run.steps:
        try:
            t_input = json.loads(step.tool_input) if step.tool_input else {}
        except Exception:
            t_input = step.tool_input

        try:
            t_output = json.loads(step.tool_output) if step.tool_output else {}
        except Exception:
            t_output = step.tool_output

        steps_data.append({
            "id": step.id,
            "step_number": step.step_number,
            "reasoning": step.reasoning,
            "tool_called": step.tool_called,
            "tool_input": t_input,
            "tool_output": t_output,
            "timestamp": step.timestamp.isoformat() if step.timestamp else None
        })

    return {
        "id": run.id,
        "case_id": run.case_id,
        "goal": run.goal,
        "status": run.status,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "updated_at": run.updated_at.isoformat() if run.updated_at else None,
        "steps": steps_data,
        "final_report": run.final_report if run.status == "completed" else None
    }


@router.get("/agent-runs/{run_id}/report")
def get_agent_report(run: AgentRun = Depends(_verify_run_belongs_to_user)):
    """
    Returns the final investigation report once an agent run is completed.
    """
    return {
        "run_id": run.id,
        "case_id": run.case_id,
        "status": run.status,
        "final_report": run.final_report
    }
