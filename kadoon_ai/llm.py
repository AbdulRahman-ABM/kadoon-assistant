"""One place that creates the chat model. Switch providers with LLM_PROVIDER in .env."""
import os

from kadoon_ai import config  # noqa: F401  (importing it loads the .env file)


def get_llm(temperature: float = 0.0):
    """Return a chat model for the provider named in .env (gemini, groq or openai)."""
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"], temperature=temperature)

    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(model=os.environ["GROQ_MODEL"], temperature=temperature)

    if provider == "openai":
        from langchain_openai import ChatOpenAI  # needs: pip install langchain-openai

        return ChatOpenAI(model=os.environ["OPENAI_MODEL"], temperature=temperature)

    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")


def message_text(message) -> str:
    """Plain text of a model reply, whether .content is a string or a list of blocks."""
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        block.get("text", "")
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    )