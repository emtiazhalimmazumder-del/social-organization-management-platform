"""Sample materials, events and quizzes, for demonstrations. Replace them with real data."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import EduEvent, EduRegistration, Material, Quiz, QuizAttempt, QuizQuestion

MATERIALS = [
    # title, subject, level, kind, description, url, topics, copies
    ("Khan Academy: Mathematics (sample)", "Mathematics", "general", "digital",
     "Free video lessons and practice exercises from arithmetic to algebra.",
     "https://www.khanacademy.org/math", "fractions, algebra, geometry, percentages", 0),
    ("BBC Learning English (sample)", "English", "general", "digital",
     "Short lessons on grammar, vocabulary and pronunciation.",
     "https://www.bbc.co.uk/learningenglish", "grammar, tenses, vocabulary", 0),
    ("Khan Academy: Science (sample)", "Science", "general", "digital",
     "Free lessons on physics, chemistry and biology.",
     "https://www.khanacademy.org/science", "photosynthesis, matter, energy, cells", 0),
    ("Code.org: Learn computer science (sample)", "ICT", "general", "digital",
     "Free beginner lessons on programming and how computers work.",
     "https://code.org/", "programming, computers, internet", 0),
    ("National textbooks (sample)", "General", "general", "digital",
     "Official textbooks from the National Curriculum and Textbook Board.",
     "https://nctb.gov.bd/", "textbooks, curriculum", 0),
    ("Class 8 Mathematics workbook, printed (sample)", "Mathematics", "secondary", "physical",
     "Printed practice workbook with solved examples. Collect it from our office.",
     None, "fractions, algebra, percentages", 20),
    ("English grammar practice book, printed (sample)", "English", "secondary", "physical",
     "Printed exercises on tenses, articles and sentence writing.",
     None, "grammar, tenses", 15),
    ("Science experiment kit guide, printed (sample)", "Science", "primary", "physical",
     "Simple experiments you can do at home, with pictures.",
     None, "matter, energy, plants", 10),
]

EVENTS = [
    # kind, title, description, days from now, venue, capacity
    ("seminar", "Study skills for exam season (sample)",
     "How to plan revision, manage time and stay calm before exams.", 9, "Community Hall, Dhaka", 60),
    ("competition", "Inter-school math quiz (sample)",
     "A friendly team quiz on arithmetic and logic. Prizes for the top three.", 21, "Central School Auditorium", 40),
    ("seminar", "Careers after SSC (sample)",
     "Guidance on subject choices and what to study next.", 35, "Online (link sent after registration)", 0),
    ("competition", "English essay writing contest (sample)",
     "Write an essay on a given topic in one hour.", -12, "Library Room 2", 30),
]

QUIZZES = [
    ("Fractions practice (sample)", "Mathematics", "Fractions", "secondary", [
        ("What is 1/2 + 1/4?", ["1/6", "3/4", "2/6", "1/8"], 1, "1/2 = 2/4, so 2/4 + 1/4 = 3/4.", "Adding fractions"),
        ("Which fraction is the largest?", ["1/3", "1/2", "1/4", "1/5"], 1, "With the same top number, a smaller bottom number means a larger fraction.", "Comparing fractions"),
        ("What is 3/4 of 20?", ["12", "15", "16", "5"], 1, "20 divided by 4 is 5, and 5 times 3 is 15.", "Fractions of a number"),
        ("Simplify 6/8.", ["2/3", "3/4", "1/2", "6/4"], 1, "Divide the top and bottom by 2 to get 3/4.", "Simplifying fractions"),
        ("What is 2/3 x 3/5?", ["6/8", "2/5", "5/8", "1/3"], 1, "Multiply the tops (6) and the bottoms (15) to get 6/15, which simplifies to 2/5.", "Multiplying fractions"),
    ]),
    ("Plants and energy (sample)", "Science", "Photosynthesis", "primary", [
        ("Which gas do plants take in for photosynthesis?", ["Oxygen", "Carbon dioxide", "Nitrogen", "Hydrogen"], 1, "Plants take in carbon dioxide and release oxygen.", "Photosynthesis"),
        ("Where does photosynthesis mostly happen?", ["Roots", "Stem", "Leaves", "Flowers"], 2, "Leaves contain chlorophyll, which captures sunlight.", "Photosynthesis"),
        ("What do plants need besides carbon dioxide and water?", ["Sunlight", "Sand", "Salt", "Wind"], 0, "Sunlight provides the energy for the process.", "Photosynthesis"),
        ("Which green substance captures sunlight in leaves?", ["Chlorophyll", "Protein", "Starch", "Sugar"], 0, "Chlorophyll is the green pigment in leaves.", "Plant parts"),
        ("Which part of a plant takes in water from the soil?", ["Leaves", "Roots", "Flowers", "Fruit"], 1, "Roots absorb water and minerals.", "Plant parts"),
    ]),
    ("Tenses and grammar (sample)", "English", "Tenses", "secondary", [
        ("Choose the correct sentence.", ["She go to school.", "She goes to school.", "She going to school.", "She gone to school."], 1, "With 'she', the simple present verb takes -s: goes.", "Simple present"),
        ("What is the past tense of 'write'?", ["Writed", "Wrote", "Written", "Writing"], 1, "'Wrote' is the simple past. 'Written' is the past participle.", "Past tense"),
        ("Fill in: 'I ___ finished my homework already.'", ["has", "have", "am", "was"], 1, "Use 'have' with 'I' in the present perfect.", "Present perfect"),
        ("Which word is an article?", ["Quickly", "The", "Run", "Happy"], 1, "'The', 'a' and 'an' are articles.", "Articles"),
        ("Choose the correct sentence.", ["They was playing.", "They were playing.", "They is playing.", "They be playing."], 1, "Use 'were' with 'they' in the past continuous.", "Past continuous"),
    ]),
]

# quiz index -> chosen options (None = skipped), for the demo member who struggles with fractions
SAMPLE_ATTEMPTS = [(0, [1, 0, 2, 3, 0]), (0, [1, 1, 0, 1, 3]), (1, [1, 2, 0, 0, 1]), (2, [1, 1, 1, 0, 1])]


def seed(db: Session) -> None:
    if db.scalar(select(Material.id).limit(1)):
        return
    admin = db.scalar(select(User).where(User.role == "admin"))
    for title, subject, level, kind, description, url, topics, copies in MATERIALS:
        db.add(Material(title=title, subject=subject, level=level, kind=kind, description=description, url=url,
                        topics=topics, copies_total=copies, copies_available=copies))
    now = datetime.now(timezone.utc)
    events = []
    for kind, title, description, days, venue, capacity in EVENTS:
        event = EduEvent(kind=kind, title=title, description=description, starts_at=now + timedelta(days=days),
                         venue=venue, capacity=capacity, created_by=admin.id if admin else None)
        db.add(event)
        events.append(event)
    db.flush()
    members = [u for u in (db.scalar(select(User).where(User.email == e)) for e in
                           ("nusrat@example.com", "rahim@example.com", "karima@example.com")) if u]
    for event, member_slice in ((events[0], members[:2]), (events[1], members[:1]), (events[3], members)):
        for member in member_slice:
            db.add(EduRegistration(event_id=event.id, user_id=member.id, user_name=member.name))
    db.flush()
    for rank, registration in enumerate(db.scalars(select(EduRegistration).where(EduRegistration.event_id == events[3].id)
                                                   .order_by(EduRegistration.id)), start=1):
        registration.rank, registration.score = rank, 100 - rank * 8
    quizzes = []
    for title, subject, topic, level, questions in QUIZZES:
        quiz = Quiz(owner_id=None, title=title, subject=subject, topic=topic, level=level, source="sample")
        quiz.questions = [QuizQuestion(position=i, text=q, options=options, correct_index=correct, explanation=why, topic=sub)
                          for i, (q, options, correct, why, sub) in enumerate(questions)]
        db.add(quiz)
        quizzes.append(quiz)
    db.flush()
    student = db.scalar(select(User).where(User.email == "nusrat@example.com"))
    if student:
        for index, answers in SAMPLE_ATTEMPTS:
            quiz = quizzes[index]
            score = sum(1 for q, a in zip(quiz.questions, answers) if a == q.correct_index)
            db.add(QuizAttempt(quiz_id=quiz.id, user_id=student.id, score=score, total=len(quiz.questions),
                               answers=answers, explanations={}))
