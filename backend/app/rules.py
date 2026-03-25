"""
Talend Copilot AI — rules.py v3.0
Context-aware rule engine:
  - Injects real HDFS paths, component names, error codes into suggestions
  - Returns structured dicts with commands[] and steps[] for rich rendering
  - Fast: pure Python, no I/O
"""
from __future__ import annotations
import re

_CATEGORY_ICON = {
    "data":        "📂",
    "network":     "🔌",
    "database":    "🗄️",
    "performance": "🧠",
    "code":        "🔍",
    "security":    "🔐",
    "dependency":  "📦",
    "job":         "🔗",
    "schema":      "📊",
}


# ─────────────────────────────────────────────────────
# Context extractors (fast regex, reused from ai.py)
# ─────────────────────────────────────────────────────

def _first(lst: list, fallback: str = "") -> str:
    return lst[0] if lst else fallback

def _extract_hdfs(log: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'hdfs://[^\s"\']+', log)))[:3]

def _extract_components(log: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'\b(t[A-Z][a-zA-Z]+(?:_\d+)?)\b', log)))[:5]

def _extract_jdbc(log: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'jdbc:[^\s"\']+', log)))[:2]

def _extract_ora(log: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'ORA-\d+', log)))

def _extract_caused_by(log: str) -> str:
    m = re.findall(r'Caused by:\s*(.+)', log)
    return m[0].strip()[:150] if m else ""


# ─────────────────────────────────────────────────────
# Context-aware hint builders
# Each function returns a hint dict or None (no match)
# ─────────────────────────────────────────────────────

def _hint_invalid_input(log: str, lower: str) -> dict | None:
    if "invalidinputexception" not in lower and "invalid input" not in lower:
        return None

    hdfs = _extract_hdfs(log)
    comps = _extract_components(log)
    path = _first(hdfs, "/path/to/input")
    comp = _first(comps, "tFileInput/tHDFSInput")

    commands = [f"hdfs dfs -ls {path}"]
    if len(hdfs) > 1:
        commands.append(f"hdfs dfs -ls {hdfs[1]}")
    commands.append(f"hdfs dfs -test -e {path} && echo 'EXISTS' || echo 'MISSING'")

    steps = [
        f"Run: `hdfs dfs -ls {path}` — verify directory and files exist",
        "Check if the 'temp' or staging folder was created by the upstream job",
        f"Open component `{comp}` in Talend Studio → verify input path and file format (CSV/Parquet/Avro)",
        "Confirm upstream job completed successfully (check Talend Job Conductor or cron logs)",
        "Validate file encoding and delimiter match the schema definition in tMap",
    ]

    return {
        "icon": "📂",
        "title": "Invalid Input — HDFS Path Issue",
        "detail": f"InvalidInputException on path: {path}. File may be missing, corrupt, or the format does not match the schema.",
        "category": "data",
        "commands": commands,
        "steps": steps,
    }


def _hint_connection_timeout(log: str, lower: str) -> dict | None:
    keywords = ["connection timed out", "connecttimeoutexception",
                "sockettimeoutexception", "read timed out"]
    if not any(k in lower for k in keywords):
        return None

    jdbc = _extract_jdbc(log)
    conn_str = _first(jdbc, "jdbc:<db>://<host>:<port>/<db>")
    # Extract host from JDBC if possible
    host_match = re.search(r'jdbc:\w+://([^/:]+)', conn_str)
    host = host_match.group(1) if host_match else "<db-host>"

    steps = [
        f"Run: `telnet {host} 1521` (or relevant port) to test raw TCP connectivity",
        f"Run: `ping {host}` to verify network route from the Talend server",
        "Check VPN/firewall rules — port 1521 (Oracle), 5432 (PG), 3306 (MySQL) must be open",
        f"Increase JDBC connection timeout in tJDBCConnection: connectTimeout=60000",
        "Check DB connection pool: if exhausted, increase maxPoolSize in job context variables",
        "Review DB server load: high CPU/memory on DB side also causes timeouts",
    ]

    return {
        "icon": "🔌",
        "title": "Connection Timeout",
        "detail": f"Network or JDBC timeout connecting to {host}. Host unreachable or DB overloaded.",
        "category": "network",
        "commands": [
            f"telnet {host} 1521",
            f"ping -c 4 {host}",
            "netstat -an | grep ESTABLISHED | grep 1521",
        ],
        "steps": steps,
    }


