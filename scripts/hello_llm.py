"""Call the configured LLM once. Change LLM_PROVIDER in .env to swap providers."""
import os
from dotenv import load_dotenv

load_dotenv()  # reads the .env file in the project root


def get_llm():
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"], temperature=0)

    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=os.environ["GROQ_MODEL"], temperature=0)

    if provider == "openai":
        from langchain_openai import ChatOpenAI   # needs: pip install langchain-openai
        return ChatOpenAI(model=os.environ["OPENAI_MODEL"], temperature=0)

    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")


if __name__ == "__main__":
    llm = get_llm()
    reply = llm.invoke("Reply with exactly three words: setup is working")
    print("Provider:", os.getenv("LLM_PROVIDER"))
    print("Reply   :", reply.content)