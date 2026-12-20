"""Public-facing professional bio for the digital twin.

Everything in this file is already public (GitHub, LinkedIn, CV). Anything
that is not listed here is deliberately unknown: the twin is expected to say
"I don't have that" rather than invent an answer, so do not pad this file to
make the demo look smarter.
"""

PROFILE = {
    "name": "Mohamed Ayman Elzoka",
    "headline": "AI engineer and teaching assistant working on LLM, RAG and agentic systems in Python",
    "role": "Teaching Assistant at May University in Cairo (Faculty of Computers and AI)",
    "location": "Egypt",
    "education": (
        "Master's student in Artificial Intelligence at Banha University; "
        "computer science graduate"
    ),
    "teaching": (
        "Teaches Python and AI labs, supervises machine learning and data science "
        "student projects, and mentors instructors on the MCIT training programmes "
        "DEPI and DECI"
    ),
    "skills": [
        "Python",
        "SQL",
        "PyTorch",
        "TensorFlow",
        "FastAPI",
        "LangChain and LangGraph",
        "ChromaDB and Qdrant",
        "Docker",
        "Power BI",
    ],
    "projects": [
        "FinRAG - agentic retrieval over financial documents with a QLoRA fine-tuned LLaMA 3, LangGraph and ChromaDB",
        "DEPI AI Mentor - an eight-agent LangGraph workflow that mentors instructors",
        "WhatsApp RAG assistant - Qdrant retrieval served through FastAPI in Docker",
        "Power BI dashboard over 74,000 UAE property listings",
    ],
    "experience": (
        "Two years of hands-on AI and machine learning work, including an NLP "
        "internship building Egyptian Arabic to English translation models and "
        "data pipelines"
    ),
    "languages": "Arabic (native), English (conversational)",
    "links": [
        "GitHub: https://github.com/MohamedElzoka",
        "Email: mohamedaymanzoka6@gmail.com",
    ],
}

# Flat, addressable view of the profile. The lookup tool can only reach these
# keys, and the JSON schema enum is generated from them at import time so the
# model cannot ask for a field the data layer does not own.
FACTS = {
    "name": PROFILE["name"],
    "headline": PROFILE["headline"],
    "role": PROFILE["role"],
    "location": PROFILE["location"],
    "education": PROFILE["education"],
    "teaching": PROFILE["teaching"],
    "skills": PROFILE["skills"],
    "projects": PROFILE["projects"],
    "experience": PROFILE["experience"],
    "languages": PROFILE["languages"],
    "links": PROFILE["links"],
}
