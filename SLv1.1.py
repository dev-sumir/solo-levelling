import tkinter as tk
from tkinter import filedialog, messagebox, Toplevel, ttk
import pdfplumber
import spacy
import re

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except:
    messagebox.showerror("Model Error",
                         "spaCy model not found. Please install with: python -m spacy download en_core_web_sm")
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

def extract_text_from_pdf(pdf_path):
    """Extracts all text from a given PDF file."""
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                content = page.extract_text()
                if content:
                    text += content + "\n"
    except Exception as e:
        messagebox.showerror("Error", f"Failed to read PDF: {e}")
        return None
    return text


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
        if ent.label_ == "PERSON" and len(ent.text.split()) > 1 and len(ent.text) < 30:
            return ent.text.strip()

    # Fallback to checking the whole document, but with the same filters
    doc_full = nlp(text)
    for ent in doc_full.ents:
        if ent.label_ == "PERSON" and len(ent.text.split()) > 1 and len(ent.text) < 30:
            return ent.text.strip()

    return "Hunter"


def is_resume(filepath):
    """
    Checks if the given text is likely a resume by looking for common resume keywords
    and checking the number of pages.
    """
    try:
        with pdfplumber.open(filepath) as pdf:
            if len(pdf.pages) > 3:  # Resume typically have 1-3 pages
                return False
            text = "".join([page.extract_text() for page in pdf.pages]).lower()

            resume_keywords = ["education", "experience", "skills", "projects", "contact", "summary", "profile",
                               "work history"]
            found_keywords = sum(1 for keyword in resume_keywords if keyword in text)

            # Check for at least 3 common keywords to consider it a resume
            return found_keywords >= 3
    except Exception:
        return False  # If we can't open it, assume it's not a valid resume PDF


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

    if total_score < 70:
        return "E-Rank Hunter"
    elif total_score < 120:
        return "D-Rank Hunter"
    elif total_score < 180:
        return "C-Rank Hunter"
    elif total_score < 240:
        return "B-Rank Hunter"
    elif total_score < 280:
        return "A-Rank Hunter"
    else:
        return "S-Rank Hunter"


# --- GUI Functions ---

def show_results_window(user_name, grade, skill_levels, category_ratings):
    """Creates a new Toplevel window to display the analysis results."""
    results_window = Toplevel(root)
    results_window.title("Analysis Results")
    results_window.geometry("600x700")
    results_window.configure(bg="#f4f4f4")

    # Main content frame
    result_card = tk.Frame(results_window, bg="#2c2f33", bd=5, relief="ridge")
    result_card.pack(pady=10, padx=10, fill="both", expand=True)

    name_label = tk.Label(result_card, text=f"Hunter: {user_name}", font=("Helvetica", 16, "bold"), bg="#2c2f33",
                          fg="white")
    name_label.pack(pady=5)

    rank_label = tk.Label(result_card, text=grade, font=("Impact", 28), bg="#2c2f33", fg="#ffcc00")
    rank_label.pack()

    # Display categorized skills
    for category, rating in category_ratings.items():
        category_label = tk.Label(result_card, text=f"• {category}: {rating}/100",
                                  font=("Helvetica", 12, "bold"), bg="#36393f", fg="white", anchor="w")
        category_label.pack(fill="x", pady=(10, 0), padx=10)

        # Frame to hold sub-skills
        sub_skill_frame = tk.Frame(result_card, bg="#40444b")
        sub_skill_frame.pack(fill="x", padx=15)

        skills_in_category = sorted(SKILL_CATEGORIES.get(category, []))
        for skill in skills_in_category:
            level = skill_levels.get(skill, 0)
            # Only show sub-skills with a level greater than 0
            if level > 0:
                skill_label = tk.Label(sub_skill_frame, text=f"  - {skill.capitalize()}: Level {level}",
                                       font=("Courier", 10), bg="#40444b", fg="white", anchor="w")
                skill_label.pack(fill="x")


def upload_and_process():
    """Main function to handle file upload and analysis workflow."""
    filepath = filedialog.askopenfilename(title="Select Resume PDF", filetypes=[("PDF files", "*.pdf")])
    if not filepath:
        return

    # Create a loading window with a smaller size
    loading_window = Toplevel(root)
    loading_window.title("Analyzing...")
    loading_window.geometry("250x80")
    loading_window.configure(bg="#f4f4f4")
    loading_label = tk.Label(loading_window, text="Analyzing Resume...", font=("Helvetica", 12), bg="#f4f4f4")
    loading_label.pack(pady=5)
    progress_bar = ttk.Progressbar(loading_window, orient="horizontal", length=200, mode="indeterminate")
    progress_bar.pack(pady=5)
    progress_bar.start()

    # Process the PDF in a safe way to allow the GUI to update
    root.update_idletasks()

    # New check to see if the document is a resume
    if not is_resume(filepath):
        progress_bar.stop()
        loading_window.destroy()
        messagebox.showinfo("Document Not a Resume",
                            "The uploaded document does not appear to be a resume. Please upload a valid resume PDF.")
        return

    text = extract_text_from_pdf(filepath)

    # Destroy the loading window
    progress_bar.stop()
    loading_window.destroy()

    if not text:
        return

    user_name = extract_name(text)
    skill_levels = extract_and_rate_skills(text)
    category_ratings = calculate_category_ratings(skill_levels)
    grade = assign_grade(category_ratings)

    show_results_window(user_name, grade, skill_levels, category_ratings)


def show_initial_screen():
    """Builds the initial welcome screen."""
    for widget in root.winfo_children():
        widget.destroy()

    title = tk.Label(root, text="Solo Levelling", font=("Helvetica", 32, "bold"), bg="#f4f4f4", fg="#333")
    title.pack(pady=20)

    welcome_text = tk.Label(root, text="Level up your resume!", font=("Helvetica", 16), bg="#f4f4f4", fg="#555")
    welcome_text.pack(pady=10)

    start_btn = tk.Button(root, text="Check Your Rank", command=upload_and_process,
                          font=("Helvetica", 14), bg="#4CAF50", fg="white", padx=20, pady=10)
    start_btn.pack(pady=20)


# --- GUI setup ---
root = tk.Tk()
root.title("Solo Levelling - Resume Analyzer")
root.geometry("400x300")
root.configure(bg="#f4f4f4")

# Start with the initial screen
show_initial_screen()

root.mainloop()
