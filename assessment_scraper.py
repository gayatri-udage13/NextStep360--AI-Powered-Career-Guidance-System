# ----- FILE: assessment_scraper.py -----
"""
Skill Assessment Web Scraper
=============================
This module is INTENTIONALLY separate from profile_api.py (recommendations)
and backend/recommender.py (roadmaps). Its only job is:

    skill (string)  --->  a fresh batch of MCQ questions for that skill

It does NOT build recommendations, NOT build roadmaps, and NOT talk to the
user profile. That separation is on purpose so the "assessment" concern can
be reused / swapped without touching recommendation or roadmap logic.

Question source
----------------
Questions are pulled live from sanfoundry.com — a long-running, education
focused MCQ site that already publishes thousands of hand-written
"Question / a) b) c) d) / Answer:" style multiple choice sets for Python,
Java, C, C++, JavaScript, SQL/DBMS, Data Structures, Networking, AI/ML,
Cloud Computing, etc. It is the same style of question the project's own
`question python .csv` file was originally collected from, so results stay
consistent with the rest of the app.

Because a live site's HTML can change or be briefly unreachable, every
public function here degrades gracefully to a small local offline pool
instead of ever raising an error up to the Flask route.

Continuously changing questions
--------------------------------
Every call:
  1. runs a *fresh* search against the site (no caching of results),
  2. shuffles which of the matching question-set pages gets opened,
  3. shuffles the question order and option order inside each page,
so two calls back-to-back for the same skill will very rarely return the
same question set in the same order.
"""

import random
import re
import time
from urllib.parse import quote_plus, parse_qs, urlparse, unquote

import requests
from bs4 import BeautifulSoup

REQUEST_TIMEOUT = 8
MIN_QUESTIONS_WANTED = 15

# A real browser User-Agent so sites don't just drop/redirect the request.
# (This was previously referenced below but never defined, which meant
# every single live request raised NameError, was swallowed by the
# broad except-Exception in get_fresh_questions(), and silently fell
# back to the small offline pool every time — i.e. live scraping never
# actually ran. That's why results looked thin/repetitive before.)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# Real question sources this scraper pulls from. Each source is just a
# domain — discovery (STEP 1 below) doesn't rely on each site's own,
# often JS-driven, search box. Instead it runs one search against
# DuckDuckGo's no-JS HTML endpoint scoped to "site:<domain>", which works
# uniformly across every site below. The same generic text parser
# (STEP 2) then works across all of them because educational MCQ articles
# overwhelmingly follow the same "N. question / a) b) c) d) / Answer: x"
# plain-text convention once the HTML is reduced to text.
SOURCES = [
    {"name": "Sanfoundry", "domain": "sanfoundry.com"},
    {"name": "GeeksforGeeks", "domain": "geeksforgeeks.org"},
    {"name": "TutorialsPoint", "domain": "tutorialspoint.com"},
    {"name": "Javatpoint", "domain": "javatpoint.com"},
    {"name": "IndiaBIX", "domain": "indiabix.com"},
    {"name": "Examveda", "domain": "examveda.com"},
    {"name": "IncludeHelp", "domain": "includehelp.com"},
    {"name": "MCQQuestions", "domain": "mcqquestions.com"},
    {"name": "Programiz", "domain": "programiz.com"},
    {"name": "W3Schools", "domain": "w3schools.com"},
]

DDG_SEARCH_URL = "https://html.duckduckgo.com/html/?q={q}"

# One line answers to "answer: <letter>" style
_ANSWER_LINE_RE = re.compile(r"answer\s*[:\-]\s*([a-dA-D])\b", re.IGNORECASE)
_OPTION_LINE_RE = re.compile(r"^\s*([a-dA-D])\s*[\)\.]\s*(.+)$")
_QUESTION_LINE_RE = re.compile(r"^\s*\d{1,3}\s*[\)\.]\s*(.+)$")
_NAV_WORDS = ("login", "sign up", "sign in", "home", "about us", "contact",
              "privacy", "advertise", "courses", "subscribe", "menu")


# ---------------------------------------------------------------------
# STEP 1: find real question-set pages for the requested skill, across
# every configured source (not just one site).
# ---------------------------------------------------------------------
def _unwrap_ddg_redirect(href):
    """DuckDuckGo's HTML results wrap outbound links as
    //duckduckgo.com/l/?uddg=<real-url>&rut=... — pull the real URL out."""
    if href.startswith("//"):
        href = "https:" + href
    if "duckduckgo.com/l/" in href:
        parsed = urlparse(href)
        target = parse_qs(parsed.query).get("uddg")
        if target:
            return unquote(target[0])
    return href


