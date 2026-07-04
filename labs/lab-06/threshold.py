"""
Run this ONCE after indexing to find your MIN_SIMILARITY_SCORE.
Compare scores for a good match vs a bad match query.
"""
from utils import get_embeddings, dot_product, load_database

def main():
    print("📦 Loading database...")
    products = load_database()
    print(f"✅ Loaded {len(products)} products\n")

    queries = [
        ("GOOD MATCH", "Nice smelling scent"),
        ("BAD MATCH",  "A textbook on quantum physics"),
    ]

    for label, query in queries:
        print(f"🔍 [{label}] Query: '{query}'")
        query_vec = get_embeddings([query])[0]

        scored = []
        for p in products:
            score = dot_product(query_vec, p["embedding"])
            scored.append((score, p["title"], p["category"]))

        scored.sort(reverse=True)
        print("  Top 3 matches:")
        for score, title, category in scored[:3]:
            print(f"    {score:.4f} — {title} ({category})")
        print()

    print("👆 Pick a MIN_SIMILARITY_SCORE between the good and bad match scores.")
    print("   A value around 0.35–0.45 usually works well.")

if __name__ == "__main__":
    main()