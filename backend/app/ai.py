"""
Talend Copilot AI — ai.py v3.0
Improvements:
  - Safe JSON parsing with regex extraction fallback
  - Strict prompt that enforces JSON-only output
  - Mode routing: fast / smart / pro
  - Robust error handling (never crashes)
  - Optimised Ollama call (low temperature, capped tokens)
"""
import re
import json
import requests
from app.database import find_similar_cases

# ── Ollama endpoint ──────────────────────────
OLLAMA_URL = "http://host.docker.internal:11434/api/generate"

# ── Model registry ───────────────────────────
MODELS = {
    "fast":  None,                          # Rule-engine only, no LLM call
    "smart": "llama3:latest",               # Local model (slow on CPU)
    "pro":   "deepseek-v3.1:671b-cloud",    # Cloud model (fast)
}

# ── Limits ───────────────────────────────────
MAX_CHARS   = 2500   # chars sent to LLM
MAX_TOKENS  = 600    # tokens — enough for command-rich output
LLM_TIMEOUT = 30    # seconds


# ════════════════════════════════════════════
# 1. Log pre-processing
# ════════════════════════════════════════════

def extract_error_lines(log: str) -> str:
    """Keep only lines that contain error-related keywords."""
    keywords = ["Exception", "Error", "FAILED", "Caused by",
                "ERROR", "WARN", "Failed", "Exception in thread"]
    lines = log.split("\n")
    filtered = [l for l in lines if any(k in l for k in keywords)]
    return "\n".join(filtered)


def preprocess_log(log: str) -> str:
    """Filter to error lines, fall back to full log, then truncate."""
    filtered = extract_error_lines(log)
    if not filtered.strip():
        filtered = log          # fallback: use full log
    return filtered[:MAX_CHARS]


# ════════════════════════════════════════════
# 2. Structured context extraction (regex)
# ════════════════════════════════════════════

def extract_context(log: str) -> dict:
    ctx: dict = {}

    components = re.findall(r'\b(t[A-Z][a-zA-Z]+(?:_\d+)?)\b', log)
    if components:
        ctx["talend_components"] = list(dict.fromkeys(components))[:5]

    exceptions = re.findall(r'\b(\w+(?:Exception|Error))\b', log)
    if exceptions:
        ctx["error_types"] = list(dict.fromkeys(exceptions))[:5]

    hdfs = re.findall(r'hdfs://[^\s"\']+', log)
    if hdfs:
        ctx["hdfs_paths"] = list(dict.fromkeys(hdfs))[:3]

    jdbc = re.findall(r'jdbc:[^\s"\']+', log)
    if jdbc:
        ctx["jdbc_connections"] = list(dict.fromkeys(jdbc))[:2]

    ora = re.findall(r'ORA-\d+', log)
    if ora:
        ctx["oracle_errors"] = list(dict.fromkeys(ora))

    caused = re.findall(r'Caused by:\s*(.+)', log)
    if caused:
        ctx["caused_by"] = caused[0].strip()[:120]

    return ctx


# ════════════════════════════════════════════
# 3. Prompt builder — Expert-level, command-rich
# ════════════════════════════════════════════

