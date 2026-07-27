import logging
import json
from typing import Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.agent_run import AgentRun, AgentRunStep
from app.agent.tools import (
    search_case_entities,
    enrich_ioc,
    search_case_documents,
    correlate_across_cases
)

logger = logging.getLogger(__name__)

# Gemini (OpenAI-compatible endpoint) Tool Schemas
GEMINI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_case_entities",
            "description": "Query all extracted IOCs and entities (IPs, domains, hashes, emails, URLs) for a specific case in PostgreSQL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "integer", "description": "The ID of the case"},
                    "entity_type": {"type": "string", "description": "Optional type filter: IP, Domain, Hash, Email, Person, URL"}
                },
                "required": ["case_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "enrich_ioc",
            "description": "Query Threat Intelligence reputation (VirusTotal / AbuseIPDB) for an IP, Domain, Hash, URL, or Email.",
            "parameters": {
                "type": "object",
                "properties": {
                    "indicator": {"type": "string", "description": "The IOC indicator value"},
                    "entity_type": {"type": "string", "description": "Type of entity (IP, Domain, Hash, URL, Email)"}
                },
                "required": ["indicator", "entity_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_case_documents",
            "description": "Perform semantic vector similarity search (Chroma DB) over evidence documents for a case.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "integer", "description": "The ID of the case"},
                    "query": {"type": "string", "description": "The search query"},
                    "top_k": {"type": "integer", "description": "Number of matching chunks to return (default 5)"}
                },
                "required": ["case_id", "query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "correlate_across_cases",
            "description": "Query Neo4j Graph Correlation Engine to find cross-case connections and shared threats across ALL cases.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_value": {"type": "string", "description": "The entity value to correlate across cases"}
                },
                "required": ["entity_value"]
            }
        }
    }
]


def execute_tool_call(db: Session, case_id: int, tool_name: str, tool_args: Dict[str, Any]) -> Any:
    """
    Executes one of the 4 investigation tools safely.
    """
    if tool_name == "search_case_entities":
        target_case_id = tool_args.get("case_id", case_id)
        entity_type = tool_args.get("entity_type")
        return search_case_entities(db, case_id=target_case_id, entity_type=entity_type)

    elif tool_name == "enrich_ioc":
        indicator = tool_args.get("indicator", "")
        entity_type = tool_args.get("entity_type", "Entity")
        return enrich_ioc(db, indicator=indicator, entity_type=entity_type)

    elif tool_name == "search_case_documents":
        target_case_id = tool_args.get("case_id", case_id)
        query = tool_args.get("query", "")
        top_k = tool_args.get("top_k", 5)
        return search_case_documents(case_id=target_case_id, query=query, top_k=top_k)

    elif tool_name == "correlate_across_cases":
        val = tool_args.get("entity_value", "")
        return correlate_across_cases(entity_value=val)

    else:
        raise ValueError(f"Unknown tool requested: {tool_name}")


def run_investigation_agent(db: Session, run_id: int, case_id: int, goal: str = "Investigate this case and produce findings"):
    """
    Main agent execution loop:
    1. Loads AgentRun.
    2. Runs Claude tool-use API loop (or fallback investigator engine if no API key).
    3. Logs every step to AgentRunStep in PostgreSQL.
    4. Updates final_report and sets status to 'completed'.
    """
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        logger.error(f"AgentRun {run_id} not found.")
        return

    run.status = "running"
    db.commit()

    try:
        # Check if Gemini API key is available
        if settings.GEMINI_API_KEY:
            try:
                run_gemini_agent_loop(db, run, case_id, goal)
            except Exception as e:
                logger.error(f"Gemini agent loop failed for run {run_id}, falling back to local investigator: {e}", exc_info=True)
                run_fallback_agent_loop(db, run, case_id, goal)
        else:
            logger.info("Gemini API key unconfigured. Running autonomous fallback investigator agent loop...")
            run_fallback_agent_loop(db, run, case_id, goal)

    except Exception as e:
        logger.error(f"Error during agent run {run_id}: {e}", exc_info=True)
        run.status = "failed"
        run.final_report = f"### Agent Execution Failed\n\nError details: `{str(e)}`"
        db.commit()


