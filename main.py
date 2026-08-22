import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from neo4j import GraphDatabase, exceptions
from dotenv import load_dotenv

# Load database credentials from .env file
load_dotenv()

COGNODB_URI = os.getenv("COGNODB_URI")
COGNODB_USER = os.getenv("COGNODB_USER")
COGNODB_PASSWORD = os.getenv("COGNODB_PASSWORD")

if not COGNODB_URI or not COGNODB_PASSWORD:
    raise RuntimeError("Missing COGNODB_URI or COGNODB_PASSWORD in .env file")

# Initialize official Neo4j driver (CognoDB compatible)
driver = GraphDatabase.driver(
    COGNODB_URI,
    auth=(COGNODB_USER or "cognodb", COGNODB_PASSWORD)
)

app = FastAPI(
    title="Wexa AI - Financial Fraud Ring Detector",
    description="Graph database backed detection engine for circular money laundering rings."
)

@app.get("/")
def serve_ui():
    """Serves the frontend dashboard."""
    if not os.path.exists("index.html"):
        raise HTTPException(status_code=404, detail="index.html not found.")
    return FileResponse("index.html")

@app.get("/api/fraud-rings")
def get_fraud_rings():
    query = """
    MATCH (a:Account)-[r:TRANSFERRED_TO]->(b:Account)
    RETURN a.id AS source, b.id AS target, r.amount AS amount
    LIMIT 10
    """
    
    try:
        with driver.session() as session:
            result = session.run(query).data()
            
            # THIS WILL PRINT DIRECTLY TO YOUR TERMINAL
            print("====================================")
            print("DATABASE RETURNED:", result)
            print("====================================")
            
            if not result:
                return {"nodes": [], "edges": []}
            
            nodes_dict = {}
            edges = []
            
            for record in result:
                src = record["source"]
                tgt = record["target"]
                amt = record["amount"]
                
                nodes_dict[src] = {"id": src, "label": f"Account {src}"}
                nodes_dict[tgt] = {"id": tgt, "label": f"Account {tgt}"}
                
                edges.append({"from": src, "to": tgt, "label": f"${amt:,.2f}"})
            
            return {
                "nodes": list(nodes_dict.values()),
                "edges": edges
            }
            
    except Exception as e:
        print(f"Error executing query: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.on_event("shutdown")
def shutdown_event():
    """Close driver connections on application shutdown."""
    driver.close()