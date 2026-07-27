import re
import spacy
from datetime import datetime
from typing import List, Dict, Any, Optional

# Pre-compiled regex patterns
IP_V4_PATTERN = re.compile(r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b')
IP_V6_PATTERN = re.compile(r'\b(?:[a-fA-F0-9]{1,4}:){7}[a-fA-F0-9]{1,4}\b')
EMAIL_PATTERN = re.compile(r'\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b')
URL_PATTERN = re.compile(r'https?://[a-zA-Z0-9\-._~:/?#\[\]@!$&\'()*+,;=%]+')
DOMAIN_PATTERN = re.compile(r'\b(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,63}\b')

# Hashes
HASH_MD5_PATTERN = re.compile(r'\b[a-fA-F0-9]{32}\b')
HASH_SHA1_PATTERN = re.compile(r'\b[a-fA-F0-9]{40}\b')
HASH_SHA256_PATTERN = re.compile(r'\b[a-fA-F0-9]{64}\b')

# Timestamps
TIMESTAMP_ISO_PATTERN = re.compile(r'\b(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\b')
TIMESTAMP_APACHE_PATTERN = re.compile(r'\[(\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2} [+-]\d{4})\]')
TIMESTAMP_SYSLOG_PATTERN = re.compile(r'\b([A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\b')

COMMON_EXTENSIONS = {
    '.png', '.jpg', '.jpeg', '.gif', '.pdf', '.docx', '.xlsx', '.csv',
    '.zip', '.tar', '.gz', '.log', '.txt', '.conf', '.json', '.xml',
    '.yaml', '.yml', '.exe', '.dll', '.bat', '.sh', '.py', '.js',
    '.css', '.html', '.ini', '.cfg', '.bak', '.sys', '.bin'
}

# Try loading spaCy model
nlp = None
try:
    nlp = spacy.load("en_core_web_sm")
except Exception:
    try:
        import subprocess
        import sys
        print("Downloading spaCy model 'en_core_web_sm'...")
        subprocess.check_call([sys.executable, "-m", "spacy", "download", "en_core_web_sm"])
        nlp = spacy.load("en_core_web_sm")
    except Exception as e:
        print(f"Warning: Failed to load or download spaCy model. NER features disabled. Error: {e}")


def is_valid_ipv4(ip: str) -> bool:
    parts = ip.split('.')
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(part) <= 255 for part in parts)
    except ValueError:
        return False


def clean_domain(domain: str) -> Optional[str]:
    # Check if it's actually an IPv4 address
    if IP_V4_PATTERN.match(domain):
        return None
        
    # Check if it has a file extension rather than domain suffix
    for ext in COMMON_EXTENSIONS:
        if domain.lower().endswith(ext):
            return None
            
    return domain


def parse_timestamp(text: str) -> Optional[datetime]:
    # Try ISO format
    iso_match = TIMESTAMP_ISO_PATTERN.search(text)
    if iso_match:
        val = iso_match.group(1).replace('T', ' ')
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M:%S.%f'):
            try:
                # strip timezone offset for simple datetime DB storage
                clean_val = val.split('+')[0].split('Z')[0].strip()
                return datetime.strptime(clean_val, fmt)
            except ValueError:
                continue

    # Try Apache format
    apache_match = TIMESTAMP_APACHE_PATTERN.search(text)
    if apache_match:
        val = apache_match.group(1)
        try:
            # e.g. "18/Jul/2026:20:42:15 +0530" -> strip timezone
            clean_val = val.split(' ')[0]
            return datetime.strptime(clean_val, '%d/%b/%Y:%H:%M:%S')
        except ValueError:
            pass

    # Try Syslog format
    syslog_match = TIMESTAMP_SYSLOG_PATTERN.search(text)
    if syslog_match:
        val = syslog_match.group(1)
        try:
            parsed = datetime.strptime(val, '%b %d %H:%M:%S')
            # Syslog usually lacks year, default to current year
            current_year = datetime.utcnow().year
            return parsed.replace(year=current_year)
        except ValueError:
            pass

    return None


