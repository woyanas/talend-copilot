import os
import json
import time
import psycopg2
from datetime import datetime
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

def get_db_connection():
    return psycopg2.connect(os.getenv("DATABASE_URL", "postgresql://postgres:postgres@db:5432/talend_copilot"))

def init_db():
    for _ in range(5):
        try:
            conn = get_db_connection()
            c = conn.cursor()
            c.execute("""
                CREATE TABLE IF NOT EXISTS history_v2 (
                    id SERIAL PRIMARY KEY,
                    job_name TEXT,
                    job_id TEXT,
                    execution_id TEXT,
                    raw_log TEXT NOT NULL,
                    error_summary TEXT,
                    root_cause TEXT,
                    affected_component TEXT,
                    severity TEXT,
                    suggested_fix TEXT,
                    created_at TEXT NOT NULL
                )
            """)
            conn.commit()
            print("Postgres init_db success!")
            break
        except Exception as e:
            print(f"Error initializing Postgres, retrying... {e}")
            time.sleep(2)
        finally:
            if 'conn' in locals() and conn:
                conn.close()

def save_analysis(log_text: str, result: dict, job_name: str | None = None, job_id: str | None = None, exec_id: str | None = None):
    try:
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("""
            INSERT INTO history_v2 (
                job_name, job_id, execution_id, raw_log, error_summary,
                root_cause, affected_component, severity, suggested_fix, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            job_name, job_id, exec_id, log_text.strip(),
            result.get("error_summary", ""),
            result.get("root_cause", ""),
            result.get("affected_component", ""),
            result.get("severity", ""),
            json.dumps(result.get("suggested_fix", [])),
            datetime.utcnow().isoformat()
        ))
        conn.commit()
    except Exception as e:
        print(f"Postgres Save Error: {e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def get_history(limit: int = 100, search_query: str | None = None):
    try:
        conn = get_db_connection()
        c = conn.cursor()
        if search_query:
            query = "%" + search_query + "%"
            c.execute("""
                SELECT id, job_name, error_summary, root_cause, affected_component, severity, suggested_fix, created_at, raw_log
                FROM history_v2 
                WHERE job_name ILIKE %s OR raw_log ILIKE %s OR root_cause ILIKE %s
                ORDER BY id DESC LIMIT %s
            """, (query, query, query, limit))
        else:
            c.execute("""
                SELECT id, job_name, error_summary, root_cause, affected_component, severity, suggested_fix, created_at, raw_log
                FROM history_v2 ORDER BY id DESC LIMIT %s
            """, (limit,))
        rows = c.fetchall()
        
        return [
            {
                "id": r[0],
                "job_name": r[1],
                "error_summary": r[2],
                "root_cause": r[3],
                "affected_component": r[4],
                "severity": r[5],
                "suggested_fix": json.loads(r[6]) if r[6] else [],
                "created_at": r[7],
                "timestamp": r[7],
                "log_snippet": r[8][:300] if r[8] else "",
                "result": {
                    "error_summary": r[2],
                    "root_cause": r[3],
                    "suggested_fix": json.loads(r[6]) if r[6] else []
                }
            }
            for r in rows
        ]
    except Exception as e:
        print(f"Postgres Fetch Error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def find_similar_cases(current_log: str, limit: int = 3) -> list[dict]:
    try:
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT id, raw_log, error_summary, root_cause, suggested_fix, created_at FROM history_v2 ORDER BY id DESC LIMIT 500")
        rows = c.fetchall()
    except Exception as e:
        print(f"Postgres Similarity DB Error: {e}")
        return []
    finally:
        if 'conn' in locals() and conn:
            conn.close()

    if not rows:
        return []

    ids = []
    corpus = [current_log]
    results_map = {}
    
    for r in rows:
        ids.append(r[0])
        corpus.append(r[1])
        try:
            results_map[r[0]] = (
                r[2] or "Unknown",
                r[3] or "Unknown",
                json.loads(r[4]) if r[4] else [],
                r[5]
            )
        except:
            results_map[r[0]] = ("Unknown", "Unknown", [], r[5])

    if len(corpus) <= 1:
        return []

    try:
        vectorizer = TfidfVectorizer(stop_words='english', max_features=1000)
        tfidf_matrix = vectorizer.fit_transform(corpus)
        cosine_sims = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()
        
        scored = []
        for idx, score in enumerate(cosine_sims):
            if score >= 0.15:
                history_id = ids[idx]
                err_sum, cause, s_fix, timestamp = results_map[history_id]
                scored.append({
                    "timestamp": timestamp,
                    "error_summary": err_sum,
                    "root_cause": cause,
                    "suggested_fix": s_fix,
                    "similarity_score": round(float(score), 2)
                })
                
        scored.sort(key=lambda x: x["similarity_score"], reverse=True)
        seen_causes = set()
        unique_scored = []
        for s in scored:
            if s["root_cause"] not in seen_causes:
                seen_causes.add(s["root_cause"])
                unique_scored.append(s)
                
        return unique_scored[:limit]
    except Exception as e:
        print(f"TF-IDF Similarity Error: {str(e)}")
        return []