def _hint_sql_oracle(log: str, lower: str) -> dict | None:
    has_ora = bool(re.search(r'ORA-\d+', log))
    has_sql = "sqlexception" in lower or "java.sql.sqlexception" in lower
    if not (has_ora or has_sql):
        return None

    ora_codes = _extract_ora(log)
    comps = _extract_components(log)
    jdbc = _extract_jdbc(log)
    comp = _first(comps, "tJDBCInput/tOracleInput")

    # Map known ORA codes to explanation
    ora_help = {
        "ORA-00942": "table or view does not exist — check schema and object name",
        "ORA-01017": "invalid username/password — check DB credentials in context",
        "ORA-12899": "value too large for column — check data type widths in tMap",
        "ORA-00001": "unique constraint violated — check for duplicate key inserts",
        "ORA-01400": "cannot insert NULL — a NOT NULL column is receiving null data",
        "ORA-12541": "no listener — Oracle listener is down or port is wrong",
        "ORA-04031": "shared pool out of memory — contact DBA to flush shared pool",
    }
    ora_notes = []
    for code in ora_codes:
        if code in ora_help:
            ora_notes.append(f"{code}: {ora_help[code]}")
        else:
            ora_notes.append(code)

    steps = [
        f"Identify exact ORA code: {', '.join(ora_codes) if ora_codes else 'check stack trace'}",
    ]
    for note in ora_notes:
        steps.append(f"→ {note}")
    steps += [
        f"Open component `{comp}` → verify SQL query, schema prefix, and table name",
        "Run the SQL manually in SQL Developer / DBeaver to reproduce the error",
        f"Check DB credentials: {_first(jdbc, 'tJDBCConnection context variable')}",
        "Verify the Talend service account has SELECT/INSERT/UPDATE on the target table",
    ]

    return {
        "icon": "🗄️",
        "title": f"Oracle / SQL Error ({', '.join(ora_codes) if ora_codes else 'SQLException'})",
        "detail": f"Database exception in component `{comp}`. Codes: {', '.join(ora_codes) if ora_codes else 'check log'}.",
        "category": "database",
        "commands": [
            "-- Run in SQL*Plus or DBeaver:",
            f"SELECT * FROM user_tables WHERE table_name = '<TABLE_NAME>';",
            f"SELECT * FROM session_privs WHERE privilege LIKE '%TABLE%';",
        ],
        "steps": steps,
    }


def _hint_oom(log: str, lower: str) -> dict | None:
    keywords = ["java.lang.outofmemoryerror", "outofmemory", "gc overhead limit exceeded"]
    if not any(k in lower for k in keywords):
        return None

    comps = _extract_components(log)
    comp = _first(comps, "tMap/tJoin")

    return {
        "icon": "🧠",
        "title": "Out of Memory (JVM Heap Exhausted)",
        "detail": f"JVM ran out of heap memory, likely during a large data operation in `{comp}`.",
        "category": "performance",
        "commands": [
            "# In Talend Studio → Run → Advanced Settings:",
            "-Xms512m -Xmx4096m -XX:+UseG1GC",
            "# Check current heap usage:",
            "jmap -heap <talend-pid>",
        ],
        "steps": [
            f"Open Talend job → Run → Advanced tab → increase JVM heap: `-Xmx4096m`",
            f"In component `{comp}`: enable batch mode / reduce tMap buffer size",
            "Split large datasets: add tSampleRow or tBufferOutput to batch in chunks of 50k rows",
            "Add `System.gc()` call via tJava before heavy operations (use sparingly)",
            "Check source row count — if > 1M rows, redesign to use tBufferOutput + tFileOutputDelimited",
        ],
    }


def _hint_file_not_found(log: str, lower: str) -> dict | None:
    keywords = ["filenotfoundexception", "no such file or directory"]
    if not any(k in lower for k in keywords):
        return None

    hdfs = _extract_hdfs(log)
    path = _first(hdfs, "/path/to/missing/file")
    comps = _extract_components(log)
    comp = _first(comps, "tHDFSInput/tFileInput")

    return {
        "icon": "📂",
        "title": "File / Path Not Found",
        "detail": f"Path `{path}` not found. Upstream job may have failed to produce output.",
        "category": "data",
        "commands": [
            f"hdfs dfs -ls {path}",
            f"hdfs dfs -ls {'/'.join(path.rstrip('/').split('/')[:-1])}",
            f"hdfs dfs -test -e {path} && echo EXISTS || echo MISSING",
        ],
        "steps": [
            f"Run: `hdfs dfs -ls {path}` to confirm path",
            "Check upstream job status in Talend Job Conductor — it may have failed silently",
            f"Verify `{comp}` path configuration — check if date variable is wrong (e.g., wrong YYYYMMDD)",
            "Check HDFS quota: `hdfs dfs -count -q {path}` to verify space",
            "Verify HDFS replication factor: `hdfs fsck {path}` for block integrity",
        ],
    }


