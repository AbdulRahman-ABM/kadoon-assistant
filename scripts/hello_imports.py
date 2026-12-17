"""Check that every package is installed and print its version."""
from importlib.metadata import version, PackageNotFoundError

PACKAGES = [
    "langgraph",
    "langchain",
    "langchain-core",
    "langchain-google-genai",
    "langchain-groq",
    "chromadb",
    "pydantic",
    "python-dotenv",
    "streamlit",
    "pytest",
]

for name in PACKAGES:
    try:
        print(f"OK    {name:26} {version(name)}")
    except PackageNotFoundError:
        print(f"MISSING {name}")