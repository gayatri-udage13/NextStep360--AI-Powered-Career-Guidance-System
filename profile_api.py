import re
from flask import Blueprint, request, jsonify, session
from db import profile_collection, skill_assessments_collection

profile_api = Blueprint('profile_api', __name__)

# =====================================================================
# SKILL / INTEREST NORMALIZATION
# =====================================================================
# Every career below is defined in terms of a small set of CANONICAL
# skill tokens (e.g. "javascript", "sql", "data structures"). Users type
# skills in all sorts of spellings ("JS", "ReactJS", "Spring", "MySQL"),
# so every raw token is normalized to one of these canonical tokens
# before it's compared against a career's requirements. This alias
# table is the ONLY place synonyms live -- add a spelling here and
# every career definition benefits automatically.
SKILL_ALIASES = {
    "javascript": ["javascript", "js", "es6", "ecmascript", "vanilla js", "typescript", "ts"],
    "react": ["react", "reactjs", "react.js", "react js", "react native"],
    "node": ["node", "nodejs", "node.js", "node js", "express", "expressjs", "express.js"],
    "sql": ["sql", "mysql", "postgresql", "postgres", "mssql", "database", "databases", "dbms", "oracle sql", "sql server", "jdbc"],
    "c++": ["c++", "cpp", "c plus plus"],
    "c": ["c", "c programming", "c language"],
    "python": ["python", "python3", "py"],
    "java": ["java", "core java", "javase", "j2ee"],
    "oop": ["oop", "object oriented programming", "object-oriented programming"],
    "spring boot": ["spring boot", "springboot", "spring", "spring framework"],
    "hibernate": ["hibernate"],
    "html": ["html", "html5"],
    "css": ["css", "css3", "sass", "scss", "tailwind"],
    "bootstrap": ["bootstrap"],
    "php": ["php"],
    "figma": ["figma", "adobe xd", "ui design", "ux design", "wireframing", "prototyping"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "machine learning": ["machine learning", "ml"],
    "deep learning": ["deep learning", "dl"],
    "tensorflow": ["tensorflow", "tf", "keras"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "pytorch": ["pytorch"],
    "nlp": ["nlp", "natural language processing", "llm", "llms"],
    "excel": ["excel", "ms excel", "advanced excel"],
    "powerbi": ["powerbi", "power bi"],
    "tableau": ["tableau"],
    "statistics": ["statistics", "stats"],
    "networking": ["networking", "network", "computer networks", "tcp/ip"],
    "linux": ["linux", "unix", "bash", "shell scripting"],
    "security": ["security", "cybersecurity", "cyber security", "infosec", "information security", "ethical hacking"],
    "firewalls": ["firewalls", "firewall"],
    "siem": ["siem"],
    "cryptography": ["cryptography", "encryption"],
    "incident response": ["incident response", "threat detection", "threat hunting", "forensics"],
    "vpn": ["vpn"],
    "data structures": ["data structures", "dsa", "data structure", "algorithms", "algorithm"],
    "git": ["git", "github", "version control", "git & github"],
    "unity": ["unity", "unity3d", "unity 3d", "unity engine"],
    "game design": ["game design", "level design", "gameplay design", "game mechanics"],
    "game physics": ["game physics", "physics engine", "collision detection"],
    "3d modeling": ["3d modeling", "3d model", "3d modelling", "blender", "maya", "3ds max"],
    "unreal engine": ["unreal engine", "unreal", "ue4", "ue5"],
    "api": ["api", "apis", "rest api", "restful api", "microservices"],
    "docker": ["docker"],
    "kubernetes": ["kubernetes", "k8s"],
    "ci/cd": ["ci/cd", "cicd", "continuous integration"],
    "aws": ["aws", "amazon web services"],
    "azure": ["azure"],
    "gcp": ["gcp", "google cloud"],
    "cloud": ["cloud", "cloud computing"],
    "terraform": ["terraform", "ansible"],
    "agile": ["agile", "scrum", "jira", "kanban"],
    "photoshop": ["photoshop", "adobe photoshop"],
    "illustrator": ["illustrator", "adobe illustrator"],
    "autocad": ["autocad", "revit", "cad"],
    "robotics": ["robotics", "mechatronics", "automation"],
    "finance": ["finance", "financial modeling", "corporate finance", "valuation"],
    "accounting": ["accounting"],
}

# Interests are phrased more broadly than skills ("Web Development",
# "Artificial Intelligence") so they get their own alias table, kept
# separate from the skill one to avoid collisions (e.g. "cloud" means
# something slightly different as an interest vs. a hard skill).
INTEREST_ALIASES = {
    "web development": ["web development", "website development", "web dev", "frontend development", "ui development"],
    "artificial intelligence": ["artificial intelligence", "ai"],
    "machine learning": ["machine learning", "ml"],
    "data science": ["data science", "data analytics"],
    "cybersecurity": ["cybersecurity", "cyber security", "network security", "security"],
    "cloud computing": ["cloud computing", "cloud"],
    "devops": ["devops"],
    "mobile development": ["mobile development", "app development", "android development", "ios development"],
    "ui ux design": ["ui ux design", "ui/ux", "ui design", "ux design", "product design"],
    "game development": ["game development", "gaming"],
}

DISPLAY_NAMES = {
    "html": "HTML", "css": "CSS", "javascript": "JavaScript", "react": "React",
    "node": "Node.js", "php": "PHP", "sql": "SQL", "java": "Java", "python": "Python",
    "c++": "C++", "c": "C", "oop": "OOP", "spring boot": "Spring Boot", "hibernate": "Hibernate",
    "bootstrap": "Bootstrap", "pandas": "Pandas", "numpy": "NumPy", "machine learning": "Machine Learning",
    "deep learning": "Deep Learning", "tensorflow": "TensorFlow", "scikit-learn": "Scikit-learn", "pytorch": "PyTorch",
    "nlp": "NLP", "excel": "Excel", "powerbi": "Power BI", "tableau": "Tableau",
    "statistics": "Statistics", "networking": "Networking", "linux": "Linux",
    "security": "Cybersecurity", "firewalls": "Firewalls", "siem": "SIEM", "cryptography": "Cryptography",
    "incident response": "Incident Response", "vpn": "VPN",
    "data structures": "DSA", "git": "Git", "api": "APIs", "docker": "Docker",
    "unity": "Unity", "game design": "Game Design", "game physics": "Game Physics",
    "3d modeling": "3D Modeling", "unreal engine": "Unreal Engine",
    "kubernetes": "Kubernetes", "ci/cd": "CI/CD", "aws": "AWS", "azure": "Azure", "gcp": "GCP", "cloud": "Cloud",
    "terraform": "Terraform", "figma": "Design Tools", "agile": "Agile",
    "photoshop": "Photoshop", "illustrator": "Illustrator", "autocad": "AutoCAD",
    "robotics": "Robotics", "finance": "Finance", "accounting": "Accounting",
}

_SKILL_REVERSE = {}
for _canonical, _synonyms in SKILL_ALIASES.items():
    _SKILL_REVERSE[_canonical] = _canonical
    for _syn in _synonyms:
        _SKILL_REVERSE[_syn] = _canonical

_INTEREST_REVERSE = {}
for _canonical, _synonyms in INTEREST_ALIASES.items():
    _INTEREST_REVERSE[_canonical] = _canonical
    for _syn in _synonyms:
        _INTEREST_REVERSE[_syn] = _canonical


def _clean_token(raw):
    t = re.sub(r"\s+", " ", str(raw or "").strip().lower())
    if not t:
        return ""
    cleaned = re.sub(r"[^a-z0-9+#./ ]", "", t).strip()
    return cleaned or t


def normalize_skill(raw):
    """Map one raw user-typed skill token to its canonical form. Unknown
    tokens are returned lightly-cleaned rather than dropped, so a skill
    this app doesn't recognize still shows up honestly in the profile --
    it just won't match any career's requirements (which is exactly the
    'don't mislabel an unknown skill' behavior requested)."""
    t = _clean_token(raw)
    return _SKILL_REVERSE.get(t, t)


def normalize_interest(raw):
    t = _clean_token(raw)
    if t in _INTEREST_REVERSE:
        return _INTEREST_REVERSE[t]
    # an interest phrase that happens to literally be a skill name
    # ("Python") is still useful signal -- fall back to skill space.
    return _SKILL_REVERSE.get(t, t)


def tokenize(raw):
    """Split a comma/slash/semicolon/'and'-separated string into raw
    tokens, WITHOUT splitting on '+' or spaces -- this preserves multi-
    word entries like 'Spring Boot' or 'Machine Learning', and symbol-
    bearing ones like 'C++'."""
    if not raw:
        return []
    parts = re.split(r"[,/;&]+|\band\b", str(raw), flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def display_name(token):
    return DISPLAY_NAMES.get(token, token.title())


def join_and(tokens):
    items = [display_name(t) for t in tokens]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return f"{', '.join(items[:-1])}, and {items[-1]}"


def slugify_title(title):
    """Turn a career title into a stable, URL-safe id, e.g.
    'Frontend Developer' -> 'frontend-developer'. Used as the
    <career_id> in /api/career/<career_id>/skill-gap -- generated
    from the title itself so every career in CAREER_DEFINITIONS gets
    a working id automatically, with nothing hard-coded per career."""
    return re.sub(r"[^a-z0-9]+", "-", str(title or "").strip().lower()).strip("-")


# =====================================================================
# QUALIFICATION SUPPORT (by broad category, not an exact-match reject)
# =====================================================================
QUALIFICATION_KEYWORDS_BY_CATEGORY = {
    "Engineering": ["computer science", "information technology", "b.tech", "btech", "b.e", "be",
                     "engineering", "bca", "mca", "software", "electronics", "cse", "it"],
    "Creative": ["design", "fine arts", "multimedia", "animation", "b.des"],
    "Management": ["business administration", "mba", "management", "bba"],
    "Finance": ["commerce", "finance", "b.com", "bcom", "mba", "accounting"],
    "Government": ["arts", "public administration", "political science", "b.a", "ba"],
}


# =====================================================================
# CAREER DEFINITIONS
# =====================================================================
# Each career lists:
#   required_skills      -- small canonical skill set that defines the role
#                            (denominator for the skill-match score)
#   interest_keywords     -- canonical interests that boost this career
#                            even with no skill overlap yet
#   slug                  -- reused from the CLOSEST existing roadmap
#                            section in templates/roadmaps.html. Many
#                            of the newly added granular titles below
#                            share a slug with a broader existing
#                            section (e.g. Frontend/Web/UI/Full-Stack/
#                            Java/Backend/System-Programmer Developer
#                            all point at "software-engineer"; ML
#                            Engineer/Data Analyst/AI Engineer point at
#                            "data-scientist"; the security cluster
#                            points at "cybersecurity") because the
#                            Roadmap page only has a fixed set of
#                            hand-written sections -- this keeps every
#                            "Roadmap" button working rather than
#                            linking to a page that doesn't exist.
# Order matters for tie-breaks: when two careers land on the same
# final score, the one defined first wins (mirrors a human recruiter
# favoring the more specific/relevant title).
CAREER_DEFINITIONS = [
    {
        "title": "Web Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Build and maintain full websites end-to-end, from markup and styling to basic server-side logic.",
        "salary": "$60,000 - $100,000 / year", "assessment_skill": "HTML",
        "required_skills": ["html", "css", "javascript", "php"],
        "interest_keywords": ["web development"],
        "recommended_skills": ["HTML & CSS", "JavaScript", "PHP / Backend Basics", "Responsive Design", "Git & GitHub"],
    },
    {
        "title": "Frontend Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Turn designs into fast, interactive user interfaces using modern JavaScript frameworks.",
        "salary": "$70,000 - $120,000 / year", "assessment_skill": "JavaScript",
        "required_skills": ["html", "css", "javascript", "react"],
        "interest_keywords": ["web development", "ui ux design"],
        "recommended_skills": ["HTML & CSS", "JavaScript", "React", "State Management", "Responsive Design"],
    },
    {
        "title": "UI Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Bridge design and code -- implement pixel-accurate, accessible interfaces from design systems.",
        "salary": "$65,000 - $110,000 / year", "assessment_skill": "CSS",
        "required_skills": ["html", "css", "javascript", "figma"],
        "interest_keywords": ["web development", "ui ux design"],
        "recommended_skills": ["HTML & CSS", "JavaScript", "Design Systems", "Figma Handoff", "Accessibility (a11y)"],
    },
    {
        "title": "Java Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Design and build enterprise applications and APIs on the Java / Spring ecosystem.",
        "salary": "$80,000 - $135,000 / year", "assessment_skill": "Java",
        "required_skills": ["java", "spring boot", "sql", "hibernate"],
        "interest_keywords": [],
        "recommended_skills": ["Core Java", "Spring Boot", "Hibernate / JPA", "SQL & Databases", "REST APIs"],
    },
    {
        "title": "Backend Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Build the servers, APIs, and databases that power applications behind the scenes.",
        "salary": "$85,000 - $140,000 / year", "assessment_skill": "SQL",
        "required_skills": ["java", "node", "sql", "api"],
        "interest_keywords": ["web development"],
        "recommended_skills": ["API Design", "SQL & Databases", "Server-side Language (Java/Node)", "Authentication", "System Design"],
    },
    {
        "title": "Software Engineer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Build modern software products, web applications, and robust backend systems.",
        "salary": "$85,000 - $140,000 / year", "assessment_skill": "Python",
        "required_skills": ["c++", "java", "python", "data structures", "oop"],
        "interest_keywords": [],
        "recommended_skills": ["Python / Java / C++", "Data Structures", "System Design", "Git & GitHub", "REST APIs"],
    },
    {
        "title": "Full Stack Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Own both the frontend interface and the backend services that power it.",
        "salary": "$90,000 - $145,000 / year", "assessment_skill": "JavaScript",
        "required_skills": ["html", "css", "react", "node", "sql"],
        "interest_keywords": ["web development"],
        "recommended_skills": ["React", "Node.js", "SQL & Databases", "REST APIs", "Git & GitHub"],
    },
    {
        "title": "C++ Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Write performance-critical applications, game engines, and system tools in modern C++.",
        "salary": "$78,000 - $128,000 / year", "assessment_skill": "C++",
        "required_skills": ["c++", "oop", "data structures", "dbms"],
        "interest_keywords": [],
        "recommended_skills": ["Modern C++", "OOP", "Data Structures & Algorithms", "Memory Management", "DBMS"],
    },
    {
        "title": "System Programmer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Write low-level, performance-critical software close to the operating system and hardware.",
        "salary": "$80,000 - $130,000 / year", "assessment_skill": "C++",
        "required_skills": ["c", "c++", "data structures", "linux"],
        "interest_keywords": [],
        "recommended_skills": ["C / C++", "Data Structures & Algorithms", "Operating Systems", "Memory Management", "Linux Systems"],
    },
    {
        "title": "Game Developer", "slug": "software-engineer", "category": "Engineering",
        "summary": "Design and build interactive games -- from core gameplay systems to 3D worlds and physics.",
        "salary": "$65,000 - $115,000 / year", "assessment_skill": "C++",
        "required_skills": ["c++", "oop", "unity", "game design", "game physics", "3d modeling", "unreal engine", "git"],
        "interest_keywords": ["game development"],
        "recommended_skills": ["C++ & OOP", "Unity Engine", "Unreal Engine", "Game Physics", "3D Modeling"],
    },
    {
        "title": "Data Scientist", "slug": "data-scientist", "category": "Engineering",
        "summary": "Extract deep insights from complex data and build predictive machine learning models.",
        "salary": "$90,000 - $150,000 / year", "assessment_skill": "Python",
        "required_skills": ["python", "pandas", "numpy", "machine learning"],
        "interest_keywords": ["data science", "artificial intelligence", "machine learning"],
        "recommended_skills": ["Python & Pandas", "Machine Learning", "SQL & Databases", "Data Visualization", "Statistics"],
    },
    {
        "title": "Machine Learning Engineer", "slug": "data-scientist", "category": "Engineering",
        "summary": "Take ML models from notebook to production -- training pipelines, serving, and monitoring.",
        "salary": "$95,000 - $160,000 / year", "assessment_skill": "Python",
        "required_skills": ["python", "machine learning", "tensorflow", "numpy"],
        "interest_keywords": ["artificial intelligence", "machine learning"],
        "recommended_skills": ["TensorFlow / PyTorch", "Model Deployment", "Python & NumPy", "MLOps", "Deep Learning"],
    },
    {
        "title": "Data Analyst", "slug": "data-scientist", "category": "Engineering",
        "summary": "Turn raw business data into dashboards and reports that drive decisions.",
        "salary": "$65,000 - $105,000 / year", "assessment_skill": "SQL",
        "required_skills": ["sql", "excel", "python", "pandas", "statistics"],
        "interest_keywords": ["data science"],
        "recommended_skills": ["SQL & Excel", "Power BI / Tableau", "Data Visualization", "Statistics", "Python Basics"],
    },
    {
        "title": "AI Engineer", "slug": "data-scientist", "category": "Engineering",
        "summary": "Build applied AI systems -- from deep learning models to LLM-powered products.",
        "salary": "$100,000 - $165,000 / year", "assessment_skill": "Python",
        "required_skills": ["python", "deep learning", "nlp", "tensorflow"],
        "interest_keywords": ["artificial intelligence"],
        "recommended_skills": ["Deep Learning", "NLP / LLMs", "TensorFlow / PyTorch", "Python", "Mathematics & Calculus"],
    },
    {
        "title": "Cybersecurity Analyst", "slug": "cybersecurity", "category": "Engineering",
        "summary": "Monitor, detect, and respond to security threats across networks and applications.",
        "salary": "$80,000 - $130,000 / year", "assessment_skill": "Networking",
        "required_skills": ["networking", "linux", "security", "siem"],
        "interest_keywords": ["cybersecurity"],
        "recommended_skills": ["Network Security", "SIEM Tools", "Linux Systems", "Vulnerability Testing", "Ethical Hacking"],
    },
    {
        "title": "Security Engineer", "slug": "cybersecurity", "category": "Engineering",
        "summary": "Design and harden secure systems, infrastructure, and cloud environments.",
        "salary": "$95,000 - $150,000 / year", "assessment_skill": "Linux",
        "required_skills": ["security", "networking", "linux", "cryptography"],
        "interest_keywords": ["cybersecurity"],
        "recommended_skills": ["Cryptography", "Secure Architecture", "Cloud Security", "Linux Systems", "Networking"],
    },
    {
        "title": "SOC Analyst", "slug": "cybersecurity", "category": "Engineering",
        "summary": "Triage security alerts and lead incident response from a security operations center.",
        "salary": "$65,000 - $105,000 / year", "assessment_skill": "Networking",
        "required_skills": ["security", "networking", "linux", "incident response"],
        "interest_keywords": ["cybersecurity"],
        "recommended_skills": ["Incident Response", "SIEM Tools", "Threat Hunting", "Networking", "Linux Systems"],
    },
    {
        "title": "Network Security Engineer", "slug": "cybersecurity", "category": "Engineering",
        "summary": "Design and defend enterprise network infrastructure against intrusion.",
        "salary": "$85,000 - $135,000 / year", "assessment_skill": "Networking",
        "required_skills": ["networking", "security", "firewalls", "vpn"],
        "interest_keywords": ["cybersecurity"],
        "recommended_skills": ["Firewalls & VPNs", "Network Architecture", "Routing & Switching", "Security Monitoring", "Linux Systems"],
    },
    {
        "title": "DevOps Engineer", "slug": "devops-engineer", "category": "Engineering",
        "summary": "Automate deployment pipelines and manage cloud infrastructure scalability.",
        "salary": "$95,000 - $155,000 / year", "assessment_skill": "Linux",
        "required_skills": ["docker", "kubernetes", "ci/cd", "cloud"],
        "interest_keywords": ["devops", "cloud computing"],
        "recommended_skills": ["Docker & Kubernetes", "CI/CD Pipelines", "AWS / Azure", "Terraform", "Linux Scripting"],
    },
    {
        "title": "Cloud Engineer", "slug": "cloud-engineer", "category": "Engineering",
        "summary": "Architect, migrate, and secure cloud environments across enterprise platforms.",
        "salary": "$90,000 - $145,000 / year", "assessment_skill": "Python",
        "required_skills": ["aws", "azure", "gcp", "linux", "networking"],
        "interest_keywords": ["cloud computing"],
        "recommended_skills": ["AWS / GCP / Azure", "Cloud Architecture", "Docker", "Identity & Access Control", "Networking"],
    },
    {
        "title": "UI / UX Designer", "slug": "uiux", "category": "Creative",
        "summary": "Craft visually captivating interfaces and seamless user experiences for digital products.",
        "salary": "$70,000 - $115,000 / year", "assessment_skill": "HTML",
        "required_skills": ["figma", "html", "css", "javascript"],
        "interest_keywords": ["ui ux design"],
        "recommended_skills": ["Figma & Adobe XD", "User Research", "Wireframing & Prototyping", "Design Systems", "HTML/CSS"],
    },
    {
        "title": "Project Manager", "slug": "project-manager", "category": "Management",
        "summary": "Lead cross-functional teams, manage project lifecycles, and deliver key initiatives.",
        "salary": "$85,000 - $135,000 / year", "assessment_skill": "Python",
        "required_skills": ["agile", "stakeholder management", "budgeting", "risk management"],
        "interest_keywords": [],
        "recommended_skills": ["Agile / Scrum", "Jira & Trello", "Risk Management", "Stakeholder Communication", "Budgeting"],
    },
    {
        "title": "Business Analyst", "slug": "business-analyst", "category": "Management",
        "summary": "Translate strategic business needs into technical requirements and actionable data dashboards.",
        "salary": "$75,000 - $120,000 / year", "assessment_skill": "SQL",
        "required_skills": ["sql", "excel", "powerbi", "requirements analysis", "process mapping"],
        "interest_keywords": [],
        "recommended_skills": ["SQL & Excel", "Process Mapping", "Requirements Analysis", "PowerBI / Tableau", "KPI Tracking"],
    },
    {
        "title": "Financial Analyst", "slug": "financial-analyst", "category": "Finance",
        "summary": "Evaluate financial health, build quantitative financial models, and advise investment decisions.",
        "salary": "$78,000 - $125,000 / year", "assessment_skill": "Excel",
        "required_skills": ["finance", "excel", "accounting"],
        "interest_keywords": [],
        "recommended_skills": ["Financial Modeling", "Advanced Excel", "Corporate Finance", "Valuation Analysis", "Accounting"],
    },
    {
        "title": "Civil Engineer", "slug": "civil-engineer", "category": "Engineering",
        "summary": "Design, plan, and manage construction projects for civil infrastructure.",
        "salary": "$70,000 - $115,000 / year", "assessment_skill": "C++",
        "required_skills": ["autocad", "robotics"],
        "interest_keywords": [],
        "recommended_skills": ["AutoCAD & REVIT", "Structural Analysis", "Project Costing", "Site Engineering", "Surveying"],
    },
    {
        "title": "Mechanical Engineer", "slug": "mechanical-engineer", "category": "Engineering",
        "summary": "Design mechanical components, robotics systems, and advanced manufacturing processes.",
        "salary": "$72,000 - $118,000 / year", "assessment_skill": "C++",
        "required_skills": ["autocad", "robotics"],
        "interest_keywords": [],
        "recommended_skills": ["SolidWorks & CAD", "FEA Analysis", "Thermodynamics", "Robotics & Automation", "Manufacturing"],
    },
    {
        "title": "Graphic Designer", "slug": "graphic-designer", "category": "Creative",
        "summary": "Create compelling brand identities, visual graphics, and digital design media.",
        "salary": "$60,000 - $95,000 / year", "assessment_skill": "HTML",
        "required_skills": ["photoshop", "illustrator", "figma"],
        "interest_keywords": [],
        "recommended_skills": ["Adobe Photoshop", "Adobe Illustrator", "Brand Strategy", "Typography", "Digital Art"],
    },
    {
        "title": "AI Researcher", "slug": "ai-researcher", "category": "Engineering",
        "summary": "Develop state-of-the-art AI architectures, large language models, and computer vision systems.",
        "salary": "$100,000 - $180,000 / year", "assessment_skill": "Python",
        "required_skills": ["python", "deep learning", "tensorflow", "pytorch", "nlp"],
        "interest_keywords": ["artificial intelligence"],
        "recommended_skills": ["PyTorch & TensorFlow", "Neural Networks", "NLP & LLMs", "Mathematics & Calculus", "Python"],
    },
    {
        "title": "Product Manager", "slug": "product-manager", "category": "Management",
        "summary": "Define product vision, analyze market opportunities, and lead feature execution.",
        "salary": "$95,000 - $160,000 / year", "assessment_skill": "Python",
        "required_skills": ["agile", "product strategy", "roadmap planning", "user research"],
        "interest_keywords": [],
        "recommended_skills": ["Product Strategy", "User Analytics", "Roadmap Planning", "Feature Prioritization", "A/B Testing"],
    },
    {
        "title": "Research / Government Career", "slug": "civil-services", "category": "Government",
        "summary": "Serve in strategic public policy, government research, and administrative decision-making roles.",
        "salary": "$65,000 - $110,000 / year", "assessment_skill": "Python",
        "required_skills": ["excel", "statistics"],
        "interest_keywords": [],
        "recommended_skills": ["Policy Analysis", "General Studies", "Analytical Writing", "Public Administration", "Research"],
    },
]

# id -> career dict, generated from every title above. This is what
# makes /api/career/<career_id>/skill-gap work for ANY career without
# a single hard-coded "if career == ..." branch anywhere.
CAREER_BY_ID = {slugify_title(c["title"]): c for c in CAREER_DEFINITIONS}


# =====================================================================
# SKILL GAP ANALYSIS
# =====================================================================
# Two small, GENERIC (skill-level, not career-level) lookup tables.
# Because they're keyed by the same canonical skill tokens used
# everywhere else in this file, they automatically apply to every
# career's required_skills -- adding a new career to CAREER_DEFINITIONS
# needs zero changes here for skill-gap to work correctly.

# Skills not listed default to "medium" importance -- these sets only
# need to capture the clear high/low ends.
SKILL_IMPORTANCE_HIGH = {
    "html", "css", "javascript", "react", "node", "python", "java", "c++", "c", "sql",
    "machine learning", "deep learning", "tensorflow", "pytorch", "nlp",
    "security", "networking", "linux", "aws", "azure", "gcp",
    "docker", "kubernetes", "agile", "figma", "autocad", "photoshop",
    "finance", "statistics", "oop", "data structures", "spring boot", "php",
    "product strategy", "stakeholder management",
    "unity", "unreal engine", "game design",
}
SKILL_IMPORTANCE_LOW = {
    "bootstrap", "vpn", "illustrator", "accounting", "robotics", "terraform", "siem",
}


def skill_importance(token):
    if token in SKILL_IMPORTANCE_HIGH:
        return "high"
    if token in SKILL_IMPORTANCE_LOW:
        return "low"
    return "medium"


COURSE_RECOMMENDATIONS = {
    "html": "HTML5 Fundamentals", "css": "CSS3 & Responsive Design",
    "javascript": "JavaScript Essentials", "react": "React.js Fundamentals",
    "node": "Node.js & Express Bootcamp", "sql": "SQL & Database Design",
    "python": "Python Programming Fundamentals", "java": "Java Programming Fundamentals",
    "c++": "C++ Programming Fundamentals", "c": "C Programming Fundamentals",
    "oop": "Object-Oriented Programming Principles", "spring boot": "Spring Boot for Java Developers",
    "hibernate": "Hibernate & JPA Essentials", "php": "PHP Web Development",
    "figma": "UI/UX Design with Figma", "pandas": "Data Analysis with Pandas",
    "numpy": "NumPy for Data Science", "machine learning": "Machine Learning Fundamentals",
    "deep learning": "Deep Learning Specialization", "tensorflow": "TensorFlow for Deep Learning",
    "scikit-learn": "Scikit-learn for Machine Learning", "pytorch": "PyTorch for Deep Learning",
    "nlp": "Natural Language Processing", "excel": "Advanced Excel for Analysts",
    "powerbi": "Power BI for Business Analytics", "tableau": "Tableau for Data Visualization",
    "statistics": "Statistics for Data Science", "networking": "Computer Networking Basics",
    "linux": "Linux System Administration", "security": "Cybersecurity Fundamentals",
    "firewalls": "Firewall Configuration & Management", "siem": "SIEM Tools & Log Analysis",
    "cryptography": "Applied Cryptography", "incident response": "Incident Response & Threat Hunting",
    "vpn": "VPN & Network Security", "data structures": "Data Structures & Algorithms",
    "git": "Git & GitHub", "api": "REST API Development", "docker": "Docker Containerization",
    "kubernetes": "Kubernetes for Container Orchestration", "ci/cd": "CI/CD Pipelines",
    "aws": "AWS Cloud Practitioner", "azure": "Microsoft Azure Fundamentals",
    "gcp": "Google Cloud Fundamentals", "cloud": "Cloud Computing Essentials",
    "terraform": "Infrastructure as Code with Terraform", "agile": "Agile & Scrum Fundamentals",
    "photoshop": "Adobe Photoshop Essentials", "illustrator": "Adobe Illustrator Essentials",
    "autocad": "AutoCAD Fundamentals", "robotics": "Robotics & Automation Basics",
    "finance": "Financial Modeling Fundamentals", "accounting": "Accounting Principles",
    "bootstrap": "Bootstrap Framework Essentials",
    "unity": "Unity Game Development Fundamentals", "game design": "Game Design Principles",
    "game physics": "Game Physics & Collision Systems", "3d modeling": "3D Modeling for Games",
    "unreal engine": "Unreal Engine Fundamentals",
}


def course_for_skill(token):
    """Every missing skill gets a course -- known skills map to a
    curated title, unknown ones (e.g. a career-specific token not in
    the table) still get a sensible generated title instead of being
    skipped, so no career ever shows an empty recommendation."""
    return COURSE_RECOMMENDATIONS.get(token, f"{display_name(token)} Fundamentals")


def build_skill_gap(career, skill_tokens, assessment_scores):
    """Core Skill Gap Analysis: compares ONE career's required_skills
    against the student's OWN skills (and, where available, their
    assessment scores). Nothing here is career-specific -- swap in
    any career dict from CAREER_DEFINITIONS and it works the same way,
    which is what keeps this dynamic instead of one fixed list."""
    required = career["required_skills"]

    matched_strong, matched_partial, missing = [], [], []
    for token in required:
        if token in skill_tokens:
            score = assessment_scores.get(token)
            # Has the skill, but tested weak on it -- "partially
            # matched" rather than fully strong.
            if score is not None and score < 70:
                matched_partial.append(token)
            else:
                matched_strong.append(token)
        else:
            missing.append(token)

    matched_all = matched_strong + matched_partial
    total = len(required)
    coverage = round((len(matched_all) / total) * 100) if total else 0

    priority_skills = {"high": [], "medium": [], "low": []}
    courses = []
    for token in missing:
        priority = skill_importance(token)
        priority_skills[priority].append(display_name(token))
        courses.append({
            "skill": display_name(token),
            "priority": priority,
            "course": course_for_skill(token),
        })
    severity = {"high": 0, "medium": 1, "low": 2}
    courses.sort(key=lambda c: severity[c["priority"]])

    roadmap = []
    for token in required:
        done = token in matched_strong or token in matched_partial
        roadmap.append({"skill": display_name(token), "status": "done" if done else "learn"})
    roadmap.append({"skill": f"{career['title']} Project", "status": "learn"})
    roadmap.append({"skill": "Portfolio", "status": "learn"})

    return {
        "career": career["title"],
        "career_id": slugify_title(career["title"]),
        "coverage": coverage,
        "matched_skills": [display_name(t) for t in matched_all],
        "missing_skills": [display_name(t) for t in missing],
        "priority_skills": priority_skills,
        "categories": {
            "strong": [display_name(t) for t in matched_strong],
            "partial": [display_name(t) for t in matched_partial],
            "missing": [display_name(t) for t in missing],
        },
        "courses": courses,
        "roadmap": roadmap,
    }


# =====================================================================
# SCORING -- weighted formula:
#   Final Career Score =
#       50% Skill Match + 15% Interest Match + 10% Assessment Score
#     + 10% Qualification Match + 5% CGPA Match + 10% Profile/Other Match
# Every component is normalized to 0-100 first. Skill + interest match
# do the real differentiation between careers; qualification/CGPA/
# assessment are supporting signals that nudge, not decide, the ranking
# (a missing signal defaults to a neutral 50, not 0 or 100, so a student
# who hasn't taken an assessment yet or filled in CGPA isn't penalized).
# =====================================================================
def calculate_skill_match(required_skills, skill_tokens):
    matched = [s for s in required_skills if s in skill_tokens]
    score = (len(matched) / len(required_skills)) * 100 if required_skills else 0
    return score, matched


def calculate_interest_match(career, interest_tokens):
    keywords = career.get("interest_keywords") or []
    if not keywords:
        return 0, []
    matched = [k for k in keywords if k in interest_tokens]
    score = (len(matched) / len(keywords)) * 100 if matched else 0
    return score, matched


def calculate_qualification_match(qualification_text, career):
    keywords = QUALIFICATION_KEYWORDS_BY_CATEGORY.get(career["category"], [])
    if not qualification_text:
        return 50  # unknown -- neutral, not a penalty
    if any(k in qualification_text for k in keywords):
        return 100
    return 40  # has a qualification, just not an obvious match -- still supportive, not a reject


def calculate_cgpa_score(cgpa_value):
    if cgpa_value is None:
        return 50  # unknown -- neutral
    if cgpa_value >= 8.0:
        return 100
    if cgpa_value >= 6.5:
        return 70
    return 40


def calculate_assessment_score(required_skills, assessment_scores):
    relevant = [assessment_scores[s] for s in required_skills if s in assessment_scores]
    if not relevant:
        return 50  # no assessment taken yet -- neutral, doesn't skew the ranking
    return sum(relevant) / len(relevant)


def calculate_profile_other_match(skill_token_count):
    # Small, capped reward for having filled out a fuller skills list --
    # a light "completeness" signal, never a dominant factor.
    return min(100, 30 + skill_token_count * 8)


def calculate_career_score(skill_score, interest_score, assessment_score, qualification_score, cgpa_score, profile_score):
    return (
        0.50 * skill_score
        + 0.15 * interest_score
        + 0.10 * assessment_score
        + 0.10 * qualification_score
        + 0.05 * cgpa_score
        + 0.10 * profile_score
    )


def generate_reason(matched_skills, matched_interests, skill_score):
    if not matched_skills and matched_interests:
        return f"Based on your interest in {join_and(matched_interests)}."
    if skill_score >= 70:
        strength = "Strong match"
    elif skill_score >= 40:
        strength = "Good match"
    else:
        strength = "Emerging match"
    reason = f"{strength} because you have {join_and(matched_skills)} skills."
    if matched_interests:
        reason += f" Also aligned with your interest in {join_and(matched_interests)}."
    return reason


def _latest_assessment_scores(username):
    """Most recent skill-test percentage per normalized skill -- read
    only, doesn't touch the skill assessment feature itself."""
    if not username:
        return {}
    scores = {}
    try:
        records = (
            skill_assessments_collection.find(
                {"user": username, "type": "skill"}, {"_id": 0, "skill": 1, "score": 1, "total": 1, "timestamp": 1}
            ).sort("timestamp", -1)
        )
        seen = set()
        for r in records:
            key = normalize_skill(r.get("skill", ""))
            if not key or key in seen:
                continue
            seen.add(key)
            total = r.get("total") or 0
            if total:
                scores[key] = (r.get("score", 0) / total) * 100
    except Exception:
        return {}
    return scores


def build_recommendations(profile):
    if not profile:
        return []

    skill_tokens = {normalize_skill(t) for t in tokenize(profile.get("skills", "") or "")}
    skill_tokens.discard("")
    interest_tokens = {normalize_interest(t) for t in tokenize(profile.get("interests", "") or "")}
    interest_tokens.discard("")
    qualification_text = str(profile.get("qualification", "") or "").strip().lower()

    cgpa_value = None
    try:
        cgpa_value = float(profile.get("cgpa"))
    except (TypeError, ValueError):
        cgpa_value = None

    assessment_scores = _latest_assessment_scores(profile.get("userId"))

    results = []
    for career in CAREER_DEFINITIONS:
        required = career["required_skills"]
        skill_score, matched_skills = calculate_skill_match(required, skill_tokens)
        interest_score, matched_interests = calculate_interest_match(career, interest_tokens)

        # Zero relevance -> not shown, ever. This is the actual fix for
        # "same 4 careers for everyone": careers with no skill AND no
        # interest overlap are excluded instead of being force-filled
        # by a hard-coded top-4 fallback list (which is what the old
        # code did whenever nothing scored above 0).
        if not matched_skills and not matched_interests:
            continue

        qualification_score = calculate_qualification_match(qualification_text, career)
        cgpa_score = calculate_cgpa_score(cgpa_value)
        assessment_score = calculate_assessment_score(required, assessment_scores)
        profile_score = calculate_profile_other_match(len(skill_tokens))

        final_score = calculate_career_score(
            skill_score, interest_score, assessment_score, qualification_score, cgpa_score, profile_score
        )
        match_pct = max(5, min(98, round(final_score)))

        results.append({
            "title": career["title"],
            "career_id": slugify_title(career["title"]),
            "slug": career["slug"],
            "category": career["category"],
            "summary": career["summary"],
            "salary": career["salary"],
            "score": round(final_score, 2),
            "match_percentage": match_pct,
            "reason": generate_reason(matched_skills, matched_interests, skill_score),
            "matched_skills": [display_name(s) for s in matched_skills],
            "assessment_skill": career["assessment_skill"],
            "recommended_skills": career["recommended_skills"],
        })

    # Stable sort: equal match_percentage keeps CAREER_DEFINITIONS order,
    # i.e. the more specific/relevant title (defined earlier) wins ties --
    # e.g. "Java Developer" ranks above the more generic "Software
    # Engineer" when both match a Java-heavy profile equally.
    results.sort(key=lambda r: -r["match_percentage"])
    return results[:4]


@profile_api.route('/profile', methods=['POST'])
def save_profile():
    if 'user' not in session:
        return jsonify({"success": False, "msg": "Not logged in"})

    data = request.json or {}

    profile_collection.update_one(
        {"userId": session['user']},
        {"$set": {
            "userId": session['user'],
            "name": data.get("name"),
            "cgpa": data.get("cgpa"),
            "qualification": data.get("qualification"),
            "skills": data.get("skills"),
            "interests": data.get("interests")
        }},
        upsert=True
    )

    return jsonify({"success": True})


@profile_api.route('/recommendations', methods=['GET'])
def recommendations():
    if 'user' not in session:
        return jsonify({"success": False, "msg": "Not logged in"}), 401

    profile = profile_collection.find_one({"userId": session['user']})
    if not profile:
        return jsonify({"success": True, "profile": None, "recommendations": []})

    profile_for_scoring = dict(profile)
    profile_for_scoring["userId"] = session['user']
    recs = build_recommendations(profile_for_scoring)
    return jsonify({
        "success": True,
        "profile": {
            "name": profile.get("name"),
            "cgpa": profile.get("cgpa"),
            "qualification": profile.get("qualification"),
            "skills": profile.get("skills"),
            "interests": profile.get("interests")
        },
        "recommendations": recs
    })


@profile_api.route('/api/career/<career_id>/skill-gap', methods=['GET'])
def career_skill_gap(career_id):
    if 'user' not in session:
        return jsonify({"success": False, "msg": "Not logged in"}), 401

    career = CAREER_BY_ID.get(career_id)
    if not career:
        return jsonify({"success": False, "msg": "Unknown career"}), 404

    profile = profile_collection.find_one({"userId": session['user']}) or {}
    skill_tokens = {normalize_skill(t) for t in tokenize(profile.get("skills", "") or "")}
    skill_tokens.discard("")
    assessment_scores = _latest_assessment_scores(session['user'])

    gap = build_skill_gap(career, skill_tokens, assessment_scores)
    return jsonify({"success": True, **gap})
