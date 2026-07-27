# Platform Architecture & Data Flow

This document details the multi-tier design of the AI-Powered Cyber Crime Investigation & Threat Intelligence Platform.

## System Components

```mermaid
graph TD
    User([Investigator / Frontend]) -->|HTTPS / REST| API[FastAPI Backend]
    
    subgraph Storage & Data Tier
        API -->|SQL / ORM| Postgres[(PostgreSQL DB)]
        API -->|Cypher / Bolt| Neo4j[(Neo4j Graph DB)]
        API -->|HTTP / Embeddings| Chroma[(Chroma Vector DB)]
        API -->|File Writes| Storage[(Local File Storage)]
    end
    
    subgraph Intelligence & Processing Tier
        API -->|Regex / spaCy| Extract[IOC Extraction Service]
        API -->|HTTP API| VT[VirusTotal API]
        API -->|HTTP API| AbuseIP[AbuseIPDB API]
        API -->|Anthropic SDK| Claude[Claude LLM]
    end
```

## Data Ingestion & Entity Relationship Schema

### 1. Ingestion Pipeline
When evidence (syslog, emails, case reports) is uploaded:
1. File is saved under `storage/<case_id>/<filename>`.
2. Document metadata is registered in PostgreSQL.
3. Content is parsed line-by-line:
   - Regex matches IPs, domains, emails, URLs, MD5/SHA-256 hashes.
   - Text is run through **spaCy NER** to extract Person names and Organizations.
   - Line timestamps are parsed and indexed.
4. Results are stored in PostgreSQL under the `extracted_entities` table, referencing the source document ID.

### 2. Relational Database Schema (PostgreSQL)
- **`cases`**: Base container for an investigation.
- **`documents`**: References to raw files on disk.
- **`extracted_entities`**: The flat list of identified indicators.

### 3. Graph Database Schema (Neo4j)
To capture correlations, we represent extracted indicators as nodes:
- **Nodes**: `{IP}`, `{Domain}`, `{Hash}`, `{Email}`, `{Person}`, `{Organization}`, `{URL}`
- **Relationships**:
  - `(:IP)-[:COMMUNICATED_WITH]->(:IP)`
  - `(:IP|Domain|Hash|Email|Person|URL)-[:APPEARED_IN]->(:Case)`
  - `(:Email)-[:SENT_TO]->(:Email)`

### 4. Vector Database (Chroma)
Used for semantic context retrieval (RAG):
- Chunks of documents are embedded using an open-source model or OpenAI/Claude embeddings.
- Stored along with metadata links referencing `case_id`, `document_id`, and `line_number`.
