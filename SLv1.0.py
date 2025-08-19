import tkinter as tk
from tkinter import filedialog, messagebox
import pdfplumber
import spacy

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except:
    messagebox.showerror("Model Error", "spaCy model not found. Run: python -m spacy download en_core_web_sm")
    exit()

# Predefined CS skills
CS_SKILLS = [
    "python", "java", "c++", "c", "html", "css", "javascript", "react",
    "node.js", "django", "flask", "mysql", "mongodb", "sqlite", "pandas",
    "numpy", "matplotlib", "seaborn", "scikit-learn", "tensorflow",
    "keras", "pytorch", "git", "github", "linux", "bash", "cloud", "aws",
    "azure", "google cloud", "docker", "kubernetes", "data science",
    "machine learning", "deep learning", "ai", "nlp", "opencv"
]

# Keywords that typically appear in resumes
RESUME_KEYWORDS = ["education", "experience", "skills", "project", "certification", "objective", "summary", "internship", "contact", "profile"]

def is_resume(text):
    return any(keyword in text for keyword in RESUME_KEYWORDS)


# Extract text from PDF
def extract_text_from_pdf(pdf_path):
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                content = page.extract_text()
                if content:
                    text += content + "\n"
    except Exception as e:
        messagebox.showerror("Error", f"Failed to read PDF: {e}")
    return text.lower()

# Skill extraction and rating
def extract_and_rate_skills(text):
    doc = nlp(text)
    skill_levels = {}
    for skill in CS_SKILLS:
        mentions = [sent for sent in doc.sents if skill in sent.text]
        if mentions:
            if len(mentions) == 1:
                skill_levels[skill] = 1
            elif len(mentions) == 2:
                skill_levels[skill] = 2
            else:
                skill_levels[skill] = 3
    return skill_levels

# Rank calculation
def assign_grade(skill_levels):
    score = sum(skill_levels.values())
    if score < 5:
        return "Bronze 1"
    elif score < 8:
        return "Bronze 2"
    elif score < 12:
        return "Bronze 3"
    elif score < 16:
        return "Silver 1"
    elif score < 20:
        return "Silver 2"
    elif score < 24:
        return "Silver 3"
    elif score < 30:
        return "Gold 1"
    elif score < 35:
        return "Gold 2"
    elif score < 40:
        return "Gold 3"
    elif score < 45:
        return "Platinum 1"
    elif score < 50:
        return "Platinum 2"
    elif score < 55:
        return "Platinum 3"
    elif score < 60:
        return "Platinum 4"
    elif score < 70:
        return "Platinum 5"
    else:
        return "Diamond"

# Upload and analyze resume
def upload_and_process():
    filepath = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
    if not filepath:
        return

    text = extract_text_from_pdf(filepath)
    if not text:
        return

    if not is_resume(text):
        messagebox.showwarning("Invalid File", "The selected file does not appear to be a resume.")
        return

    skill_levels = extract_and_rate_skills(text)
    grade = assign_grade(skill_levels)

    # Clear previous
    for widget in result_frame.winfo_children():
        widget.destroy()

    # Anime-style Rank Card
    rank_card = tk.Frame(result_frame, bg="#2c2f33", bd=5, relief="ridge")
    rank_card.pack(pady=10, fill="x")

    rank_label = tk.Label(rank_card, text="🏆 RANK", font=("Helvetica", 20, "bold"), bg="#2c2f33", fg="white")
    rank_label.pack(pady=5)

    grade_label = tk.Label(rank_card, text=grade, font=("Impact", 36), bg="#2c2f33", fg="#ffcc00")
    grade_label.pack()

    # Skills Table
    if skill_levels:
        skill_label = tk.Label(result_frame, text="✅ Skills Detected:", font=("Helvetica", 14, "bold"))
        skill_label.pack(pady=5)

        for skill, level in sorted(skill_levels.items(), key=lambda x: -x[1]):
            line = f"{skill.capitalize():<20} → Level {level}"
            tk.Label(result_frame, text=line, font=("Courier", 11), anchor="w", justify="left").pack(anchor="w")
    else:
        tk.Label(result_frame, text="No relevant skills found.", fg="red", font=("Helvetica", 12)).pack()

# GUI setup
root = tk.Tk()
root.title("Resume Skill Rank Analyzer")
root.geometry("600x700")
root.resizable(False, False)
root.configure(bg="#f4f4f4")

title = tk.Label(root, text="🎮 Resume Skill Grader", font=("Helvetica", 18, "bold"), bg="#f4f4f4", fg="#333")
title.pack(pady=20)

upload_btn = tk.Button(root, text="📂 Upload Resume PDF", command=upload_and_process,
                       font=("Helvetica", 13), bg="#4CAF50", fg="white", padx=10, pady=5)
upload_btn.pack(pady=10)

result_frame = tk.Frame(root, bg="#ffffff", bd=2, relief="groove")
result_frame.pack(padx=15, pady=20, fill="both", expand=True)

root.mainloop()