def _discover_pages_for_source(source, skill, limit=4):
    """Search DuckDuckGo (no JS, scrape-friendly) scoped to this one site
    for MCQ pages matching the skill. Using one shared search engine per
    source — instead of each site's own, often JS-rendered search box —
    means every configured domain is discoverable through the same code
    path, without needing to reverse-engineer 10 different search UIs."""
    query = f"{skill} multiple choice questions and answers site:{source['domain']}"
    url = DDG_SEARCH_URL.format(q=quote_plus(query))

    resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    links = []
    for a in soup.select("a.result__a[href], a.result__url[href]"):
        href = _unwrap_ddg_redirect(a.get("href", "").strip())
        text = a.get_text(" ", strip=True).lower()
        if not href or source["domain"] not in href or href in links:
            continue
        if "/category/" in href or "/tag/" in href or "/author/" in href:
            continue
        if any(w in text for w in _NAV_WORDS):
            continue
        links.append(href)

    random.shuffle(links)
    return links[:limit]


def _discover_pages(skill, per_source_limit=3):
    """Fan out across every configured source and combine the results."""
    all_links = []
    sources = list(SOURCES)
    random.shuffle(sources)  # vary which site gets hit first, call to call

    for source in sources:
        try:
            links = _discover_pages_for_source(source, skill, limit=per_source_limit)
            all_links.extend(links)
        except requests.RequestException:
            continue  # one site being down shouldn't block the others
        time.sleep(0.15)  # be polite to the search engine between sites

    random.shuffle(all_links)
    return all_links


# ---------------------------------------------------------------------
# STEP 2: parse a question-set page into structured MCQs
# ---------------------------------------------------------------------
def _parse_page(html, skill, source_label="web"):
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("div.entry-content, article, div.post-content") or soup

    # <br> tags don't produce a text-node newline on their own, so option
    # lines like "a) X<br>b) Y<br>c) Z<br>d) W" would otherwise collapse
    # into one unsplittable line. Turn every <br> into an explicit newline.
    for br in content.find_all("br"):
        br.replace_with("\n")

    raw_text = content.get_text("\n")
    lines = [ln.strip() for ln in raw_text.split("\n") if ln.strip()]

    questions = []
    current_q = None
    current_opts = []

    def flush():
        if current_q and len(current_opts) >= 4:
            letters = {o[0].lower(): o[1] for o in current_opts[:4]}
            questions.append({"q": current_q, "opts": letters, "answer_letter": None})

    for i, line in enumerate(lines):
        q_match = _QUESTION_LINE_RE.match(line)
        opt_match = _OPTION_LINE_RE.match(line)
        ans_match = _ANSWER_LINE_RE.search(line)

        if q_match and len(q_match.group(1).strip()) > 8:
            flush()
            current_q = q_match.group(1).strip()
            current_opts = []
        elif opt_match and current_q:
            current_opts.append((opt_match.group(1).lower(), opt_match.group(2).strip()))
        elif ans_match and current_q:
            if questions and questions[-1]["q"] == current_q:
                questions[-1]["answer_letter"] = ans_match.group(1).lower()
            elif current_opts:
                flush()
                if questions:
                    questions[-1]["answer_letter"] = ans_match.group(1).lower()
                current_q = None
                current_opts = []

    flush()

    cleaned = []
    for item in questions:
        letter = item.get("answer_letter")
        opts = item.get("opts", {})
        if not letter or letter not in opts or len(opts) < 4:
            continue
        option_values = [opts[k] for k in sorted(opts.keys())]
        answer_text = opts[letter]
        random.shuffle(option_values)
        cleaned.append(
            {
                "question": item["q"],
                "options": option_values,
                "answer": answer_text,
                "difficulty": random.choice(["Easy", "Medium", "Hard"]),
                "skill_name": skill,
                "source": f"web:{source_label}",
            }
        )
    return cleaned


