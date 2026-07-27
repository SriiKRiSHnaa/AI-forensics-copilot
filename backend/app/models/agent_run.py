from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.db import Base

class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    goal = Column(Text, nullable=False)
    status = Column(String, default="running", index=True) # "running", "completed", "failed"
    final_report = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    steps = relationship("AgentRunStep", back_populates="run", cascade="all, delete-orphan", order_by="AgentRunStep.step_number")


class AgentRunStep(Base):
    __tablename__ = "agent_run_steps"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False)
    step_number = Column(Integer, nullable=False)
    reasoning = Column(Text, nullable=True)
    tool_called = Column(String, nullable=True)
    tool_input = Column(Text, nullable=True)  # JSON string
    tool_output = Column(Text, nullable=True) # JSON string
    timestamp = Column(DateTime, default=datetime.utcnow)

    # Relationships
    run = relationship("AgentRun", back_populates="steps")