def build_prompt(filtered_log: str, context: dict) -> str:
    # Build rich context block with all extracted artifacts
    ctx_lines = []
    if context.get("talend_components"):
        ctx_lines.append(f"- Talend components in log: {', '.join(context['talend_components'])}")
    if context.get("error_types"):
        ctx_lines.append(f"- Exception types: {', '.join(context['error_types'])}")
    if context.get("hdfs_paths"):
        ctx_lines.append(f"- HDFS paths referenced: {', '.join(context['hdfs_paths'])}")
    if context.get("jdbc_connections"):
        ctx_lines.append(f"- JDBC connections: {', '.join(context['jdbc_connections'])}")
    if context.get("oracle_errors"):
        ctx_lines.append(f"- Oracle error codes: {', '.join(context['oracle_errors'])}")
    if context.get("caused_by"):
        ctx_lines.append(f"- Root cause line: {context['caused_by']}")
    ctx_block = "\n".join(ctx_lines) if ctx_lines else "None detected."

    # Build concrete examples from context so suggestions include real paths/components
    hdfs_example = context['hdfs_paths'][0] if context.get('hdfs_paths') else '/hdfs/path/to/data'
    comp_example = context['talend_components'][0] if context.get('talend_components') else 'tComponent_1'
    ora_example  = context['oracle_errors'][0] if context.get('oracle_errors') else ''

    return (
        "You are a Talend ETL expert specialized in debugging Hadoop, Hive, Spark, and distributed job failures.\n\n"
        
        "Your task is to analyze Talend job logs and return ONLY valid JSON.\n\n"

        "STRICT RULES:\n"
        "- Output MUST be valid JSON\n"
        "- NO explanation outside JSON\n"
        "- NO markdown\n"
        "- NO additional text\n"
        "- Always extract MOST RELEVANT ERROR (ignore INFO logs)\n"
        "- If no error found, explicitly say 'NO_ERROR_FOUND' in the root_cause.\n"
        "- If log is incomplete, explicitly say 'INCOMPLETE_LOG' in the root_cause.\n"
        "- DO NOT guess missing information; ONLY use information explicitly present in the log.\n"
        "- If HISTORICAL CONTEXT is provided, explicitly mention 'This issue is similar to a previous case' in the root_cause.\n\n"

        "RULES FOR YOUR RESPONSE:\n"
        "1. error_type: Must be exactly one of: HDFS_ERROR, HIVE_ERROR, ORACLE_ERROR, TALEND_CONFIG, NETWORK_INFRA_ERROR, UNKNOWN\n"
        "2. suggested_fix: exactly 3 items, each starting with a runnable command or a precise action (not generic advice)\n"
        f"   - Reference the actual component ({comp_example}), real path ({hdfs_example}), or specific error\n"
        f"   {'- For ORA errors: include the ORA code and what it means' + chr(10) if ora_example else ''}"
        "3. next_action: 3 immediate shell/SQL commands an engineer can run RIGHT NOW to debug\n"
        "4. confidence: 'HIGH', 'MEDIUM', 'LOW' (Boost to HIGH if error matches past similar case)\n"
        "5. evidence: Extract exact log lines (substrings) that support the root cause\n"
        "6. severity: HIGH (job failed), MEDIUM (partial failure), LOW (warning)\n\n"

        "REQUIRED JSON FORMAT (copy these exact keys):\n"
        "{\n"
        '  "error_summary": "<one-line: what failed and where>",\n'
        '  "error_type": "HDFS_ERROR|HIVE_ERROR|ORACLE_ERROR|TALEND_CONFIG|NETWORK_INFRA_ERROR|UNKNOWN",\n'
        '  "root_cause": "<2-3 sentences: exception class, component, exact technical reason, or NO_ERROR_FOUND>",\n'
        '  "suggested_fix": ["Step 1: ...", "Step 2: ...", "Step 3: ..."],\n'
        '  "severity": "LOW|MEDIUM|HIGH",\n'
        '  "confidence": "LOW|MEDIUM|HIGH",\n'
        '  "affected_component": "<exact component name from log>",\n'
        '  "evidence": ["<exact matching log line 1>"],\n'
        '  "next_action": ["<runnable shell/SQL command 1>"]\n'
        "}\n\n"

        f"EXTRACTED CONTEXT:\n{ctx_block}\n\n"
        f"LOG (filtered to error lines):\n{filtered_log}"
    )


# ════════════════════════════════════════════
# 4. Safe JSON parser
# ════════════════════════════════════════════

def safe_parse_json(raw: str) -> dict | None:
    """
    Try three strategies to extract valid JSON:
      1. Direct json.loads
      2. Strip markdown code fences then retry
      3. Regex: find first {...} block spanning multiple lines
    Returns None if all fail.
    """
    # Strategy 1 — direct
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Strategy 2 — strip code fences
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.IGNORECASE)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Strategy 3 — find first {...} block
    match = re.search(r'\{[\s\S]*\}', raw)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def fallback_response(context: dict, raw: str = "", reason: str = "") -> dict:
    """Always returns a structurally valid response when AI parsing fails."""
    component = (context.get("talend_components") or ["Unknown"])[0]
    error_type = (context.get("error_types") or ["unknown error"])[0]
    return {
        "error_summary": f"AI could not be parsed – rule engine identified: {error_type}",
        "error_type": "UNKNOWN",
        "root_cause": reason or "Model returned non-JSON output. See raw_output for details.",
        "confidence": "LOW",
        "evidence": [],
        "suggested_fix": [
            "Review the raw AI output in the collapsible section below",
            "Retry the analysis — transient model issues sometimes resolve",
            "Switch to Pro Mode (cloud model) for more reliable JSON output",
        ],
        "severity": "UNKNOWN",
        "affected_component": component,
        "extracted_context": context,
        "raw_output": raw,
    }


# ════════════════════════════════════════════
# 5. Ollama LLM call
# ════════════════════════════════════════════