def extract_entities_from_text(text: str) -> List[Dict[str, Any]]:
    """
    Extracts entities from a block of text or log contents.
    Returns list of dicts: {entity_type, entity_value, context_snippet, timestamp}
    """
    entities = []
    lines = text.splitlines()

    # To avoid duplicate extractions on the same line
    seen_values = set()

    for line_num, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
            
        line_timestamp = parse_timestamp(line)
        context = line[:500] # Limit snippet size to avoid huge text blocks

        # 1. Extract IPv4
        for ip in IP_V4_PATTERN.findall(line):
            if is_valid_ipv4(ip) and ip not in seen_values:
                entities.append({
                    "entity_type": "IP",
                    "entity_value": ip,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(ip)

        # 2. Extract IPv6
        for ip in IP_V6_PATTERN.findall(line):
            if ip not in seen_values:
                entities.append({
                    "entity_type": "IP",
                    "entity_value": ip,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(ip)

        # 3. Extract Emails
        for email in EMAIL_PATTERN.findall(line):
            if email not in seen_values:
                entities.append({
                    "entity_type": "Email",
                    "entity_value": email,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(email)

        # 4. Extract URLs
        for url in URL_PATTERN.findall(line):
            if url not in seen_values:
                entities.append({
                    "entity_type": "URL",
                    "entity_value": url,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(url)

        # 5. Extract Domains
        for dom in DOMAIN_PATTERN.findall(line):
            cleaned = clean_domain(dom)
            if cleaned and cleaned not in seen_values:
                entities.append({
                    "entity_type": "Domain",
                    "entity_value": cleaned,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(cleaned)

        # 6. Extract Hashes (SHA256, SHA1, MD5)
        for h in HASH_SHA256_PATTERN.findall(line):
            if h not in seen_values:
                entities.append({
                    "entity_type": "Hash",
                    "entity_value": h,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(h)

        for h in HASH_SHA1_PATTERN.findall(line):
            if h not in seen_values:
                entities.append({
                    "entity_type": "Hash",
                    "entity_value": h,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(h)

        for h in HASH_MD5_PATTERN.findall(line):
            if h not in seen_values:
                entities.append({
                    "entity_type": "Hash",
                    "entity_value": h,
                    "context_snippet": context,
                    "timestamp": line_timestamp
                })
                seen_values.add(h)

    # 7. spaCy NER for Person/Org (runs on the whole text or paragraph blocks)
    # spaCy is suited for narrative content. We'll run it if nlp is available
    if nlp and len(text.strip()) > 0:
        # To avoid passing extremely long log files through spaCy (which hurts performance),
        # we run NER on blocks only if the total length is reasonable, or we split it.
        # Here we process the text in blocks up to 50k characters.
        max_chunk = 50000
        chunks = [text[i:i+max_chunk] for i in range(0, len(text), max_chunk)]
        
        for chunk in chunks:
            doc = nlp(chunk)
            for ent in doc.ents:
                if ent.label_ in ("PERSON", "ORG"):
                    val = ent.text.strip()
                    # Filter out noise (single chars, purely numeric, or matches other IOC patterns)
                    if len(val) > 2 and not val.isdigit() and val not in seen_values:
                        etype = "Person" if ent.label_ == "PERSON" else "Organization"
                        # Search for a context snippet around the entity
                        start_char = max(0, ent.start_char - 100)
                        end_char = min(len(chunk), ent.end_char + 100)
                        snippet = chunk[start_char:end_char].strip().replace('\n', ' ')
                        
                        entities.append({
                            "entity_type": etype,
                            "entity_value": val,
                            "context_snippet": f"...{snippet}...",
                            "timestamp": None # Default to None as spaCy entities are typically not line-linked logs
                        })
                        seen_values.add(val)

    return entities