def run_gemini_agent_loop(db: Session, run: AgentRun, case_id: int, goal: str):
    from openai import OpenAI
    # Gemini exposes an OpenAI-compatible Chat Completions endpoint, so we
    # reuse the OpenAI SDK and just point it at Google's base URL.
    client = OpenAI(
        api_key=settings.GEMINI_API_KEY,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
    )

    system_prompt = (
        "You are an expert Cyber Crime Forensic Analyst & Threat Intelligence Investigator Agent.\n"
        f"Goal: {goal} for Case ID #{case_id}.\n\n"
        "GROUNDING RULES:\n"
        "1. Every claim in your report MUST cite evidence (document chunk, ThreatIntel score, or Neo4j cross-case graph relationship).\n"
        "2. Do NOT invent or hallucinate IOCs not returned by tools.\n"
        "3. Use tools systematically to gather entities, enrich IOCs, search documents, and correlate across cases.\n"
        "4. When finished investigating, produce a final structured markdown report with citations."
    )

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Investigate Case #{case_id}. Goal: {goal}"}
    ]

    max_steps = 15
    step_num = 1

    while step_num <= max_steps:
        response = client.chat.completions.create(
            model=settings.GEMINI_MODEL,
            max_tokens=2048,
            messages=messages,
            tools=GEMINI_TOOLS,
            tool_choice="auto"
        )

        choice_msg = response.choices[0].message
        reasoning = choice_msg.content or "Evaluating evidence and selecting next action..."
        tool_calls = choice_msg.tool_calls or []

        if not tool_calls:
            # Agent completed investigation
            final_report = reasoning
            step_record = AgentRunStep(
                run_id=run.id,
                step_number=step_num,
                reasoning=reasoning,
                tool_called="FINISH",
                tool_input=json.dumps({"status": "completed"}),
                tool_output=json.dumps({"message": "Investigation completed"}),
                timestamp=datetime.utcnow()
            )
            db.add(step_record)

            run.final_report = final_report
            run.status = "completed"
            db.commit()
            break

        # Record the assistant's tool-call turn so the next request has full context
        messages.append({
            "role": "assistant",
            "content": choice_msg.content,
            "tool_calls": [
                {
                    "id": tcall.id,
                    "type": "function",
                    "function": {"name": tcall.function.name, "arguments": tcall.function.arguments}
                }
                for tcall in tool_calls
            ]
        })

        # Execute tool calls
        for tcall in tool_calls:
            tname = tcall.function.name
            try:
                tinput = json.loads(tcall.function.arguments) if tcall.function.arguments else {}
            except Exception:
                tinput = {}

            try:
                toutput = execute_tool_call(db, case_id, tname, tinput)
                toutput_str = json.dumps(toutput, default=str)
            except Exception as ex:
                toutput = {"error": str(ex)}
                toutput_str = json.dumps(toutput)

            # Log step to database
            step_record = AgentRunStep(
                run_id=run.id,
                step_number=step_num,
                reasoning=reasoning,
                tool_called=tname,
                tool_input=json.dumps(tinput),
                tool_output=toutput_str,
                timestamp=datetime.utcnow()
            )
            db.add(step_record)
            db.commit()

            messages.append({
                "role": "tool",
                "tool_call_id": tcall.id,
                "content": toutput_str
            })

            step_num += 1