def _hint_npe(log: str, lower: str) -> dict | None:
    if "nullpointerexception" not in lower and "nullpointer" not in lower:
        return None

    comps = _extract_components(log)
    caused = _extract_caused_by(log)
    comp = _first(comps, "tMap")

    steps = [
        f"In component `{comp}`: add null check — `row.fieldName != null ? row.fieldName : \"\"`",
        "Enable 'Die on error' on all tMap components to surface exact null field",
        "Add tLogRow before the failing component to print and inspect each row",
        "Check source data: `hdfs dfs -cat <path> | head -20` to find null values",
    ]
    if caused:
        steps.insert(0, f"Caused by: `{caused}` — trace this class/method in the stack")

    return {
        "icon": "🔍",
        "title": "Null Pointer Exception",
        "detail": f"Null value reached component `{comp}`. Add null guards in tMap expression.",
        "category": "code",
        "commands": [
            "# In tMap expression editor, wrap nullable fields:",
            "row.field != null ? row.field : \"DEFAULT_VALUE\"",
            "# Or for numeric:",
            "row.amount != null ? row.amount : 0",
        ],
        "steps": steps,
    }


def _hint_permission(log: str, lower: str) -> dict | None:
    keywords = ["access denied", "permission denied", "authorizationexception"]
    if not any(k in lower for k in keywords):
        return None

    hdfs = _extract_hdfs(log)
    path = _first(hdfs, "/hdfs/path")

    return {
        "icon": "🔐",
        "title": "Authorization / Permission Denied",
        "detail": f"Service account lacks permission on `{path}`.",
        "category": "security",
        "commands": [
            f"hdfs dfs -ls -d {path}",
            f"hdfs dfs -getfacl {path}",
            "klist -v  # check Kerberos ticket validity",
            f"sudo -u <hdfs-user> hdfs dfs -chmod 775 {path}",
        ],
        "steps": [
            f"Run: `hdfs dfs -ls -d {path}` — check owner and rwx permissions",
            "Run: `klist -v` to verify Kerberos ticket is not expired",
            "Run: `kinit -kt /path/to/keytab service_account@REALM` to renew ticket",
            f"Ask HDFS admin to run: `hdfs dfs -chmod 775 {path}` or `setfacl -m user:svc_account:rwx {path}`",
            "Check: is the Talend job running as the correct Linux user (not root)?",
        ],
    }


def _hint_missing_jar(log: str, lower: str) -> dict | None:
    if "classnotfoundexception" not in lower and "noclassdeffounderror" not in lower:
        return None

    # Extract class name
    cls_match = re.search(r'(?:ClassNotFoundException|NoClassDefFoundError):\s*([\w./]+)', log)
    cls_name = cls_match.group(1) if cls_match else "<ClassName>"

    return {
        "icon": "📦",
        "title": f"Missing JAR — {cls_name.split('.')[-1]}",
        "detail": f"Class `{cls_name}` not found. A required JAR is missing from the classpath.",
        "category": "dependency",
        "commands": [
            f"find / -name '*.jar' 2>/dev/null | xargs grep -l '{cls_name.split('.')[-1]}' 2>/dev/null",
            "# In Talend Studio: Job → Job Settings → Extra Libraries",
        ],
        "steps": [
            f"Search for JAR containing `{cls_name}` using Maven: `mvn dependency:resolve`",
            "In Talend Studio → Job Settings → Extra Libraries → add the missing JAR",
            "Check Talend module repository → Modules → verify all required modules are installed",
            "If using custom JDBC driver: confirm correct version is in /lib or Talend classpath",
            "Re-export the job with 'Include dependencies' ticked if deploying to server",
        ],
    }


def _hint_trun_job(log: str, lower: str) -> dict | None:
    if "trunjob" not in lower and "childJobException" not in log:
        return None

    comps = _extract_components(log)
    trunjob_comps = [c for c in comps if "tRunJob" in c or "tRunJob" in c]
    comp = _first(trunjob_comps if trunjob_comps else comps, "tRunJob_1")

    return {
        "icon": "🔗",
        "title": f"Child Job Failure ({comp})",
        "detail": f"Sub-job called by `{comp}` failed. The parent job is reporting its error — investigate the child first.",
        "category": "job",
        "commands": [
            "# Open child job in Talend Studio and run it standalone",
            "# Check Talend Job Conductor logs for the child job run",
        ],
        "steps": [
            f"Identify the child job name in `{comp}` component settings",
            "Run the child job standalone in Talend Studio to reproduce the error",
            "Check the child job's own log output (not the parent's)",
            "Verify context parameters passed to the child via tRunJob are correct",
            "Check 'Die on child error' checkbox on tRunJob — may be suppressing errors silently",
        ],
    }


