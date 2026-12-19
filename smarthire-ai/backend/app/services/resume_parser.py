import io
import re
from pypdf import PdfReader

COMMON_TECH_SKILLS = [
    "Python", "Java", "C++", "C", "JavaScript", "TypeScript", "React", "Node.js",
    "FastAPI", "Django", "Flask", "SQL", "PostgreSQL", "MySQL", "MongoDB", "Docker",
    "Kubernetes", "AWS", "Git", "Linux", "PyTorch", "TensorFlow", "Scikit-Learn",
    "Pandas", "NumPy", "Machine Learning", "Deep Learning", "NLP", "LangChain",
    "LangGraph", "HTML", "CSS", "Tailwind CSS", "REST API", "GraphQL", "Redis",
]


def extract_text_from_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))
    if len(reader.pages) > 10:
        raise ValueError("PDF exceeds maximum allowed 10 pages.")
    chunks = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        chunks.append(txt)
    full_text = "\n".join(chunks).strip()
    if len(full_text) < 5:
        raise ValueError("Could not extract readable content from PDF.")
    return full_text[:25000]


def deterministic_skill_scan(text: str) -> list[str]:
    found = []
    for skill in COMMON_TECH_SKILLS:
        pattern = r"\b" + re.escape(skill) + r"\b"
        if re.search(pattern, text, flags=re.IGNORECASE):
            found.append(skill)
    return found