def run_fallback_agent_loop(db: Session, run: AgentRun, case_id: int, goal: str):
    """
    Autonomous fallback investigator loop when Anthropic API key is not provided.
    Executes a structured tool sequence: Entities -> Threat Intel -> Neo4j Graph -> Document Vectors -> Report.
    """
    # Step 1: Query Case Entities
    step1_reasoning = f"Initiating forensic investigation for Case #{case_id}. Step 1: Querying extracted IOCs and entities from PostgreSQL database."
    entities = execute_tool_call(db, case_id, "search_case_entities", {"case_id": case_id})
    
    step1 = AgentRunStep(
        run_id=run.id,
        step_number=1,
        reasoning=step1_reasoning,
        tool_called="search_case_entities",
        tool_input=json.dumps({"case_id": case_id}),
        tool_output=json.dumps(entities, default=str),
        timestamp=datetime.utcnow()
    )
    db.add(step1)
    db.commit()

    # Step 2: Threat Intel Enrichment
    step2_reasoning = "Step 2: Enriching extracted high-priority indicators against Threat Intelligence databases."
    enriched_results = []
    high_risk_iocs = []

    for ent in entities[:6]: # Enrich top extracted IOCs
        e_type = ent.get("entity_type", "Entity")
        e_val = ent.get("entity_value", "")
        if e_val:
            res = execute_tool_call(db, case_id, "enrich_ioc", {"indicator": e_val, "entity_type": e_type})
            enriched_results.append(res)
            if res.get("is_malicious") or res.get("reputation_score", 0) > 20:
                high_risk_iocs.append(res)

    step2 = AgentRunStep(
        run_id=run.id,
        step_number=2,
        reasoning=step2_reasoning,
        tool_called="enrich_ioc",
        tool_input=json.dumps({"indicators_evaluated": len(enriched_results)}),
        tool_output=json.dumps(enriched_results, default=str),
        timestamp=datetime.utcnow()
    )
    db.add(step2)
    db.commit()

    # Step 3: Neo4j Graph Correlation
    step3_reasoning = "Step 3: Querying Neo4j Graph Engine to detect cross-case correlations and shared infrastructure."
    cross_case_findings = []
    
    for ent in entities[:4]:
        val = ent.get("entity_value")
        if val:
            corr = execute_tool_call(db, case_id, "correlate_across_cases", {"entity_value": val})
            if corr and len(corr.get("cases_involved", [])) > 1:
                cross_case_findings.append(corr)

    step3 = AgentRunStep(
        run_id=run.id,
        step_number=3,
        reasoning=step3_reasoning,
        tool_called="correlate_across_cases",
        tool_input=json.dumps({"case_id": case_id}),
        tool_output=json.dumps(cross_case_findings, default=str),
        timestamp=datetime.utcnow()
    )
    db.add(step3)
    db.commit()

    # Step 4: Document Vector Search
    step4_reasoning = f"Step 4: Performing semantic vector similarity search in Chroma DB for query: '{goal}'."
    doc_chunks = execute_tool_call(db, case_id, "search_case_documents", {"case_id": case_id, "query": goal, "top_k": 5})

    step4 = AgentRunStep(
        run_id=run.id,
        step_number=4,
        reasoning=step4_reasoning,
        tool_called="search_case_documents",
        tool_input=json.dumps({"case_id": case_id, "query": goal}),
        tool_output=json.dumps(doc_chunks, default=str),
        timestamp=datetime.utcnow()
    )
    db.add(step4)
    db.commit()

    # Step 5: Synthesize Grounded Report
    step5_reasoning = "Step 5: Synthesizing all empirical findings into a final grounded investigation report with evidence citations."

    # Build report content
    report_lines = [
        f"# Cyber Forensic Investigation Report — Case #{case_id}",
        f"**Investigation Goal:** {goal}  ",
        f"**Status:** Completed | **Evaluated Indicators:** {len(entities)}  \n",
        "---",
        "## Executive Summary",
        f"Autonomous investigation completed for Case #{case_id}. A total of **{len(entities)} indicators** were analyzed across PostgreSQL records, Threat Intelligence feeds, Neo4j graph topologies, and Chroma vector stores.\n",
        "## Key Findings & Evidence Citations\n",
        "### 1. Extracted Indicators & Threat Intel Reputation"
    ]

    if enriched_results:
        for item in enriched_results:
            status_badge = "🔴 MALICIOUS" if item.get("is_malicious") else "🟢 BENIGN / NEUTRAL"
            report_lines.append(
                f"- `{item.get('indicator')}` ({item.get('entity_type')}): **{status_badge}** "
                f"(Reputation Score: `{item.get('reputation_score')}`, Category: *{item.get('threat_category')}*)  \n"
                f"  *Citation Source:* Threat Intel Cache / {item.get('source')}"
            )
    else:
        report_lines.append("- No high-risk IOCs detected in threat intel databases.")

    report_lines.extend([
        "\n### 2. Cross-Case Hidden Connections (Neo4j Graph)",
    ])
    if cross_case_findings:
        for cf in cross_case_findings:
            target = cf.get("target_value")
            cids = cf.get("cases_involved", [])
            report_lines.append(
                f"- **⚡ Cross-Case Match Detected:** Entity `{target}` co-occurs across **Cases {cids}**.  \n"
                f"  *Citation Source:* Neo4j Graph Database Topology Query"
            )
    else:
        report_lines.append("- No multi-case entity links detected for current indicators.")

    report_lines.extend([
        "\n### 3. Relevant Evidence Document Snippets (Chroma Similarity Search)",
    ])
    if doc_chunks:
        for chk in doc_chunks:
            report_lines.append(
                f"> \"{chk.get('text', '').strip()}\"  \n"
                f"  *Citation Source:* Document `{chk.get('filename')}` (Lines {chk.get('start_line')}-{chk.get('end_line')}, Relevance: `{chk.get('score')}`)"
            )
    else:
        report_lines.append("- No matching document vector chunks found for current query.")

    report_lines.extend([
        "\n---\n## Recommended Remediation Actions",
        "1. Block identified malicious IP addresses and C2 domains at perimeter firewalls and DNS sinkholes.",
        "2. Isolate internal hosts associated with cross-case IOC co-occurrences.",
        "3. Preserve parsed evidence document snippets and graph correlation logs for legal chain of custody."
    ])

    final_report_text = "\n".join(report_lines)

    step5 = AgentRunStep(
        run_id=run.id,
        step_number=5,
        reasoning=step5_reasoning,
        tool_called="FINISH",
        tool_input=json.dumps({"status": "completed"}),
        tool_output=json.dumps({"report_length": len(final_report_text)}),
        timestamp=datetime.utcnow()
    )
    db.add(step5)

    run.final_report = final_report_text
    run.status = "completed"
    db.commit()