def call_llm(model: str, prompt: str) -> dict:
    """
    Call Ollama, parse response safely.
    Returns a structured dict — NEVER raises.
    """
    context: dict = {}   # will be set by caller via extracted_context injection

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.05,   # very deterministic → better JSON
                    "num_predict": MAX_TOKENS,
                    "stop": ["\n\n\n"],     # stop at triple newline (safety)
                },
            },
            timeout=LLM_TIMEOUT,
        )
        resp.raise_for_status()

        raw = resp.json().get("response", "").strip()
        parsed = safe_parse_json(raw)

        if parsed is not None:
            return {"_status": "ok", "_raw": raw, "_parsed": parsed}
        else:
            return {
                "_status": "parse_fail",
                "_raw": raw,
                "_reason": "All JSON extraction strategies failed",
            }

    except requests.exceptions.Timeout:
        return {
            "_status": "timeout",
            "_raw": "",
            "_reason": (
                f"LLM '{model}' timed out after {LLM_TIMEOUT}s. "
                "Use Pro Mode (cloud) or reduce log size."
            ),
        }
    except requests.exceptions.RequestException as exc:
        return {
            "_status": "connection_error",
            "_raw": "",
            "_reason": str(exc),
        }


# ════════════════════════════════════════════
# 6. Main entry point (called by main.py)
# ════════════════════════════════════════════

def analyze_log(log_text: str, mode: str = "pro") -> dict:
    """
    mode:
      "fast"  → skip LLM, return empty AI result (rule engine handles it upstream)
      "smart" → local llama3 (slow)
      "pro"   → cloud model (fast, default)
    """
    context = extract_context(log_text)
    processed = preprocess_log(log_text)
    
    # Check history for learning features using TF-IDF string similarity
    similar_cases = find_similar_cases(log_text, limit=3)

    # Fast mode: no LLM
    if mode == "fast":
        return {
            "error_summary": "Fast Mode — AI analysis skipped",
            "error_type": "UNKNOWN",
            "root_cause": "Rule engine results shown above. Enable Smart or Pro mode for AI analysis.",
            "confidence": "UNKNOWN",
            "evidence": [],
            "suggested_fix": ["Check Quick Diagnostics section above for rule-based hints"],
            "severity": "UNKNOWN",
            "affected_component": (context.get("talend_components") or ["Unknown"])[0],
            "extracted_context": context,
            "similar_cases": similar_cases,
            "ai_mode": "fast",
        }

    model = MODELS.get(mode) or MODELS["pro"]   # guard: never None
    
    # Inject history into the prompt to enable the learning system
    prompt = build_prompt(processed, context)
    if similar_cases:
        hist_block = "\n".join([
            f"- Case from {c['timestamp']}: {c['error_summary']} -> Fix: {c['suggested_fix'][0] if c['suggested_fix'] else 'N/A'}"
            for c in similar_cases
        ])
        prompt += f"\n\nHISTORICAL CONTEXT (SIMILAR CASES):\n{hist_block}\nInstruction: You MUST notice this similarity, boost your confidence to HIGH, and suggest reusing the historic fix if applicable.\n"
        
    llm_result = call_llm(model, prompt)

    status = llm_result["_status"]

    if status == "ok":
        parsed = llm_result["_parsed"]
        parsed["extracted_context"] = context
        parsed["ai_mode"] = mode
        # Ensure all required keys always present
        parsed.setdefault("error_summary", "Analysis complete")
        parsed.setdefault("error_type", "UNKNOWN")
        parsed.setdefault("root_cause", "See suggested_fix")
        parsed.setdefault("confidence", "UNKNOWN")
        parsed.setdefault("evidence", [])
        parsed.setdefault("suggested_fix", [])
        parsed.setdefault("next_action", [])
        parsed.setdefault("severity", "UNKNOWN")
        parsed.setdefault("affected_component", "Unknown")
        parsed["similar_cases"] = similar_cases
        return parsed

    # All non-OK paths → structured fallback
    fb = fallback_response(context, raw=llm_result.get("_raw", ""),
                           reason=llm_result.get("_reason", ""))
    fb["ai_mode"] = mode
    fb["similar_cases"] = similar_cases

    if status == "timeout":
        fb["error_summary"] = "AI Timeout — showing rule-based results"
        fb["severity"] = "LOW"

    if status == "connection_error":
        fb["error_summary"] = "AI Unavailable — showing rule-based results"
        fb["suggested_fix"] = [
            f"Check Ollama is running on port 11434 with model '{model}'",
            f"Run: ollama pull {model}",
            "Verify Docker extra_hosts: host.docker.internal → host-gateway",
        ]

    return fb