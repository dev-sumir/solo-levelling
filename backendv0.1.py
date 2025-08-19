import os
from flask import Flask, request, jsonify, render_template
import pdfplumber
import spacy
import re
from io import BytesIO

app = Flask(__name__)

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except:
    print("spaCy model not found. Run: python -m spacy download en_core_web_sm")
    exit()

# New categorized skills with aliases
SKILL_CATEGORIES = {
    "Technical Skills": [
        "python", "java", "c++", "c", "html", "css", "javascript", "react", "node.js",
        "django", "flask", "mysql", "mongodb", "sqlite", "pandas", "numpy", "matplotlib",
        "seaborn", "scikit-learn", "tensorflow", "keras", "pytorch", "git", "github",
        "linux", "bash", "cloud", "aws", "azure", "google cloud", "docker", "kubernetes",
        "data science", "machine learning", "deep learning", "ai", "nlp", "opencv"
    ],
    "Logical Skills": [
        "problem-solving", "critical thinking", "data analysis", "algorithms",
        "software architecture", "design patterns", "debugging", "troubleshooting",
        "system design"
    ],
    "Soft Skills": [
        "communication", "teamwork", "leadership", "adaptability", "project management",
        "time management", "collaboration", "interpersonal skills", "negotiation",
        "public speaking"
    ],
    "Experience": [
        "developer", "engineer", "analyst", "manager", "architect", "intern",
        "project lead", "consultant"
    ]
}

# Skill aliases for better detection
SKILL_ALIASES = {
    "js": "javascript",
    "cpp": "c++",
    "ml": "machine learning",
    "dl": "deep learning",
    "gcp": "google cloud"
}

# Words/headers that must not be treated as names
SECTION_HEADERS_PATTERNS = [
    r"^professional summary$",
    r"^summary$",
    r"^education$",
    r"^experience$",
    r"^work experience$",
    r"^skills$",
    r"^technical skills$",
    r"^projects?$",
    r"^certifications?$",
    r"^achievements?$",
    r"^interpersonal skills$",
    r"^contact$",
    r"^profile$",
    r"^objective$"
]
SECTION_HEADERS_REGEX = re.compile("|".join(SECTION_HEADERS_PATTERNS), re.I)

INVALID_NAMES = {
    "project", "manager", "engineer", "resume", "curriculum", "vitae",
    "lead", "consultant", "analyst", "developer"
}

# --- Core Logic Functions ---

def extract_text_from_pdf(pdf_file):
    """Extracts all text from a given PDF file object."""
    text = ""
    try:
        with pdfplumber.open(pdf_file) as pdf:
            for page in pdf.pages:
                content = page.extract_text()
                if content:
                    text += content + "\n"
    except Exception as e:
        return None, f"Failed to read PDF: {e}"
    return text, None


def is_section_header(line: str) -> bool:
    s = re.sub(r"\s+", " ", line.strip())
    s = re.sub(r"[:\-–—]+$", "", s)  # strip trailing punctuation like "Summary:"
    return bool(SECTION_HEADERS_REGEX.match(s))


def is_valid_name(name: str) -> bool:
    # reject lines that contain digits or look like headers
    if any(ch.isdigit() for ch in name):
        return False
    if is_section_header(name):
        return False
    # reject obvious role/keywords
    tokens = re.findall(r"[A-Za-z]+", name)
    if not tokens:
        return False
    return all(tok.lower() not in INVALID_NAMES for tok in tokens)


def tidy_word(w: str) -> str:
    # Capitalize with support for O'Neil, Mary-Jane, etc.
    parts = re.split(r"([-’' ])", w)
    return "".join(p.capitalize() if p.isalpha() else p for p in parts)


def from_linkedin(text: str):
    m = re.search(r"linkedin\.com/in/([A-Za-z0-9\-_.%]+)/?", text, re.I)
    if not m:
        return None
    slug = m.group(1)
    slug = slug.replace("%20", "-")
    parts = [p for p in re.split(r"[-_.]", slug) if p and not p.isdigit()]
    if len(parts) >= 2:
        cand = " ".join(tidy_word(p) for p in parts[:2])
        return cand if is_valid_name(cand) else None
    return None


def split_camel_or_delims(s: str):
    # split on delimiters and camelCase
    parts = re.split(r"[._\-]", s)
    if len(parts) == 1:
        parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", s)
    # strip trailing digits
    parts = [re.sub(r"\d+$", "", p) for p in parts]
    return [p for p in parts if p]


def from_email(text: str):
    m = re.search(r'[\w\.-]+@[\w\.-]+', text)
    if not m:
        return None
    local = m.group(0).split("@")[0]
    parts = split_camel_or_delims(local)
    if len(parts) >= 2:
        cand = " ".join(tidy_word(p) for p in parts[:2])
        return cand if is_valid_name(cand) else None
    elif len(parts) == 1:
        cand = tidy_word(parts[0])
        return cand if is_valid_name(cand) else None
    return None


