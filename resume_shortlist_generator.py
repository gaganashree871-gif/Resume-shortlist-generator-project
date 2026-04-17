"""
Resume Shortlist Website Generator
===================================
Parses resumes (PDF/TXT), scores them against job criteria,
and generates a polished HTML shortlist report website.

Usage:
    pip install PyPDF2 --break-system-packages
    python resume_shortlist_generator.py

Place resume files in ./resumes/ folder and edit JOB_CONFIG below.
"""

import os
import re
import json
import shutil
from pathlib import Path
from datetime import datetime

# ─── JOB CONFIGURATION ────────────────────────────────────────────────────────
JOB_CONFIG = {
    "title": "Senior Python Developer",
    "company": "TechCorp Solutions",
    "required_skills": ["python", "django", "rest api", "postgresql", "docker"],
    "preferred_skills": ["kubernetes", "aws", "redis", "celery", "fastapi"],
    "min_experience_years": 3,
    "required_keywords": ["bachelor", "computer science", "software engineer"],
    "top_n": 5,  # Number of candidates to shortlist
}

# ─── RESUME PARSER ────────────────────────────────────────────────────────────

def extract_text_from_txt(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def extract_text_from_pdf(filepath):
    try:
        import PyPDF2
        text = ""
        with open(filepath, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += page.extract_text() or ""
        return text
    except ImportError:
        print("⚠️  PyPDF2 not installed. PDF parsing skipped. Run: pip install PyPDF2")
        return ""
    except Exception as e:
        print(f"  Error reading PDF {filepath}: {e}")
        return ""

def extract_text(filepath):
    ext = Path(filepath).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(filepath)
    elif ext in [".txt", ".md"]:
        return extract_text_from_txt(filepath)
    return ""

def extract_name(text, filename):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for line in lines[:5]:
        if 2 <= len(line.split()) <= 4 and not any(c in line for c in ["@", "http", "."]):
            return line.title()
    return Path(filename).stem.replace("_", " ").title()

def extract_email(text):
    match = re.search(r"[\w.\-+]+@[\w.\-]+\.\w{2,}", text)
    return match.group() if match else "N/A"

def extract_phone(text):
    match = re.search(r"(\+?\d[\d\s\-().]{7,15}\d)", text)
    return match.group().strip() if match else "N/A"

def extract_experience_years(text):
    patterns = [
        r"(\d+)\+?\s*years?\s+(?:of\s+)?experience",
        r"experience\s+of\s+(\d+)\+?\s*years?",
        r"(\d+)\s*yrs?\s+(?:of\s+)?experience",
    ]
    for p in patterns:
        match = re.search(p, text, re.IGNORECASE)
        if match:
            return int(match.group(1))
    # Count job sections as rough estimate
    job_sections = len(re.findall(r"\b(20\d{2})\b", text))
    return min(job_sections // 2, 20) if job_sections else 0

def extract_education(text):
    degrees = ["phd", "ph.d", "master", "msc", "mba", "bachelor", "bsc", "b.tech", "m.tech", "be", "me"]
    for d in degrees:
        if d in text.lower():
            return d.upper().replace(".", "")
    return "Not Specified"

# ─── SCORER ───────────────────────────────────────────────────────────────────

def score_resume(text, config):
    text_lower = text.lower()
    score = 0
    breakdown = {}

    # Required skills (40 points)
    req_found = [s for s in config["required_skills"] if s.lower() in text_lower]
    req_score = int((len(req_found) / max(len(config["required_skills"]), 1)) * 40)
    score += req_score
    breakdown["required_skills"] = {"found": req_found, "score": req_score, "max": 40}

    # Preferred skills (25 points)
    pref_found = [s for s in config["preferred_skills"] if s.lower() in text_lower]
    pref_score = int((len(pref_found) / max(len(config["preferred_skills"]), 1)) * 25)
    score += pref_score
    breakdown["preferred_skills"] = {"found": pref_found, "score": pref_score, "max": 25}

    # Experience (20 points)
    years = extract_experience_years(text)
    if years >= config["min_experience_years"]:
        exp_score = min(20, int((years / (config["min_experience_years"] * 2)) * 20))
    else:
        exp_score = int((years / max(config["min_experience_years"], 1)) * 10)
    score += exp_score
    breakdown["experience"] = {"years": years, "score": exp_score, "max": 20}

    # Keywords (15 points)
    kw_found = [k for k in config["required_keywords"] if k.lower() in text_lower]
    kw_score = int((len(kw_found) / max(len(config["required_keywords"]), 1)) * 15)
    score += kw_score
    breakdown["keywords"] = {"found": kw_found, "score": kw_score, "max": 15}

    return min(score, 100), breakdown

# ─── HTML GENERATOR ───────────────────────────────────────────────────────────

def generate_html(candidates, config):
    shortlisted = candidates[:config["top_n"]]
    all_candidates = candidates

    def badge(text, color):
        colors = {
            "green": "#22c55e", "blue": "#3b82f6",
            "orange": "#f97316", "red": "#ef4444", "gray": "#6b7280"
        }
        bg = colors.get(color, "#6b7280")
        return f'<span style="background:{bg}22;color:{bg};border:1px solid {bg}55;padding:2px 8px;border-radius:999px;font-size:0.72rem;font-weight:600;margin:2px;display:inline-block">{text}</span>'

    def score_color(s):
        if s >= 75: return "#22c55e"
        if s >= 50: return "#f59e0b"
        return "#ef4444"

    def render_card(c, rank=None):
        sc = c["score"]
        sc_col = score_color(sc)
        rank_badge = f'<div style="position:absolute;top:-12px;left:16px;background:#0f172a;color:#f8fafc;font-size:0.7rem;font-weight:700;padding:3px 10px;border-radius:999px;border:2px solid {sc_col};letter-spacing:0.08em">#{rank} SHORTLISTED</div>' if rank else ""
        req = " ".join([badge(s, "blue") for s in c["breakdown"]["required_skills"]["found"]])
        pref = " ".join([badge(s, "green") for s in c["breakdown"]["preferred_skills"]["found"]])
        border = f"2px solid {sc_col}" if rank else "1px solid #1e293b"

        return f"""
        <div style="position:relative;background:#0f172a;border:{border};border-radius:14px;padding:24px 24px 20px;margin-bottom:20px;transition:transform 0.2s" 
             onmouseover="this.style.transform='translateY(-2px)'" onmouseout="this.style.transform='translateY(0)'">
            {rank_badge}
            <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px">
                <div>
                    <div style="font-size:1.15rem;font-weight:700;color:#f8fafc;margin-bottom:4px">{c['name']}</div>
                    <div style="color:#94a3b8;font-size:0.82rem">📧 {c['email']} &nbsp;|&nbsp; 📞 {c['phone']} &nbsp;|&nbsp; 🎓 {c['education']} &nbsp;|&nbsp; 💼 {c['experience_years']} yrs exp</div>
                </div>
                <div style="text-align:center;min-width:70px">
                    <div style="font-size:2rem;font-weight:800;color:{sc_col};line-height:1">{sc}</div>
                    <div style="font-size:0.65rem;color:#475569;letter-spacing:0.1em;margin-top:2px">MATCH SCORE</div>
                    <div style="height:4px;background:#1e293b;border-radius:99px;margin-top:6px;overflow:hidden">
                        <div style="width:{sc}%;height:100%;background:{sc_col};border-radius:99px;transition:width 1s ease"></div>
                    </div>
                </div>
            </div>
            <div style="margin-top:14px;border-top:1px solid #1e293b;padding-top:12px">
                <div style="font-size:0.72rem;color:#475569;margin-bottom:5px;letter-spacing:0.08em">REQUIRED SKILLS</div>
                <div>{req if req else '<span style="color:#475569;font-size:0.8rem">None matched</span>'}</div>
                <div style="font-size:0.72rem;color:#475569;margin-top:8px;margin-bottom:5px;letter-spacing:0.08em">BONUS SKILLS</div>
                <div>{pref if pref else '<span style="color:#475569;font-size:0.8rem">None matched</span>'}</div>
            </div>
            <div style="display:flex;gap:16px;margin-top:12px;font-size:0.75rem;color:#475569">
                <span>Required: <b style="color:#3b82f6">{c['breakdown']['required_skills']['score']}/{c['breakdown']['required_skills']['max']}</b></span>
                <span>Preferred: <b style="color:#22c55e">{c['breakdown']['preferred_skills']['score']}/{c['breakdown']['preferred_skills']['max']}</b></span>
                <span>Experience: <b style="color:#f59e0b">{c['breakdown']['experience']['score']}/{c['breakdown']['experience']['max']}</b></span>
                <span>Keywords: <b style="color:#a78bfa">{c['breakdown']['keywords']['score']}/{c['breakdown']['keywords']['max']}</b></span>
            </div>
        </div>"""

    shortlist_html = "".join([render_card(c, i+1) for i, c in enumerate(shortlisted)])
    rest = candidates[config["top_n"]:]
    rest_html = "".join([render_card(c) for c in rest]) if rest else '<p style="color:#475569;text-align:center;padding:20px">No additional candidates.</p>'

    avg_score = int(sum(c["score"] for c in all_candidates) / max(len(all_candidates), 1))
    top_score = all_candidates[0]["score"] if all_candidates else 0

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Resume Shortlist — {config['title']}</title>
<link href="https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Sora:wght@300;400;600;700;800&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: #020817; color: #f8fafc; font-family: 'Sora', sans-serif; min-height: 100vh; }}
  .mono {{ font-family: 'Space Mono', monospace; }}
  .container {{ max-width: 900px; margin: 0 auto; padding: 40px 20px; }}
  .tab-btn {{ background: transparent; border: 1px solid #1e293b; color: #94a3b8; padding: 8px 20px; border-radius: 8px; cursor: pointer; font-family: 'Sora', sans-serif; font-size: 0.85rem; transition: all 0.2s; }}
  .tab-btn.active {{ background: #3b82f6; border-color: #3b82f6; color: #fff; }}
  .tab-content {{ display: none; }}
  .tab-content.active {{ display: block; }}
  @keyframes fadeIn {{ from {{ opacity:0; transform: translateY(10px) }} to {{ opacity:1; transform: translateY(0) }} }}
  .card-enter {{ animation: fadeIn 0.4s ease forwards; }}
</style>
</head>
<body>
<div class="container">

  <!-- Header -->
  <div style="border-bottom:1px solid #1e293b;padding-bottom:32px;margin-bottom:32px">
    <div class="mono" style="color:#3b82f6;font-size:0.75rem;letter-spacing:0.15em;margin-bottom:10px">RESUME SHORTLIST REPORT</div>
    <h1 style="font-size:2rem;font-weight:800;line-height:1.2;margin-bottom:6px">{config['title']}</h1>
    <div style="color:#475569;font-size:0.9rem">{config['company']} &nbsp;·&nbsp; Generated {datetime.now().strftime("%B %d, %Y at %H:%M")}</div>
  </div>

  <!-- Stats -->
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:32px">
    {"".join([f'''<div style="background:#0f172a;border:1px solid #1e293b;border-radius:12px;padding:18px 20px">
      <div style="font-size:1.8rem;font-weight:800;color:#f8fafc">{v}</div>
      <div style="font-size:0.72rem;color:#475569;margin-top:4px;letter-spacing:0.08em">{k}</div>
    </div>''' for k, v in [
        ("TOTAL RESUMES", len(all_candidates)),
        ("SHORTLISTED", len(shortlisted)),
        ("AVG SCORE", f"{avg_score}/100"),
        ("TOP SCORE", f"{top_score}/100"),
    ]])}
  </div>

  <!-- Tabs -->
  <div style="display:flex;gap:8px;margin-bottom:24px">
    <button class="tab-btn active" onclick="switchTab('shortlist', this)">⭐ Shortlisted ({len(shortlisted)})</button>
    <button class="tab-btn" onclick="switchTab('all', this)">📋 All Candidates ({len(all_candidates)})</button>
    <button class="tab-btn" onclick="switchTab('criteria', this)">🎯 Job Criteria</button>
  </div>

  <!-- Shortlist Tab -->
  <div id="tab-shortlist" class="tab-content active">
    <p style="color:#475569;font-size:0.85rem;margin-bottom:18px">Top {len(shortlisted)} candidates ranked by match score</p>
    {shortlist_html}
  </div>

  <!-- All Candidates Tab -->
  <div id="tab-all" class="tab-content">
    <p style="color:#475569;font-size:0.85rem;margin-bottom:18px">All {len(all_candidates)} candidates sorted by score</p>
    {"".join([render_card(c) for c in all_candidates])}
  </div>

  <!-- Criteria Tab -->
  <div id="tab-criteria" class="tab-content">
    <div style="background:#0f172a;border:1px solid #1e293b;border-radius:14px;padding:28px">
      <h3 style="font-size:1rem;font-weight:700;margin-bottom:20px">Job Requirements — {config['title']}</h3>
      <div style="display:grid;gap:16px">
        <div>
          <div style="font-size:0.72rem;color:#475569;letter-spacing:0.1em;margin-bottom:8px">REQUIRED SKILLS (40 pts)</div>
          <div>{"".join([badge(s, "blue") for s in config["required_skills"]])}</div>
        </div>
        <div>
          <div style="font-size:0.72rem;color:#475569;letter-spacing:0.1em;margin-bottom:8px">PREFERRED SKILLS (25 pts)</div>
          <div>{"".join([badge(s, "green") for s in config["preferred_skills"]])}</div>
        </div>
        <div>
          <div style="font-size:0.72rem;color:#475569;letter-spacing:0.1em;margin-bottom:8px">KEYWORDS (15 pts)</div>
          <div>{"".join([badge(s, "orange") for s in config["required_keywords"]])}</div>
        </div>
        <div style="border-top:1px solid #1e293b;padding-top:16px;color:#94a3b8;font-size:0.85rem">
          Minimum experience required: <b style="color:#f8fafc">{config['min_experience_years']} years</b>
        </div>
      </div>
    </div>
  </div>

  <div style="margin-top:40px;padding-top:20px;border-top:1px solid #0f172a;text-align:center;color:#1e293b;font-size:0.75rem" class="mono">
    RESUME SHORTLIST GENERATOR · PYTHON · {datetime.now().year}
  </div>
</div>

<script>
function switchTab(name, btn) {{
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  btn.classList.add('active');
}}
</script>
</body>
</html>"""
    return html

# ─── MAIN ─────────────────────────────────────────────────────────────────────

def generate_sample_resumes():
    """Creates sample .txt resumes for demo if no resumes folder exists."""
    os.makedirs("resumes", exist_ok=True)
    samples = [
        ("alice_johnson.txt", """Alice Johnson
alice.johnson@email.com | +1-555-0101
8 years of experience in software engineering

SKILLS
Python, Django, REST API, PostgreSQL, Docker, Kubernetes, AWS, Redis, Celery

EDUCATION
Bachelor of Science in Computer Science — MIT, 2015

EXPERIENCE
Senior Software Engineer at DataFlow Inc. (2020–Present)
Software Engineer at WebTech Ltd. (2017–2020)
Junior Developer at StartupX (2015–2017)
"""),
        ("bob_smith.txt", """Bob Smith
bob.smith@gmail.com | +1-555-0102
2 years experience

SKILLS
Python, Flask, MySQL, HTML, CSS, JavaScript

EDUCATION
Bachelor in Information Technology — State University, 2021

EXPERIENCE
Junior Python Developer at LocalAgency (2022–Present)
"""),
        ("carol_white.txt", """Carol White
carol.white@dev.com | +1-555-0103
5 years of experience as software engineer

SKILLS
Python, Django, REST API, PostgreSQL, Docker, FastAPI, AWS, Redis

EDUCATION
Master of Science in Computer Science — Stanford University, 2018

EXPERIENCE
Software Engineer at CloudBase (2019–Present)
Python Developer at TechStartup (2018–2019)
"""),
        ("david_lee.txt", """David Lee
david.lee@work.com | +1-555-0104
4 years of experience

SKILLS
Python, REST API, PostgreSQL, Docker, Django, Kubernetes

EDUCATION
B.Tech in Software Engineering — IIT Delhi, 2019

EXPERIENCE
Backend Engineer at FinanceApp (2020–Present)
Python Intern at CodeLab (2019–2020)
"""),
        ("emma_garcia.txt", """Emma Garcia
emma.garcia@email.com | +1-555-0105
6 years experience software engineer

SKILLS
Python, Django, REST API, Docker, PostgreSQL, Redis, AWS, Celery, FastAPI

EDUCATION
Bachelor of Science in Computer Science — UC Berkeley, 2017

EXPERIENCE
Lead Backend Engineer at MediaTech (2021–Present)
Senior Python Developer at EcommerceHub (2018–2021)
Python Developer at WebAgency (2017–2018)
"""),
        ("frank_kim.txt", """Frank Kim
frank.kim@mail.com | +1-555-0106
1 year experience

SKILLS
Python, SQL, HTML

EDUCATION
Bachelor in Business Administration — City College, 2022

EXPERIENCE
Tech Support at LocalISP (2023–Present)
"""),
    ]
    for fname, content in samples:
        path = f"resumes/{fname}"
        if not os.path.exists(path):
            with open(path, "w") as f:
                f.write(content)
    print(f"✅ Created {len(samples)} sample resumes in ./resumes/")

def main():
    print("\n" + "="*55)
    print("   📄 RESUME SHORTLIST WEBSITE GENERATOR")
    print("="*55)

    # Generate samples if no resumes folder
    if not os.path.exists("resumes") or not os.listdir("resumes"):
        print("\n📁 No resumes folder found. Creating sample resumes...")
        generate_sample_resumes()

    # Collect resume files
    resume_dir = Path("resumes")
    files = list(resume_dir.glob("*.txt")) + list(resume_dir.glob("*.pdf")) + list(resume_dir.glob("*.md"))

    if not files:
        print("❌ No resume files found in ./resumes/")
        return

    print(f"\n🔍 Found {len(files)} resume(s). Parsing and scoring...\n")

    candidates = []
    for fp in files:
        print(f"  ➤ {fp.name}")
        text = extract_text(str(fp))
        if not text.strip():
            print(f"     ⚠️  Empty or unreadable file, skipping.")
            continue
        score, breakdown = score_resume(text, JOB_CONFIG)
        candidates.append({
            "filename": fp.name,
            "name": extract_name(text, fp.name),
            "email": extract_email(text),
            "phone": extract_phone(text),
            "education": extract_education(text),
            "experience_years": extract_experience_years(text),
            "score": score,
            "breakdown": breakdown,
        })

    if not candidates:
        print("❌ No candidates parsed successfully.")
        return

    # Sort by score descending
    candidates.sort(key=lambda x: x["score"], reverse=True)

    print(f"\n📊 Scoring complete! Top candidates:")
    for i, c in enumerate(candidates[:JOB_CONFIG["top_n"]], 1):
        print(f"  {i}. {c['name']:<25} Score: {c['score']:>3}/100")

    # Generate HTML
    html = generate_html(candidates, JOB_CONFIG)
    output_file = "resume_shortlist_report.html"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html)

    # Copy to outputs if available
    out_dir = Path("/mnt/user-data/outputs")
    if out_dir.exists():
        shutil.copy(output_file, out_dir / output_file)
        print(f"\n✅ Report saved to: /mnt/user-data/outputs/{output_file}")
    else:
        print(f"\n✅ Report saved to: ./{output_file}")

    print(f"🌐 Open {output_file} in your browser to view the shortlist!")
    print("="*55 + "\n")

if __name__ == "__main__":
    main()