def _hint_schema_mismatch(log: str, lower: str) -> dict | None:
    keywords = ["schema mismatch", "column count", "wrong number of columns", "incompatible types"]
    if not any(k in lower for k in keywords):
        return None

    comps = _extract_components(log)
    comp = _first(comps, "tMap/tDBOutput")
    hdfs = _extract_hdfs(log)
    path = _first(hdfs, "")

    steps = [
        f"Open `{comp}` → check source and target schema columns are aligned",
        "Right-click the component → Sync columns → fetch updated schema from DB/file",
        "Compare source and target column counts: source may have extra/missing column",
        "Check for data type mismatch: e.g., VARCHAR(50) receiving 100+ char string",
    ]
    if path:
        steps.append(f"Inspect source file: `hdfs dfs -cat {path} | head -5` to count columns")

    return {
        "icon": "📊",
        "title": "Schema Mismatch",
        "detail": f"Column count or data type mismatch in `{comp}`. Source and target schemas are out of sync.",
        "category": "schema",
        "commands": [
            "# In Talend Studio: right-click component → Sync Columns / Guess Schema",
        ],
        "steps": steps,
    }


def _hint_kerberos(log: str, lower: str) -> dict | None:
    if not any(k in lower for k in ["kerberos", "sasl", "gss"]):
        return None

    return {
        "icon": "🔐",
        "title": "Kerberos Authentication Failure",
        "detail": "Kerberos ticket expired or keytab misconfigured. All HDFS/Hive/HBase calls will fail.",
        "category": "security",
        "commands": [
            "klist -v  # check current ticket and expiry",
            "kinit -kt /path/to/service.keytab service_account@REALM",
            "klist -v  # verify new ticket issued",
        ],
        "steps": [
            "Run `klist -v` — check if ticket is expired (look at 'Expires' timestamp)",
            "Renew: `kinit -kt /etc/security/keytabs/service_account.keytab service_account@REALM`",
            "Verify keytab file: `klist -kt /etc/security/keytabs/service_account.keytab`",
            "Check Talend job context: `hadoop.security.authentication=kerberos` must be set",
            "If using Kerberos in Docker: mount keytab file and set KRB5_CONFIG env variable",
        ],
    }


def _hint_deadlock(log: str, lower: str) -> dict | None:
    if "deadlock" not in lower:
        return None

    comps = _extract_components(log)
    comp = _first(comps, "tDBOutput/tJDBCOutput")
    jdbc = _extract_jdbc(log)

    return {
        "icon": "🗄️",
        "title": "Database Deadlock Detected",
        "detail": f"Concurrent writes in `{comp}` caused a DB deadlock. Transactions are competing for the same rows.",
        "category": "database",
        "commands": [
            "-- Oracle: find blocking sessions:",
            "SELECT blocking_session, sid, serial#, wait_class, seconds_in_wait FROM v$session WHERE blocking_session IS NOT NULL;",
            "-- Kill blocker: ALTER SYSTEM KILL SESSION 'sid,serial#' IMMEDIATE;",
        ],
        "steps": [
            f"Add retry logic in `{comp}` → catch SQLException ORA-00060 → retry after 2s",
            "Reduce transaction batch size — commit more frequently (every 1000 rows vs 10000)",
            "Check if parallel Talend jobs are writing to the same table simultaneously",
            "Add table-level lock before bulk insert: `LOCK TABLE target_table IN EXCLUSIVE MODE`",
            "Coordinate with DBA to check active sessions and blocking queries",
        ],
    }


# ─────────────────────────────────────────────────────
# Dispatcher — runs all hint builders
# ─────────────────────────────────────────────────────

_HINT_BUILDERS = [
    _hint_invalid_input,
    _hint_connection_timeout,
    _hint_sql_oracle,
    _hint_oom,
    _hint_file_not_found,
    _hint_npe,
    _hint_permission,
    _hint_missing_jar,
    _hint_trun_job,
    _hint_schema_mismatch,
    _hint_kerberos,
    _hint_deadlock,
]


def get_rule_suggestions(log_text: str) -> list[dict]:
    """
    Context-aware rule engine.
    Each matched rule returns:
      { icon, title, detail, category, commands[], steps[] }
    Fast: pure regex, no I/O, <1ms.
    """
    lower = log_text.lower()
    results: list[dict] = []

    for builder in _HINT_BUILDERS:
        try:
            hint = builder(log_text, lower)
            if hint is not None:
                results.append(hint)
        except Exception:
            pass  # rule engine must never crash

    return results
