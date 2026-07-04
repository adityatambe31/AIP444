import json
import requests
from utils import serialize_product, get_embeddings

def main():
    # Step 1: Fetch products
    print("⬇️  Fetching products from DummyJSON...")
    response = requests.get("https://dummyjson.com/products?limit=200", timeout=30)
    data = response.json()
    products = data["products"]
    print(f"✅ Fetched {len(products)} products")

    # Step 2: Save products.json
    with open("products.json", "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2)
    print("✅ Saved products.json")

    # Step 3: Serialize products
    print("📝 Serializing products...")
    serialized = [serialize_product(p) for p in products]

    # Step 4: Embed all products in one batch
    print(f"🔢 Embedding {len(serialized)} products...")
    embeddings = get_embeddings(serialized)
    print(f"✅ Got {len(embeddings)} embeddings (dim={len(embeddings[0])})")

    # Step 5: Save vectors.tsv
    with open("vectors.tsv", "w", encoding="utf-8") as f:
        lines = []
        for vec in embeddings:
            lines.append("\t".join(str(v) for v in vec))
        f.write("\n".join(lines))
    print("✅ Saved vectors.tsv")

    # Step 6: Save metadata.tsv (for TensorFlow Projector)
    with open("metadata.tsv", "w", encoding="utf-8") as f:
        f.write("Title\tCategory\n")
        for p in products:
            title = p.get("title", "").replace("\t", " ").replace("\n", " ")
            category = p.get("category", "").replace("\t", " ").replace("\n", " ")
            f.write(f"{title}\t{category}\n")
    print("✅ Saved metadata.tsv")
    print("\n🎉 Indexing complete! Files: products.json, vectors.tsv, metadata.tsv")

if __name__ == "__main__":
    main()