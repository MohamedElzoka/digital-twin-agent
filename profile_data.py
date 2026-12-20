"""The profile the twin is allowed to talk about.

Everything here is already public on my cv, github or linkedin. Anything that
is not here is meant to stay unknown: if the twin is asked for it, it should
say it does not have it. So do not add fields just to make the demo look
clever.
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

# a flat view of the same facts. the tool can only reach these keys, and the
# test suite checks that the schema enum lists exactly them, so the model
# cannot ask for a field that does not exist.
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
