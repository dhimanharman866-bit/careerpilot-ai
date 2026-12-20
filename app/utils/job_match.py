"""Deterministic skill coverage. Only terms present in the job enter the score."""
import re

SKILLS = """
Python|Java|JavaScript|TypeScript|C++|C#|Kotlin|Swift|Rust|Golang|PHP|Ruby|Scala|Dart|Bash
HTML|CSS|React|Angular|Vue|Svelte|Next.js|Node.js|Express.js|Tailwind CSS|Redux|GraphQL
Django|Flask|FastAPI|Spring Boot|.NET|Rails|REST APIs|Microservices|System design
SQL|PostgreSQL|MySQL|SQLite|MongoDB|Redis|Oracle|DynamoDB|Elasticsearch|Snowflake
AWS|Azure|Google Cloud|Docker|Kubernetes|Terraform|Linux|Git|GitHub Actions|Jenkins|CI/CD
Kafka|Spark|Airflow|Pandas|NumPy|Tableau|Power BI|Excel|PowerPoint|Data analysis|ETL
Machine learning|Deep learning|TensorFlow|PyTorch|Scikit-learn|NLP|LLMs|LangChain|RAG
Selenium|Playwright|Cypress|Pytest|Unit testing|Automated testing|Agile|Scrum|Jira
Figma|UX research|Prototyping|Wireframing|Product management|Project management|A/B testing
SEO|Google Analytics|Content marketing|Salesforce|CRM|Accounting|Financial modeling
Communication|Leadership|Problem solving|Teamwork|Collaboration|Stakeholder management
""".strip().replace("\n", "|").split("|")

ALIASES = {
    "TypeScript": ["TS"], "React": ["React.js", "ReactJS"],
    "Node.js": ["NodeJS", "Node JS"], "Next.js": ["NextJS"], "Vue": ["Vue.js", "VueJS"],
    "Express.js": ["ExpressJS"], "PostgreSQL": ["Postgres"], "Kubernetes": ["K8s"],
    "Google Cloud": ["GCP", "Google Cloud Platform"], "AWS": ["Amazon Web Services"],
    "Machine learning": ["ML"], "NLP": ["natural language processing"],
    "LLMs": ["LLM", "large language model", "large language models"],
    "REST APIs": ["REST API", "RESTful API", "RESTful APIs", "RESTful web services"],
    "CI/CD": ["CI CD", "continuous integration and continuous delivery"],
    "Problem solving": ["problem-solving"], "Tailwind CSS": ["Tailwind", "TailwindCSS"],
    "Power BI": ["PowerBI"], "C#": ["C sharp"], ".NET": ["dotnet"],
}


def pattern(names):
    terms = [re.escape(name).replace(r"\ ", r"\s+") for name in names]
    return re.compile(r"(?<!\w)(?:" + "|".join(terms) + r")(?![\w+#])", re.I)


CATALOG = {name: pattern([name, *ALIASES.get(name, [])]) for name in SKILLS}
# Avoid counting the extension in Node.js or React.js as a second skill.
CATALOG["JavaScript"] = re.compile(r"(?<![\w.])(?:javascript|js)(?!\w)", re.I)


def excerpt(text, match):
    start = max(0, match.start() - 48)
    end = min(len(text), match.end() + 60)
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")


def compare(description, resume, extra):
    job = " ".join(description.split())
    text = " ".join(resume.split())
    candidates = CATALOG.copy()
    for raw in extra:
        term = " ".join(raw.split())
        if term and not any(regex.fullmatch(term) for regex in candidates.values()):
            candidates[term] = pattern([term])

    found = []
    for name, regex in candidates.items():
        requirement = regex.search(job)
        if requirement:
            evidence = regex.search(text)
            found.append({
                "skill": name,
                "job_excerpt": excerpt(job, requirement),
                "resume_excerpt": excerpt(text, evidence) if evidence else None,
            })
    count = sum(item["resume_excerpt"] is not None for item in found)
    return {"skills": found, "matched": count,
            "coverage": round(count * 100 / len(found)) if found else None}
