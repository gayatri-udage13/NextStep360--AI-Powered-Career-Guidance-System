# ----- FILE: assessment_banks.py -----
"""
Static content for the Aptitude and Personality Fit modules.

Unlike the Programming/Skill assessment (which pulls fresh, skill-specific
questions from the web via assessment_scraper.py), aptitude and personality
questions are generic — they don't depend on which programming skill the
user has, so there is nothing to scrape per-skill. They live here as a
plain, hand-written bank so both modules load instantly and never depend
on network access, recommendations, or roadmaps.
"""

import random

# ---------------------------------------------------------------------
# APTITUDE — quantitative reasoning / logical deduction / analytical
# ---------------------------------------------------------------------
APTITUDE_QUESTIONS = [
    {"question": "If a train travels 60 km in 45 minutes, what is its speed in km/h?", "options": ["60 km/h", "70 km/h", "80 km/h", "90 km/h"], "answer": "80 km/h", "difficulty": "Medium"},
    {"question": "What comes next in the series: 2, 6, 12, 20, 30, ?", "options": ["36", "40", "42", "44"], "answer": "42", "difficulty": "Medium"},
    {"question": "If 5 workers can build a wall in 12 days, how many days will 10 workers take?", "options": ["4", "6", "8", "10"], "answer": "6", "difficulty": "Easy"},
    {"question": "A shopkeeper marks an item 40% above cost and gives a 20% discount. What is his profit percentage?", "options": ["10%", "12%", "15%", "20%"], "answer": "12%", "difficulty": "Hard"},
    {"question": "Find the odd one out: Square, Circle, Triangle, Speed", "options": ["Square", "Circle", "Triangle", "Speed"], "answer": "Speed", "difficulty": "Easy"},
    {"question": "If CAT is coded as 3120, how is DOG coded using the same logic (position in alphabet)?", "options": ["4157", "4715", "4157", "4 15 7"], "answer": "4157", "difficulty": "Hard"},
    {"question": "A is the brother of B. B is the sister of C. C is the father of D. How is A related to D?", "options": ["Uncle", "Father", "Grandfather", "Brother"], "answer": "Uncle", "difficulty": "Medium"},
    {"question": "What is 15% of 200?", "options": ["20", "25", "30", "35"], "answer": "30", "difficulty": "Easy"},
    {"question": "Complete the analogy: Pen is to Write as Knife is to ____", "options": ["Sharp", "Cut", "Kitchen", "Metal"], "answer": "Cut", "difficulty": "Easy"},
    {"question": "If the day before yesterday was Thursday, what day is tomorrow?", "options": ["Saturday", "Sunday", "Monday", "Friday"], "answer": "Sunday", "difficulty": "Medium"},
    {"question": "A number increased by 20% gives 96. What is the original number?", "options": ["76", "78", "80", "82"], "answer": "80", "difficulty": "Medium"},
    {"question": "Which number should replace the question mark: 3, 9, 27, 81, ?", "options": ["162", "216", "243", "324"], "answer": "243", "difficulty": "Easy"},
    {"question": "If all Bloops are Razzies and all Razzies are Lazzies, are all Bloops definitely Lazzies?", "options": ["Yes", "No", "Cannot be determined", "Only sometimes"], "answer": "Yes", "difficulty": "Medium"},
    {"question": "A clock shows 3:15. What is the angle between the hour and minute hands?", "options": ["0 degrees", "7.5 degrees", "15 degrees", "30 degrees"], "answer": "7.5 degrees", "difficulty": "Hard"},
    {"question": "Two pipes can fill a tank in 20 and 30 minutes respectively. How long will both take together?", "options": ["10 minutes", "12 minutes", "15 minutes", "18 minutes"], "answer": "12 minutes", "difficulty": "Hard"},
]


def get_aptitude_questions(count=15):
    # Cycle through reshuffled copies if `count` ever exceeds the bank
    # size, so a requested 15-question test never silently comes up short.
    pool = []
    while len(pool) < count:
        chunk = list(APTITUDE_QUESTIONS)
        random.shuffle(chunk)
        pool.extend(chunk)
    out = []
    for item in pool[:count]:
        q = dict(item)
        opts = list(q["options"])
        random.shuffle(opts)
        q["options"] = opts
        out.append(q)
    return out


