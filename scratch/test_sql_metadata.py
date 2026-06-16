import os
import sqlite3
from llama_index.core import Settings, SQLDatabase
from llama_index.core.query_engine import NLSQLTableQueryEngine
from llama_index.llms.gemini import Gemini
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

# Init Embed Model
embed = HuggingFaceEmbedding(
    model_name="sentence-transformers/all-MiniLM-L6-v2",
    trust_remote_code=False,
    cache_folder=".hf_cache",
)
Settings.embed_model = embed

API_KEY = os.getenv("GEMINI_API_KEY")
llm = Gemini(model="models/gemini-2.5-flash-lite", api_key=API_KEY)
Settings.llm = llm

# Init SQL DB
from sqlalchemy import create_engine as sa_create_engine
sa_engine = sa_create_engine("sqlite:///data/crime.db")
sql_db = SQLDatabase(sa_engine, include_tables=["district_crimes"])

sql_engine = NLSQLTableQueryEngine(
    sql_database=sql_db,
    llm=llm,
    synthesize_response=True,
    verbose=True
)

resp = sql_engine.query("Which district has the highest total crimes?")
print("Response:", str(resp))
print("Metadata keys:", resp.metadata.keys())
if "sql_query" in resp.metadata:
    print("SQL Query:", resp.metadata["sql_query"])