def extract_name(text):
    """
    Robust name extraction:
    1) Consider only the header block (top lines before first section header, up to 8 lines)
    2) Prefer the very first non-empty line if it looks like a name (1–3 words)
    3) Then try regex names in the header block (2–3 words)
    4) Then spaCy PERSON in the header block
    5) Then LinkedIn/email inference
    6) Fallback "Hunter"
    """
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return "Hunter"

    # Determine header block = lines before first section header
    header_end = len(lines)
    for i, ln in enumerate(lines[:12]):  # search only near the top
        if is_section_header(ln):
            header_end = i
            break
    header_block = lines[:max(1, min(header_end, 8))]

    # 1) First non-empty line as candidate (allow 1–3 words)
    first_line = header_block[0]
    if 1 <= len(first_line.split()) <= 3 and is_valid_name(first_line):
        # Heuristic: if spaCy says it's a PERSON or it appears in email/linkedin, accept immediately
        doc = nlp(first_line)
        if any(ent.label_ == "PERSON" for ent in doc.ents) or \
           (from_linkedin(text) and first_line.split()[0].lower() in from_linkedin(text).lower()) or \
           (from_email(text) and first_line.split()[0].lower() in from_email(text).lower()):
            return first_line

    # 2) Regex over header block (2–3 Title-Case words)
    name_regex = re.compile(r"^[A-Z][A-Za-z'’-]+(?:\s[A-Z][A-Za-z'’-]+){1,2}$")
    for ln in header_block[:5]:
        if name_regex.match(ln) and is_valid_name(ln):
            return ln

    # 3) spaCy PERSON in header block
    doc_top = nlp("\n".join(header_block[:5]))
    for ent in doc_top.ents:
        if ent.label_ == "PERSON" and 1 <= len(ent.text.split()) <= 3:
            cand = ent.text.strip()
            if is_valid_name(cand):
                return cand

    # 4) LinkedIn slug inference
    li = from_linkedin(text)
    if li:
        return li

    # 5) Email inference
    em = from_email(text)
    if em:
        return em

    # 6) Fallback: if first_line still looks okay, take it; else default
    if is_valid_name(first_line) and len(first_line.split()) <= 3:
        return first_line

    return "Hunter"


def is_resume(pdf_file):
    """Checks if the given text is likely a resume by keywords and page count."""
    pdf_file.seek(0)
    try:
        with pdfplumber.open(pdf_file) as pdf:
            if len(pdf.pages) > 3:
                return False
            text = "".join([page.extract_text() or "" for page in pdf.pages]).lower()
            resume_keywords = ["education", "experience", "skills", "projects",
                               "contact", "summary", "profile", "work history"]
            found_keywords = sum(1 for keyword in resume_keywords if keyword in text)
            return found_keywords >= 3
    except Exception:
        return False
    finally:
        pdf_file.seek(0)


def extract_and_rate_skills(text):
    """Find predefined skills and rate them based on frequency."""
    doc = nlp(text.lower())
    skill_levels = {}
    all_skills_flat = {skill for skills in SKILL_CATEGORIES.values() for skill in skills}
    for skill in all_skills_flat:
        alias = SKILL_ALIASES.get(skill, "")
        mentions = [sent for sent in doc.sents if skill in sent.text or (alias and alias in sent.text)]
        if mentions:
            skill_levels[skill] = 1 if len(mentions) == 1 else 2 if len(mentions) == 2 else 3
    return skill_levels


def calculate_category_ratings(skill_levels):
    """Calculate a rating out of 100 for each skill category."""
    category_ratings = {}
    for category, skills in SKILL_CATEGORIES.items():
        total_level = sum(skill_levels.get(skill, 0) for skill in skills)
        max_possible_score = len(skills) * 3
        rating = (total_level / max_possible_score) * 100 if max_possible_score > 0 else 0
        category_ratings[category] = int(rating)
    return category_ratings


def assign_grade(category_ratings):
    """Assigns an overall rank based on total category ratings."""
    total_score = sum(category_ratings.values())
    if total_score < 50:
        return "E-Rank Hunter"
    elif total_score < 90:
        return "D-Rank Hunter"
    elif total_score < 150:
        return "C-Rank Hunter"
    elif total_score < 210:
        return "B-Rank Hunter"
    elif total_score < 260:
        return "A-Rank Hunter"
    else:
        return "S-Rank Hunter"


@app.route('/')
def index():
    return render_template('frontend.html')


@app.route('/analyze', methods=['POST'])
def analyze_resume():
    if 'pdf' not in request.files:
        return jsonify({"error": "No file part"}), 400

    file = request.files['pdf']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    if file:
        file_bytes = BytesIO(file.read())
        if not is_resume(file_bytes):
            return jsonify({
                "error": "The uploaded document does not appear to be a resume. Please upload a valid resume PDF."
            }), 400

        text, error = extract_text_from_pdf(file_bytes)
        if error:
            return jsonify({"error": error}), 500

        user_name = extract_name(text)
        skill_levels = extract_and_rate_skills(text)
        category_ratings = calculate_category_ratings(skill_levels)
        grade = assign_grade(category_ratings)

        response_skills = {}
        for category, sub_skills in SKILL_CATEGORIES.items():
            found_sub_skills = {skill: skill_levels.get(skill, 0)
                                for skill in sub_skills if skill_levels.get(skill, 0) > 0}
            if found_sub_skills:
                response_skills[category] = found_sub_skills

        return jsonify({
            "name": user_name,
            "rank": grade,
            "category_ratings": category_ratings,
            "skill_levels": response_skills
        })

    return jsonify({"error": "An unknown error occurred"}), 500


if __name__ == '__main__':
    app.run(debug=True)
