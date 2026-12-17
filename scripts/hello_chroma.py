"""Tiny semantic-search demo. No shared words between question and answer."""
import chromadb

client = chromadb.Client()                      # in-memory, nothing saved to disk
collection = client.create_collection("hello")

collection.add(
    ids=["1", "2", "3"],
    documents=[
        "After a tooth extraction, avoid rinsing hard for the first 24 hours.",
        "Free shipping applies to orders above 200 SAR.",
        "The academy offers a diploma in spa management.",
    ],
)

results = collection.query(
    query_texts=["How do I clean my mouth after having a tooth pulled?"],
    n_results=1,
)
print(results["documents"][0][0])
print("distance:", results["distances"][0][0])