# ---------------------------------------------------------------------
# STEP 3: offline safety-net (only used if the live scrape fails)
# ---------------------------------------------------------------------
# Kept fully self-contained here on purpose: this module must not import
# anything from the recommendation engine (profile_api.py) or the roadmap
# engine (backend/recommender.py) — the assessment feature has to work
# even if those other features are broken, removed, or changed.
_OFFLINE_QUESTION_BANK = {
    "python": [
        {"question": "Which statement is used to define a function in Python?", "options": ["function", "def", "fun", "define"], "answer": "def", "difficulty": "Easy"},
        {"question": "What is the output of len([1, 2, 3, 4])?", "options": ["3", "4", "5", "Error"], "answer": "4", "difficulty": "Easy"},
        {"question": "Which data structure preserves insertion order and stores key-value pairs?", "options": ["list", "tuple", "dict", "set"], "answer": "dict", "difficulty": "Medium"},
        {"question": "Which keyword is used to create a class in Python?", "options": ["class", "struct", "object", "type"], "answer": "class", "difficulty": "Medium"},
        {"question": "Which loop is best when you want to execute code for each item in a sequence?", "options": ["for", "while", "repeat", "until"], "answer": "for", "difficulty": "Easy"},
        {"question": "How do you import the math module in Python?", "options": ["import math", "include math", "using math", "require math"], "answer": "import math", "difficulty": "Easy"},
        {"question": "Which of the following is a mutable Python data type?", "options": ["tuple", "list", "str", "frozenset"], "answer": "list", "difficulty": "Medium"},
        {"question": "Which operator is used for exponentiation in Python?", "options": ["^", "**", "pow", "%"], "answer": "**", "difficulty": "Medium"},
        {"question": "What is the result of 'Hello'.upper()?", "options": ["hello", "HELLO", "Hello", "error"], "answer": "HELLO", "difficulty": "Easy"},
        {"question": "Which keyword is used to handle exceptions in Python?", "options": ["try", "catch", "except", "finally"], "answer": "except", "difficulty": "Medium"},
    ],
    "java": [
        {"question": "Which keyword declares a class in Java?", "options": ["class", "object", "define", "struct"], "answer": "class", "difficulty": "Easy"},
        {"question": "What is the default value of a boolean in Java?", "options": ["true", "false", "0", "null"], "answer": "false", "difficulty": "Easy"},
        {"question": "Which exception is thrown when dividing by zero in Java?", "options": ["ArithmeticException", "NullPointerException", "IOException", "IndexOutOfBoundsException"], "answer": "ArithmeticException", "difficulty": "Medium"},
        {"question": "Which collection interface represents a sequence of elements?", "options": ["Map", "List", "Set", "Queue"], "answer": "List", "difficulty": "Medium"},
        {"question": "Which keyword is used to inherit from another class in Java?", "options": ["extends", "implements", "inherits", "uses"], "answer": "extends", "difficulty": "Medium"},
        {"question": "What keyword creates an object instance?", "options": ["new", "make", "create", "instance"], "answer": "new", "difficulty": "Easy"},
        {"question": "Which is the superclass of every class in Java?", "options": ["Object", "Class", "System", "Base"], "answer": "Object", "difficulty": "Medium"},
    ],
    "c": [
        {"question": "Which function is used to allocate memory dynamically in C?", "options": ["alloc()", "malloc()", "new()", "create()"], "answer": "malloc()", "difficulty": "Easy"},
        {"question": "Which header file is required for printf() in C?", "options": ["<stdlib.h>", "<stdio.h>", "<string.h>", "<conio.h>"], "answer": "<stdio.h>", "difficulty": "Easy"},
        {"question": "What is the size of an int on most 32-bit C compilers?", "options": ["1 byte", "2 bytes", "4 bytes", "8 bytes"], "answer": "4 bytes", "difficulty": "Medium"},
        {"question": "Which operator is used to get the address of a variable in C?", "options": ["*", "&", "#", "%"], "answer": "&", "difficulty": "Easy"},
        {"question": "Which keyword is used to prevent a variable's value from being changed in C?", "options": ["static", "const", "final", "readonly"], "answer": "const", "difficulty": "Easy"},
        {"question": "What does the 'sizeof' operator return in C?", "options": ["Memory address", "Size in bytes", "Data type name", "Pointer value"], "answer": "Size in bytes", "difficulty": "Medium"},
        {"question": "Which function frees dynamically allocated memory in C?", "options": ["delete()", "remove()", "free()", "clear()"], "answer": "free()", "difficulty": "Medium"},
    ],
    "c++": [
        {"question": "Which operator allocates dynamic memory in C++?", "options": ["malloc", "new", "alloc", "create"], "answer": "new", "difficulty": "Easy"},
        {"question": "How do you refer to the first element of an array named arr?", "options": ["arr[0]", "arr(1)", "arr.first()", "arr->0"], "answer": "arr[0]", "difficulty": "Easy"},
        {"question": "Which keyword creates a constant variable?", "options": ["const", "constant", "final", "immutable"], "answer": "const", "difficulty": "Easy"},
        {"question": "Which container is best for key-value lookup with unique keys?", "options": ["vector", "map", "list", "set"], "answer": "map", "difficulty": "Medium"},
        {"question": "Which header is required for std::cout?", "options": ["<iostream>", "<stdio.h>", "<string>", "<vector>"], "answer": "<iostream>", "difficulty": "Easy"},
        {"question": "Which symbol is used for the destructor in a C++ class?", "options": ["~", "!", "#", "$"], "answer": "~", "difficulty": "Medium"},
        {"question": "Which keyword allows a class to inherit from another in C++?", "options": [": public", "extends", "implements", "inherits"], "answer": ": public", "difficulty": "Medium"},
    ],
    "c#": [
        {"question": "Which keyword is used to define a namespace in C#?", "options": ["namespace", "package", "module", "using"], "answer": "namespace", "difficulty": "Easy"},
        {"question": "Which method is the entry point of a C# console application?", "options": ["Start()", "Main()", "Run()", "Init()"], "answer": "Main()", "difficulty": "Easy"},
        {"question": "Which keyword prevents a class from being inherited in C#?", "options": ["sealed", "static", "final", "const"], "answer": "sealed", "difficulty": "Medium"},
        {"question": "Which collection type in C# guarantees key uniqueness?", "options": ["List<T>", "Dictionary<TKey,TValue>", "Array", "Queue<T>"], "answer": "Dictionary<TKey,TValue>", "difficulty": "Medium"},
        {"question": "What does 'CLR' stand for in .NET?", "options": ["Common Language Runtime", "Class Library Reference", "Code Level Repository", "Compiled Language Resource"], "answer": "Common Language Runtime", "difficulty": "Medium"},
    ],
    "javascript": [
        {"question": "Which keyword is used to declare a block-scoped variable in modern JS?", "options": ["var", "let", "dim", "set"], "answer": "let", "difficulty": "Easy"},
        {"question": "Which method converts a JSON string into a JavaScript object?", "options": ["JSON.stringify()", "JSON.parse()", "JSON.toObject()", "JSON.convert()"], "answer": "JSON.parse()", "difficulty": "Easy"},
        {"question": "What does '===' check in JavaScript?", "options": ["Value equality only", "Value and Type equality", "Assignment", "Logical AND"], "answer": "Value and Type equality", "difficulty": "Medium"},
        {"question": "Which method adds a new element to the end of an array?", "options": ["push()", "pop()", "shift()", "append()"], "answer": "push()", "difficulty": "Easy"},
        {"question": "Which keyword declares a constant in JavaScript?", "options": ["let", "const", "var", "final"], "answer": "const", "difficulty": "Easy"},
    ],
    "html": [
        {"question": "Which tag is used to create a hyperlink in HTML?", "options": ["<link>", "<a>", "<href>", "<url>"], "answer": "<a>", "difficulty": "Easy"},
        {"question": "Which HTML tag is used to define an internal style sheet?", "options": ["<css>", "<script>", "<style>", "<link>"], "answer": "<style>", "difficulty": "Easy"},
        {"question": "Which attribute specifies an alternate text for an image?", "options": ["title", "alt", "src", "longdesc"], "answer": "alt", "difficulty": "Easy"},
        {"question": "Which tag is used for the largest heading in HTML?", "options": ["<h6>", "<heading>", "<h1>", "<head>"], "answer": "<h1>", "difficulty": "Easy"},
        {"question": "Which HTML element defines navigation links?", "options": ["<nav>", "<navigate>", "<menu>", "<links>"], "answer": "<nav>", "difficulty": "Medium"},
    ],
    "css": [
        {"question": "Which CSS property changes the text color of an element?", "options": ["font-color", "text-color", "color", "foreground-color"], "answer": "color", "difficulty": "Easy"},
        {"question": "Which property is used to control the space between element border and content?", "options": ["margin", "padding", "spacing", "border-space"], "answer": "padding", "difficulty": "Easy"},
        {"question": "Which CSS value makes an element's position fixed relative to the viewport?", "options": ["relative", "absolute", "fixed", "static"], "answer": "fixed", "difficulty": "Medium"},
        {"question": "Which CSS layout model uses main-axis and cross-axis alignment?", "options": ["Grid", "Flexbox", "Float", "Table"], "answer": "Flexbox", "difficulty": "Medium"},
        {"question": "Which selector targets an element with a specific class in CSS?", "options": ["#class", ".class", "*class", "@class"], "answer": ".class", "difficulty": "Easy"},
    ],
    "sql": [
        {"question": "Which SQL clause is used to filter records?", "options": ["WHERE", "ORDER BY", "GROUP BY", "SELECT"], "answer": "WHERE", "difficulty": "Easy"},
        {"question": "Which SQL command is used to fetch data from a table?", "options": ["GET", "FETCH", "SELECT", "OPEN"], "answer": "SELECT", "difficulty": "Easy"},
        {"question": "Which JOIN returns all records when there is a match in either left or right table?", "options": ["INNER JOIN", "FULL OUTER JOIN", "LEFT JOIN", "RIGHT JOIN"], "answer": "FULL OUTER JOIN", "difficulty": "Medium"},
        {"question": "Which aggregate function calculates the total sum of a numeric column?", "options": ["SUM()", "COUNT()", "TOTAL()", "ADD()"], "answer": "SUM()", "difficulty": "Easy"},
        {"question": "Which clause is used to sort the result-set?", "options": ["SORT BY", "ORDER BY", "GROUP BY", "ALIGN BY"], "answer": "ORDER BY", "difficulty": "Easy"},
    ],
    "data structures": [
        {"question": "Which data structure uses LIFO (Last In First Out) ordering?", "options": ["Queue", "Stack", "Array", "Linked List"], "answer": "Stack", "difficulty": "Easy"},
        {"question": "Which data structure uses FIFO (First In First Out) ordering?", "options": ["Stack", "Queue", "Tree", "Graph"], "answer": "Queue", "difficulty": "Easy"},
        {"question": "What is the time complexity of binary search on a sorted array?", "options": ["O(n)", "O(log n)", "O(n^2)", "O(1)"], "answer": "O(log n)", "difficulty": "Medium"},
        {"question": "Which traversal visits a binary tree's root before its children?", "options": ["Inorder", "Postorder", "Preorder", "Level-order"], "answer": "Preorder", "difficulty": "Medium"},
        {"question": "Which data structure is best for constant-time key lookups?", "options": ["Array", "Linked List", "Hash Table", "Stack"], "answer": "Hash Table", "difficulty": "Medium"},
    ],
    "networking": [
        {"question": "Which layer of the OSI model handles routing?", "options": ["Data Link", "Network", "Transport", "Session"], "answer": "Network", "difficulty": "Medium"},
        {"question": "Which protocol is used to translate domain names into IP addresses?", "options": ["FTP", "DNS", "HTTP", "SMTP"], "answer": "DNS", "difficulty": "Easy"},
        {"question": "Which protocol guarantees reliable, ordered delivery of data?", "options": ["UDP", "IP", "TCP", "ICMP"], "answer": "TCP", "difficulty": "Medium"},
        {"question": "What does 'IP' stand for in networking?", "options": ["Internet Protocol", "Internal Process", "Instance Pointer", "Interface Port"], "answer": "Internet Protocol", "difficulty": "Easy"},
        {"question": "Which device connects multiple networks and routes traffic between them?", "options": ["Switch", "Hub", "Router", "Repeater"], "answer": "Router", "difficulty": "Easy"},
    ],
    "machine learning": [
        {"question": "Which type of learning uses labeled training data?", "options": ["Unsupervised learning", "Supervised learning", "Reinforcement learning", "Semi-random learning"], "answer": "Supervised learning", "difficulty": "Easy"},
        {"question": "Which algorithm is commonly used for classification problems?", "options": ["Linear Regression", "K-Means", "Logistic Regression", "PCA"], "answer": "Logistic Regression", "difficulty": "Medium"},
        {"question": "What does 'overfitting' mean in machine learning?", "options": ["Model performs well on new data", "Model fits training data too closely and generalizes poorly", "Model is too simple", "Model has no parameters"], "answer": "Model fits training data too closely and generalizes poorly", "difficulty": "Medium"},
        {"question": "Which technique reduces the number of input features?", "options": ["Dimensionality reduction", "Data augmentation", "Batch normalization", "Regularization"], "answer": "Dimensionality reduction", "difficulty": "Medium"},
        {"question": "Which metric is commonly used to evaluate classification models?", "options": ["Mean Squared Error", "R-squared", "Accuracy", "Standard Deviation"], "answer": "Accuracy", "difficulty": "Easy"},
    ],
    "cloud": [
        {"question": "What does 'IaaS' stand for in cloud computing?", "options": ["Infrastructure as a Service", "Internet as a Service", "Interface as a Service", "Integration as a Service"], "answer": "Infrastructure as a Service", "difficulty": "Easy"},
        {"question": "Which AWS service provides scalable object storage?", "options": ["EC2", "S3", "RDS", "Lambda"], "answer": "S3", "difficulty": "Medium"},
        {"question": "Which term describes automatically adjusting compute resources based on demand?", "options": ["Load balancing", "Auto scaling", "Failover", "Replication"], "answer": "Auto scaling", "difficulty": "Medium"},
        {"question": "Which cloud service model gives you the most control over the OS and runtime?", "options": ["SaaS", "PaaS", "IaaS", "FaaS"], "answer": "IaaS", "difficulty": "Medium"},
        {"question": "Which AWS service lets you run code without provisioning servers?", "options": ["EC2", "Lambda", "S3", "VPC"], "answer": "Lambda", "difficulty": "Easy"},
    ],
    "git": [
        {"question": "Which command creates a new local Git repository?", "options": ["git start", "git init", "git create", "git new"], "answer": "git init", "difficulty": "Easy"},
        {"question": "Which command stages changes for the next commit?", "options": ["git add", "git commit", "git stage", "git push"], "answer": "git add", "difficulty": "Easy"},
        {"question": "Which command creates a new branch in Git?", "options": ["git branch <name>", "git new <name>", "git checkout <name>", "git fork <name>"], "answer": "git branch <name>", "difficulty": "Medium"},
        {"question": "Which command merges changes from another branch into the current one?", "options": ["git join", "git merge", "git combine", "git pull-request"], "answer": "git merge", "difficulty": "Medium"},
        {"question": "Which command shows the commit history?", "options": ["git history", "git log", "git commits", "git show"], "answer": "git log", "difficulty": "Easy"},
    ],
    "linux": [
        {"question": "Which command lists files and directories in Linux?", "options": ["dir", "ls", "list", "show"], "answer": "ls", "difficulty": "Easy"},
        {"question": "Which command changes file permissions in Linux?", "options": ["chperm", "chmod", "chown", "permit"], "answer": "chmod", "difficulty": "Medium"},
        {"question": "Which command displays the current working directory?", "options": ["cwd", "pwd", "dir", "path"], "answer": "pwd", "difficulty": "Easy"},
        {"question": "Which command is used to search for a pattern inside files?", "options": ["find", "grep", "search", "locate"], "answer": "grep", "difficulty": "Medium"},
        {"question": "Which command displays running processes in Linux?", "options": ["ps", "proc", "tasks", "jobs"], "answer": "ps", "difficulty": "Easy"},
    ],
    "general": [
        {"question": "Which of these is a widely used version control system?", "options": ["Git", "Photoshop", "Excel", "Figma"], "answer": "Git", "difficulty": "Easy"},
        {"question": "What does 'API' stand for?", "options": ["Application Programming Interface", "Advanced Program Instruction", "Automated Process Integration", "Application Process Index"], "answer": "Application Programming Interface", "difficulty": "Easy"},
        {"question": "Which of the following best describes 'debugging'?", "options": ["Writing new features", "Finding and fixing errors in code", "Designing a database", "Deploying an application"], "answer": "Finding and fixing errors in code", "difficulty": "Easy"},
        {"question": "What is the purpose of version control systems like Git?", "options": ["To design UI mockups", "To track and manage changes to code over time", "To compile code faster", "To host websites"], "answer": "To track and manage changes to code over time", "difficulty": "Medium"},
        {"question": "Which term describes breaking a program into small, reusable functions?", "options": ["Modularity", "Redundancy", "Obfuscation", "Serialization"], "answer": "Modularity", "difficulty": "Medium"},
    ],
}


