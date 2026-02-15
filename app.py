from tools.knowledge_base import setup_policy_db, ingest_policy

def seed():
    setup_policy_db()
    
    # RULE 1: FRAMEWORK PREFERENCE
    ingest_policy(
        category="data_engineering", 
        summary="Use Polars instead of Pandas for large datasets.",
        full_content="CONSTRAINT: All data processing tasks exceeding 1GB must use the 'polars' library. Pandas is forbidden for production pipelines due to memory overhead."
    )

    # RULE 2: SECURITY
    ingest_policy(
        category="security", 
        summary="Never hardcode API keys. Use os.getenv.",
        full_content="CONSTRAINT: Source code must never contain string literals resembling API keys. Always use os.getenv('KEY_NAME'). Violations will trigger CI/CD failure."
    )

    # RULE 3: DEVOPS
    ingest_policy(
        category="deployment", 
        summary="Use Docker, do not run raw Python scripts.",
        full_content="CONSTRAINT: All deliverables must include a Dockerfile. Raw .py script execution is deprecated in production."
    )

if __name__ == "__main__":
    seed()
    print("✅ Corporate Memory Seeded Successfully.")