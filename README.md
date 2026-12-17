# ShopAssist AI

ShopAssist is a Streamlit customer-support app backed by SQLite and the Groq API.

## Run locally

Use Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set `GROQ_API_KEY` in a `.env` file next to `agent.py` (never commit that file), then start the app:

```powershell
streamlit run app.py
```

On first startup, the app creates the SQLite schema and adds the 200 starter customers, 600 orders, and 300
tickets only if the database has no customers, orders, or tickets. Later reruns or restarts preserve existing
records. To add missing starter records manually for local testing, run:

```powershell
python generate_data.py
```

The sample-data command is additive and safe to run more than once; it does not delete existing database records.
Set `SHOPEASE_DB` to use a different SQLite file, and `SHOPASSIST_MODEL` to override the default Groq model.

Run the local tests with:

```powershell
python -m unittest discover -s tests
```

## Streamlit Community Cloud

Deploy `app.py` with `requirements.txt` as the dependency file. In the app's **Settings > Secrets**, add:

```toml
GROQ_API_KEY = "your-groq-api-key"
```

Cloud SQLite storage is local to an app instance and is not durable shared storage. A fresh instance will seed
the starter dataset again; multiple instances can have separate database files. Use a managed persistent database
for production customer data. No database migration has been made.