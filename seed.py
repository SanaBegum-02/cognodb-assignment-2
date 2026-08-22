import os
import random
from faker import Faker
from neo4j import GraphDatabase
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

URI = os.getenv("COGNODB_URI")
USER = os.getenv("COGNODB_USER")
PASSWORD = os.getenv("COGNODB_PASSWORD")

fake = Faker()

# Data Generation Settings
NUM_PEOPLE = 500
NUM_ACCOUNTS = 600
NUM_IPS = 200
NUM_TRANSACTIONS = 1200

def generate_data():
    print("Generating synthetic data...")
    people = [{"id": f"P{i}", "name": fake.name(), "risk_score": random.randint(1, 100)} for i in range(NUM_PEOPLE)]
    accounts = [{"id": f"A{i}", "type": random.choice(["Checking", "Savings", "Business"])} for i in range(NUM_ACCOUNTS)]
    ips = [{"address": fake.ipv4()} for _ in range(NUM_IPS)]
    
    # Ownership (Person -> HAS_ACCOUNT -> Account)
    ownerships = [{"person_id": random.choice(people)["id"], "account_id": acc["id"]} for acc in accounts]
    
    # Access Logs (Account -> ACCESSED_FROM -> IP)
    # We intentionally force some accounts to share IPs (simulating synthetic identities/botnets)
    access_logs = [{"account_id": random.choice(accounts)["id"], "ip_address": random.choice(ips)["address"]} for _ in range(NUM_ACCOUNTS * 2)]
    
    # Transactions (Account -> TRANSFERRED_TO -> Account)
    transactions = []
    for _ in range(NUM_TRANSACTIONS):
        src, dst = random.sample(accounts, 2)
        transactions.append({
            "src_id": src["id"], 
            "dst_id": dst["id"], 
            "amount": round(random.uniform(10, 5000), 2),
            "date": str(fake.date_this_year())
        })
        
    # INJECT A FRAUD RING (Circular transfer A -> B -> C -> D -> A)
    ring = random.sample(accounts, 4)
    for i in range(4):
        transactions.append({
            "src_id": ring[i]["id"],
            "dst_id": ring[(i + 1) % 4]["id"],
            "amount": 9999.99, # Suspiciously large identical amount
            "date": str(fake.date_this_year())
        })

    return people, accounts, ips, ownerships, access_logs, transactions


def seed_database():
    driver = GraphDatabase.driver(URI, auth=(USER, PASSWORD))
    people, accounts, ips, ownerships, access_logs, transactions = generate_data()
    
    with driver.session() as session:
        print("Clearing existing data...")
        session.run("MATCH (n) DETACH DELETE n")
        
        print("Inserting Nodes...")
        # Parameterized queries using UNWIND for batch inserts
        session.run("""
            UNWIND $batch AS row 
            CREATE (p:Person {id: row.id, name: row.name, risk_score: row.risk_score})
        """, batch=people)
        
        session.run("""
            UNWIND $batch AS row 
            CREATE (a:Account {id: row.id, type: row.type})
        """, batch=accounts)
        
        session.run("""
            UNWIND $batch AS row 
            CREATE (i:IPAddress {address: row.address})
        """, batch=ips)
        
        print("Inserting Relationships...")
        session.run("""
            UNWIND $batch AS row 
            MATCH (p:Person {id: row.person_id}), (a:Account {id: row.account_id})
            MERGE (p)-[:HAS_ACCOUNT]->(a)
        """, batch=ownerships)
        
        session.run("""
            UNWIND $batch AS row 
            MATCH (a:Account {id: row.account_id}), (i:IPAddress {address: row.ip_address})
            MERGE (a)-[:ACCESSED_FROM]->(i)
        """, batch=access_logs)
        
        session.run("""
            UNWIND $batch AS row 
            MATCH (src:Account {id: row.src_id}), (dst:Account {id: row.dst_id})
            CREATE (src)-[t:TRANSFERRED_TO {amount: row.amount, date: row.date}]->(dst)
        """, batch=transactions)
        
        print("Database seeded successfully!")
        
    driver.close()

if __name__ == "__main__":
    seed_database()