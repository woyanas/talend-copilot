# ⚡ Talend Copilot AI

Talend Copilot AI is an enterprise-grade AI-powered log analyzer designed to troubleshoot Talend, Hadoop, Hive, and Oracle-related data engineering failures instantly.

## 🚀 Features
- **AI-Powered Root Cause Classification**: Automatically categorizes errors into HDFS, Hive, Oracle, Network, or Configuration issues leveraging local/remote LLMs.
- **Persistent Analysis History**: View all previously analyzed logs securely stored in an embedded **PostgreSQL** database.
- **Enterprise Ready Mode Selection**:
  - ⚡ *Fast*: Rule-level engine (skips AI) for sub-second diagnosis.
  - 🧠 *Smart*: Default LLM-based troubleshooting for deeper analysis.
  - ☁️ *Pro*: Cloud-assisted or heavy-model execution for complex tracebacks.
- **Smart Result Highlighting**: View exactly what component failed and get an actionable step-by-step resolution.
- **Dockerized Environment**: Fully isolated environment ensuring easy updates and system reliability.

## 🛠️ Tech Stack
- **Frontend**: Vanilla HTML/JavaScript with modern CSS tokens, served over Nginx.
- **Backend**: Python 3.10 with FastAPI and Scikit-learn (TF-IDF Similarity Search).
- **Database**: PostgreSQL 15 via `psycopg2`.

## 📦 Installation & Setup

Ensure you have [Docker](https://docs.docker.com/engine/install/) and [Docker Compose](https://docs.docker.com/compose/install/) installed.

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd talend-copilot

# 2. Start the services
docker-compose up -d --build
```
This single command spins up the whole stack:
- `backend`: FastAPI server running on `:8000`
- `frontend`: Nginx providing UI on `http://localhost:3000`
- `db`: PostgreSQL handling storage under `pgdata` volume

## 📖 Usage
1. Open [`http://localhost:3000`](http://localhost:3000) in your browser.
2. Select your Preferred AI Mode (`Fast`, `Smart`, `Pro`).
3. Paste a broken Talend error log and click **Analyze**.
4. Read the highlighted rule hints and AI-recommended steps.
5. Move to the **History** tab to search and verify past errors.