# ---------------------------------------------------------------------
# PERSONALITY FIT — each option maps to a workplace trait, not a
# right/wrong answer. Result = the trait with the most selections.
# ---------------------------------------------------------------------
PERSONALITY_QUESTIONS = [
    {
        "question": "When starting a new project, you usually:",
        "options": [
            {"text": "Break it down into a detailed step-by-step plan", "trait": "Analytical"},
            {"text": "Brainstorm as many creative directions as possible", "trait": "Creative"},
            {"text": "Check in with the team to align on goals first", "trait": "Collaborative"},
            {"text": "Take charge and assign next steps", "trait": "Leadership"},
        ],
    },
    {
        "question": "Your ideal work environment is one where you can:",
        "options": [
            {"text": "Dive deep into data and solve precise problems", "trait": "Analytical"},
            {"text": "Experiment with new ideas and tools freely", "trait": "Creative"},
            {"text": "Work closely with others toward a shared goal", "trait": "Collaborative"},
            {"text": "Own outcomes and drive decisions", "trait": "Leadership"},
        ],
    },
    {
        "question": "When a project hits an unexpected roadblock, you:",
        "options": [
            {"text": "Analyze the root cause methodically", "trait": "Analytical"},
            {"text": "Look for an unconventional workaround", "trait": "Creative"},
            {"text": "Get the team together to solve it collectively", "trait": "Collaborative"},
            {"text": "Make a quick call and keep things moving", "trait": "Leadership"},
        ],
    },
    {
        "question": "Which task would you enjoy most?",
        "options": [
            {"text": "Debugging a tricky, detail-heavy issue", "trait": "Analytical"},
            {"text": "Designing something new from scratch", "trait": "Creative"},
            {"text": "Mentoring a teammate through a problem", "trait": "Collaborative"},
            {"text": "Presenting a plan to stakeholders", "trait": "Leadership"},
        ],
    },
    {
        "question": "In a team meeting, you're most likely to:",
        "options": [
            {"text": "Ask clarifying, detail-oriented questions", "trait": "Analytical"},
            {"text": "Suggest a fresh angle nobody considered", "trait": "Creative"},
            {"text": "Make sure everyone's voice is heard", "trait": "Collaborative"},
            {"text": "Steer the discussion toward a decision", "trait": "Leadership"},
        ],
    },
    {
        "question": "You feel most accomplished when you:",
        "options": [
            {"text": "Solve a complex problem with a precise answer", "trait": "Analytical"},
            {"text": "Build something original and imaginative", "trait": "Creative"},
            {"text": "Help a team succeed together", "trait": "Collaborative"},
            {"text": "Lead a project to a successful outcome", "trait": "Leadership"},
        ],
    },
    {
        "question": "Given free time at work, you'd rather:",
        "options": [
            {"text": "Optimize or refine an existing process", "trait": "Analytical"},
            {"text": "Prototype a new idea", "trait": "Creative"},
            {"text": "Catch up with teammates on their progress", "trait": "Collaborative"},
            {"text": "Plan the next quarter's priorities", "trait": "Leadership"},
        ],
    },
    {
        "question": "Your teammates would likely describe you as:",
        "options": [
            {"text": "Logical and detail-focused", "trait": "Analytical"},
            {"text": "Imaginative and original", "trait": "Creative"},
            {"text": "Supportive and easy to work with", "trait": "Collaborative"},
            {"text": "Decisive and driven", "trait": "Leadership"},
        ],
    },
    {
        "question": "When reviewing someone else's work, you focus on:",
        "options": [
            {"text": "Whether the logic and numbers hold up", "trait": "Analytical"},
            {"text": "Whether it could be more original or engaging", "trait": "Creative"},
            {"text": "How the feedback will land with them", "trait": "Collaborative"},
            {"text": "Whether it moves the bigger goal forward", "trait": "Leadership"},
        ],
    },
    {
        "question": "Your desk or workspace is usually:",
        "options": [
            {"text": "Organized with clear systems for everything", "trait": "Analytical"},
            {"text": "Full of sketches, notes, and half-finished ideas", "trait": "Creative"},
            {"text": "Set up for easy conversation with others", "trait": "Collaborative"},
            {"text": "Centered around a visible plan or roadmap", "trait": "Leadership"},
        ],
    },
    {
        "question": "When learning something new, you prefer to:",
        "options": [
            {"text": "Study the underlying theory first", "trait": "Analytical"},
            {"text": "Jump in and experiment hands-on", "trait": "Creative"},
            {"text": "Learn alongside others in a group", "trait": "Collaborative"},
            {"text": "Learn just enough to start directing the work", "trait": "Leadership"},
        ],
    },
    {
        "question": "A stressful deadline is approaching. You:",
        "options": [
            {"text": "Break the remaining work into precise tasks", "trait": "Analytical"},
            {"text": "Look for a smarter, unconventional shortcut", "trait": "Creative"},
            {"text": "Rally the team to divide and conquer", "trait": "Collaborative"},
            {"text": "Make the tough calls on what gets cut", "trait": "Leadership"},
        ],
    },
    {
        "question": "You'd rather receive feedback that is:",
        "options": [
            {"text": "Specific and backed by evidence", "trait": "Analytical"},
            {"text": "Open-ended, so you can interpret it your way", "trait": "Creative"},
            {"text": "Delivered kindly, in a conversation", "trait": "Collaborative"},
            {"text": "Direct and focused on outcomes", "trait": "Leadership"},
        ],
    },
    {
        "question": "Which achievement would make you proudest?",
        "options": [
            {"text": "Finding the precise cause of a hard bug", "trait": "Analytical"},
            {"text": "Creating something nobody else thought of", "trait": "Creative"},
            {"text": "Being the reason your team gelled well", "trait": "Collaborative"},
            {"text": "Turning around a struggling project", "trait": "Leadership"},
        ],
    },
]

PERSONA_DESCRIPTIONS = {
    "Analytical": "You thrive on logic, precision, and evidence-based decisions — a natural fit for roles like Data Analyst, Backend Engineer, or QA/Test Engineer.",
    "Creative": "You bring fresh ideas and enjoy building things from scratch — a natural fit for roles like Product Designer, Frontend Developer, or UX Researcher.",
    "Collaborative": "You get energy from working with others and keeping teams aligned — a natural fit for roles like Project Coordinator, Scrum Master, or Customer Success.",
    "Leadership": "You're comfortable owning outcomes and driving decisions — a natural fit for roles like Team Lead, Product Manager, or Engineering Manager.",
}


def get_personality_questions():
    # Return a shuffled copy so option order (and therefore the on-screen
    # order of traits) isn't identical every attempt.
    out = []
    for item in PERSONALITY_QUESTIONS:
        opts = list(item["options"])
        random.shuffle(opts)
        out.append({"question": item["question"], "options": opts})
    random.shuffle(out)
    return out