# Ordered (specific-first) matching rules: (match_fn, bank_key)
def _resolve_bank_key(skill):
    raw = (skill or "").strip().lower()
    raw = re.sub(r"[^a-z0-9#+. ]", " ", raw)
    raw = re.sub(r"\s+", " ", raw).strip()

    if not raw:
        return "general"

    # Exact / substring checks, most specific first so e.g. "c++" never
    # falls through to the plain "c" bucket.
    checks = [
        (lambda s: "c#" in s or "csharp" in s, "c#"),
        (lambda s: "c++" in s or "cpp" in s, "c++"),
        (lambda s: "javascript" in s or re.search(r"\bjs\b", s) or "react" in s or "node" in s or "typescript" in s, "javascript"),
        (lambda s: "java" in s, "java"),
        (lambda s: "html" in s, "html"),
        (lambda s: "css" in s, "css"),
        (lambda s: "sql" in s or "database" in s or "dbms" in s, "sql"),
        (lambda s: "data structure" in s or s == "dsa" or "algorithm" in s, "data structures"),
        (lambda s: "network" in s, "networking"),
        (lambda s: "machine learning" in s or s == "ml" or s == "ai" or "artificial intelligence" in s or "deep learning" in s, "machine learning"),
        (lambda s: "cloud" in s or "aws" in s or "azure" in s or " gcp" in s or s == "gcp", "cloud"),
        (lambda s: s == "git" or "git " in s or s.startswith("git"), "git"),
        (lambda s: "linux" in s or "unix" in s or "bash" in s or "shell" in s, "linux"),
        (lambda s: re.fullmatch(r"c", s) is not None or "c programming" in s or "c language" in s, "c"),
        (lambda s: "python" in s, "python"),
    ]

    for match_fn, key in checks:
        if match_fn(raw):
            return key

    if raw in _OFFLINE_QUESTION_BANK:
        return raw

    # Truly unknown skill: use honest, language-neutral CS fundamentals
    # instead of silently mislabeling it as Python.
    return "general"


