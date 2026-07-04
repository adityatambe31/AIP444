import os
import json
import requests
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
EMBEDDING_MODEL = "openai/text-embedding-3-small"
RERANK_MODEL = "cohere/rerank-v3.5"


def serialize_product(product: dict) -> str:
    """Convert a product dict into a clean, embeddable string."""
    tags = ", ".join(product.get("tags", []))
    return (
        f"Title: {product.get('title', '')} | "
        f"Category: {product.get('category', '')} | "
        f"Description: {product.get('description', '')} | "
        f"Tags: {tags} | "
        f"Brand: {product.get('brand', '')}"
    )


def dot_product(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute dot product of two vectors (= cosine similarity for normalized vectors)."""
    return sum(a * b for a, b in zip(vec_a, vec_b))


def get_embeddings(texts: list[str]) -> list[list[float]]:
    """Send a batch of texts to OpenRouter embedding API and return vectors."""
    response = requests.post(
        "https://openrouter.ai/api/v1/embeddings",
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": EMBEDDING_MODEL,
            "input": texts,
        },
        timeout=60,
    )
    if not response.ok:
        raise Exception(f"Embedding API error {response.status_code}: {response.text}")

    data = response.json()
    # Sort by index to ensure correct order
    sorted_data = sorted(data["data"], key=lambda x: x["index"])
    return [item["embedding"] for item in sorted_data]


def load_database() -> list[dict]:
    """Load products.json and vectors.tsv and attach embeddings to each product."""
    with open("products.json", "r", encoding="utf-8") as f:
        products = json.load(f)

    with open("vectors.tsv", "r", encoding="utf-8") as f:
        lines = f.read().strip().split("\n")

    products_with_embeddings = []
    for product, line in zip(products, lines):
        vector = [float(x) for x in line.split("\t")]
        product["embedding"] = vector
        products_with_embeddings.append(product)

    return products_with_embeddings


def rerank_results(query: str, candidates: list[dict], top_n: int = 5) -> list[dict]:
    """Rerank candidates using Cohere rerank-v3.5 cross-encoder."""
    documents = [serialize_product(p) for p in candidates]

    response = requests.post(
        "https://openrouter.ai/api/v1/rerank",
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": RERANK_MODEL,
            "query": query,
            "documents": documents,
            "top_n": top_n,
        },
        timeout=30,
    )

    if not response.ok:
        raise Exception(f"Rerank API error {response.status_code}: {response.text}")

    data = response.json()

    return [
        {**candidates[r["index"]], "rerank_score": r["relevance_score"]}
        for r in data["results"]
    ]


def search_products(
    query: str,
    products: list[dict],
    min_score: float = 0.35,
) -> list[dict]:
    """
    Semantic search with reranking.
    1. Embed the query
    2. Dot product against all products
    3. Filter below min_score
    4. Take top 20 candidates
    5. Rerank to get final top 5
    """
    # Step 1: Embed the query
    query_vector = get_embeddings([query])[0]

    # Step 2: Score all products
    scored = []
    for product in products:
        score = dot_product(query_vector, product["embedding"])
        scored.append({**product, "vector_score": score})

    # Step 3: Sort by score descending
    scored.sort(key=lambda x: x["vector_score"], reverse=True)

    # Step 4: Filter below threshold
    filtered = [p for p in scored if p["vector_score"] >= min_score]

    # Step 5: Take top 20 for reranking
    candidates = filtered[:20]

    if not candidates:
        return []

    # Step 6: Rerank and return top 5
    return rerank_results(query, candidates, top_n=5)