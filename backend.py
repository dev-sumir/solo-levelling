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


def extract_name(text):
    """
    Extracts a person's name from the text using a combination of regex and spaCy,
    prioritizing the top of the resume for higher accuracy.
    """
    # Regex pattern for capitalized names on the first line
    first_line = text.split('\n')[0]
    name_regex = re.compile(r"^[A-Z][a-z]+(?:\s[A-Z][a-z]+)+$")
    name_match = name_regex.search(first_line)
    if name_match:
        return name_match.group(0).strip()

    # Fallback to checking the first few lines with spaCy
    first_lines = "\n".join(text.split("\n")[:5])
    doc_top = nlp(first_lines)
    for ent in doc_top.ents:
        # Check for a PERSON entity and ensure it's a reasonable length
        if ent.label_ == "PERSON" and len(ent.text) < 30:
            return ent.text.strip()

    # Fallback to checking the whole document, but with the same filters
    doc_full = nlp(text)
    for ent in doc_full.ents:
        if ent.label_ == "PERSON" and len(ent.text) < 30:
            return ent.text.strip()

    return "Hunter"


def is_resume(pdf_file):
    """
    Checks if the given text is likely a resume by looking for common resume keywords
    and checking the number of pages.
    """
    pdf_file.seek(0)  # Rewind file pointer
    try:
        with pdfplumber.open(pdf_file) as pdf:
            if len(pdf.pages) > 3:  # Resumes typically have 1-3 pages
                return False
            text = "".join([page.extract_text() or "" for page in pdf.pages]).lower()

            resume_keywords = ["education", "experience", "skills", "projects", "contact", "summary", "profile",
                               "work history"]
            found_keywords = sum(1 for keyword in resume_keywords if keyword in text)

            # Check for at least 3 common keywords to consider it a resume
            return found_keywords >= 3
    except Exception:
        return False
    finally:
        pdf_file.seek(0)  # Rewind file pointer again for later processing


def extract_and_rate_skills(text):
    """
    Analyzes text to find predefined skills and rates them based on frequency.
    Returns a dictionary of skills and their levels (1-3).
    """
    doc = nlp(text.lower())
    skill_levels = {}

    # Flatten the skills list and apply aliases
    all_skills_flat = {skill for skills in SKILL_CATEGORIES.values() for skill in skills}

    for skill in all_skills_flat:
        alias = SKILL_ALIASES.get(skill, "")

        # Count mentions of the skill or its alias in each sentence
        mentions = [sent for sent in doc.sents if skill in sent.text or (alias and alias in sent.text)]

        if mentions:
            if len(mentions) == 1:
                skill_levels[skill] = 1
            elif len(mentions) == 2:
                skill_levels[skill] = 2
            else:
                skill_levels[skill] = 3
    return skill_levels


def calculate_category_ratings(skill_levels):
    """
    Calculates a rating out of 100 for each skill category
    based on the levels of the detected sub-skills.
    """
    category_ratings = {}
    for category, skills in SKILL_CATEGORIES.items():
        total_level = 0

        # Sum the levels of all detected skills within the category
        for skill in skills:
            if skill in skill_levels:
                total_level += skill_levels[skill]

        # Calculate rating out of 100, handling division by zero
        max_possible_score = len(skills) * 3
        if max_possible_score > 0:
            rating = (total_level / max_possible_score) * 100
        else:
            rating = 0

        category_ratings[category] = int(rating)
    return category_ratings


def assign_grade(category_ratings):
    """Assigns an overall rank based on the sum of all category ratings."""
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
                               "error": "The uploaded document does not appear to be a resume. Please upload a valid resume PDF."}), 400

        text, error = extract_text_from_pdf(file_bytes)
        if error:
            return jsonify({"error": error}), 500

        user_name = extract_name(text)
        skill_levels = extract_and_rate_skills(text)
        category_ratings = calculate_category_ratings(skill_levels)
        grade = assign_grade(category_ratings)

        # Prepare skills for the response, filtering out skills with level 0
        response_skills = {}
        for category, sub_skills in SKILL_CATEGORIES.items():
            found_sub_skills = {skill: skill_levels.get(skill, 0) for skill in sub_skills if
                                skill_levels.get(skill, 0) > 0}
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