def _offline_fallback(skill, count):
    key = _resolve_bank_key(skill)
    base_pool = list(_OFFLINE_QUESTION_BANK.get(key, _OFFLINE_QUESTION_BANK["general"]))

    # Some banks have fewer than `count` hand-written items. Rather than
    # silently truncating (and returning fewer than the requested 15
    # questions), cycle through reshuffled copies of the pool so the
    # offline safety-net can still fill a full 15-question set; this only
    # ever runs when live scraping across all 9 sources came up short.
    pool = []
    while len(pool) < count:
        chunk = list(base_pool)
        random.shuffle(chunk)
        pool.extend(chunk)

    out = []
    for item in pool[:count]:
        q = dict(item)
        q["skill_name"] = skill
        q["source"] = "offline-fallback"
        out.append(q)
    return out


# ---------------------------------------------------------------------
# PUBLIC ENTRY POINT
# ---------------------------------------------------------------------
def get_fresh_questions(skill, count=15):
    """
    Fetch `count` fresh MCQ questions for `skill` from the live web source.
    Always returns a list of dicts:
        {question, options[4], answer, difficulty, skill_name, source}
    Never raises — falls back to a small offline pool on any failure.
    """
    skill = (skill or "Python").strip() or "Python"
    collected = []

    try:
        pages = _discover_pages(skill)
        for page_url in pages:
            if len(collected) >= max(count, MIN_QUESTIONS_WANTED):
                break
            try:
                r = requests.get(page_url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
                r.raise_for_status()
                domain_label = next(
                    (s["domain"] for s in SOURCES if s["domain"] in page_url), "web"
                )
                parsed = _parse_page(r.text, skill, source_label=domain_label)
                collected.extend(parsed)
            except requests.RequestException:
                continue
            time.sleep(0.2)  # be polite between requests
    except requests.RequestException:
        pass
    except Exception:
        pass

    random.shuffle(collected)

    if len(collected) < count:
        needed = count - len(collected)
        collected.extend(_offline_fallback(skill, needed))

    if not collected:
        collected = _offline_fallback(skill, count)

    random.shuffle(collected)
    return collected[:count] if collected else []
