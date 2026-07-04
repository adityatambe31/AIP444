from utils import load_database, search_products

MIN_SCORE = 0.30

def main():
    print("📦 Loading product database...")
    products = load_database()
    print(f"✅ Loaded {len(products)} products")
    print("🔍 Semantic Search Engine ready! (type 'quit' to exit)\n")

    while True:
        try:
            query = input("What are you looking for? ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            break

        if not query:
            continue
        if query.lower() in ("quit", "exit", "q"):
            print("👋 Goodbye!")
            break

        print(f"\n⏳ Searching for: '{query}'...")

        try:
            results = search_products(query, products, min_score=MIN_SCORE)
        except Exception as e:
            print(f"❌ Search error: {e}\n")
            continue

        if not results:
            print("❌ I'm sorry, we don't have anything like that in stock.\n")
            continue

        print(f"\n✅ Found {len(results)} match(es):")
        for i, product in enumerate(results, 1):
            rerank = product.get("rerank_score", 0)
            vector = product.get("vector_score", 0)
            title = product.get("title", "Unknown")
            price = product.get("price", 0)
            print(f"  {i}. [Rerank: {rerank:.2f} | Vector: {vector:.2f}] {title} - ${price}")
        print()

if __name__ == "__main__":
    main()