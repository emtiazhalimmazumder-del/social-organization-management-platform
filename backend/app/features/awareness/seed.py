"""Starter articles and support resources. Please have a person who knows the subject read every article and check
every phone number before relying on them. The numbers below come from public sources and are marked as not yet verified."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import Article, SupportResource

ARTICLES = [
    ("What the law says about the age of marriage", "law", "all",
     "In Bangladesh the legal minimum age for marriage is 18 for women and 21 for men, and child marriage is an offence.",
     "**The minimum age**\n\nUnder the Child Marriage Restraint Act 2017 the legal minimum age to marry is **18 for women and 21 for men**. A marriage below these ages is a child marriage, and arranging one can be punished by law.\n\n"
     "**Special cases**\n\nThe law contains a provision for \"special circumstances\" that allows marriage below the minimum age in the interest of the young person, with a court order and the parents' consent. This provision is debated, and it does not make early marriage safe or advisable.\n\n"
     "**What you can do**\n\n- Keep a birth certificate or other proof of age.\n- If you hear of a planned child marriage, tell a trusted adult, your local government office or a helpline from our directory.\n- Ask a legal aid service about your situation. This article is general information, not legal advice."),
    ("Early pregnancy and health", "health", "young_woman,parent,teacher_or_leader",
     "A girl's body is still growing, and pregnancy and childbirth at a young age can be more dangerous for her and her baby.",
     "**Why age matters**\n\nGirls who become pregnant while still growing can face a higher chance of complications during pregnancy and childbirth, and their babies can face more health problems too.\n\n"
     "**Good care helps**\n\n- Regular check-ups during pregnancy with a doctor, nurse or trained midwife.\n- Enough nutritious food and rest.\n- Going to a health centre early if something feels wrong.\n\n"
     "**Wellbeing too**\n\nBecoming a wife and mother very young can bring stress, loneliness and worry. Talking to someone you trust, or a counselling service, can help.\n\nThis is general information, not medical advice. A health worker can answer personal questions."),
    ("Staying in school: why education matters", "education", "young_woman,young_man,parent",
     "Finishing school gives young people more choices, and often more income and independence later in life.",
     "**Education opens doors**\n\nYoung people who stay in school have more choices about work, marriage and family. Many girls who marry early leave school and find it hard to return.\n\n"
     "**Ways to keep studying**\n\n- Ask your school or the local education office about stipends or other support for students.\n- Talk with a teacher you trust if your family is considering ending your studies.\n- Look at skills training and evening classes if full-time school is difficult.\n\n"
     "**For families**\n\nEducation is an investment that can help the whole family in the future."),
    ("Your rights and your safety", "rights", "young_woman,young_man,friend",
     "Every person has the right to be safe and to be heard in decisions about their own life.",
     "**You have a voice**\n\nMarriage is a major life decision. Being married very young can reduce a person's freedom to continue education, work, or make choices about their own body and future.\n\n"
     "**Safety**\n\nSome young brides face pressure, isolation or violence at home. This is never their fault.\n\n"
     "**If you are worried**\n\n- Tell a trusted adult such as a teacher, relative or neighbour.\n- Use a helpline from our directory. Calls are meant to be confidential.\n- If someone is in immediate danger, call the national emergency number."),
    ("How to support a friend who may be forced to marry", "support", "friend,young_woman,young_man",
     "Listen, stay calm, and help your friend reach trusted adults and services. Do not confront their family alone.",
     "**Listen first**\n\nLet your friend talk without judging. Believe them, and thank them for trusting you.\n\n"
     "**Help them find support**\n\n- Share a helpline or legal aid number from our directory.\n- Encourage them to speak to a teacher, counsellor or another adult they trust.\n- Offer to go with them.\n\n"
     "**Be careful**\n\n- Do not promise to keep it secret if their safety is at risk. Explain that you want to get help.\n- Do not confront the family alone. It can make things more dangerous.\n- If the wedding is about to happen or someone is in danger, call the emergency number or ask a trusted adult to act immediately."),
    ("For parents: why families consider early marriage, and other paths", "families", "parent",
     "Worries about money, safety and social pressure are real. There are other ways to protect a daughter or son.",
     "**Understanding the pressure**\n\nFamilies often consider early marriage because of poverty, fear for a daughter's safety, dowry pressure, or expectations in the community. These worries are real.\n\n"
     "**Other paths**\n\n- Ask about stipends and support for students, and about skills training.\n- Speak with teachers and respected community members about your concerns.\n- Remember that the law sets 18 and 21 as the minimum ages, and early marriage can affect health and education.\n\n"
     "**You are not alone**\n\nCommunity groups and helplines can talk through options with you."),
    ("For teachers and community leaders: how you can help", "support", "teacher_or_leader",
     "Teachers and community leaders are trusted voices. Talking openly and knowing where to refer students makes a difference.",
     "**Create a safe space**\n\nStudents are more likely to ask for help when they know a teacher will listen without blame.\n\n"
     "**What you can do**\n\n- Talk about the law and about health and education in class and in community meetings.\n- Notice students who suddenly stop attending, and gently ask whether something is wrong.\n- Know the helplines and local offices in our directory, and share them.\n- If a child is in danger, involve the police or the local government administration.\n\n"
     "**Respect privacy**\n\nShare a student's story only with the people who need it to help them."),
    ("Boys and men: your part in ending early marriage", "rights", "young_man,parent,teacher_or_leader",
     "Young men are affected by early marriage too, and men can help change expectations in their families and communities.",
     "**It affects boys too**\n\nThe legal minimum age for men is 21. Young husbands can be pushed into responsibilities for which they are not ready, and may have to leave education to earn money.\n\n"
     "**How to help**\n\n- Treat sisters, friends and partners as equals.\n- Speak up when family or friends talk about marrying someone off young.\n- Support girls' education.\n- Share information about the law and about where to get help."),
    ("How to report a planned child marriage", "reporting", "all",
     "If you learn that a child marriage is planned, there are people and services that can act.",
     "**Before the wedding**\n\nYou can tell your local government representative, the Upazila administration, the police, or a helpline from our directory. Officials can act to stop a marriage of someone under the legal age.\n\n"
     "**If someone is in danger now**\n\nCall the national emergency number straight away.\n\n"
     "**Protect yourself**\n\nYou can ask a helpline how to report without putting yourself at risk. Please check every phone number in our directory before relying on it."),
]

RESOURCES = [
    ("National Emergency Service", "emergency", "Police, fire service and ambulance for any emergency, including when someone is in immediate danger.",
     "999", "", "Whole of Bangladesh", "24 hours"),
    ("National helpline for violence against women and children", "helpline",
     "Government helpline for women and children facing violence, including forced or child marriage. You can call to ask for advice and support.",
     "109", "", "Whole of Bangladesh", "24 hours"),
    ("Child Helpline", "child_protection", "Helpline for children in need of protection, including those at risk of child marriage.",
     "1098", "", "Whole of Bangladesh", "24 hours"),
    ("National Legal Aid helpline", "legal_aid", "Free legal advice and legal aid for people who cannot afford a lawyer.",
     "16430", "", "Whole of Bangladesh", ""),
    ("Your local Upazila or Union Parishad office", "local_office",
     "Local government officials can act to stop a marriage of someone under the legal age. Ask for the Upazila Nirbahi Officer (UNO) or your Union Parishad chairman.",
     "", "", "Your local area", ""),
]


def seed(db: Session) -> None:
    if db.scalar(select(Article.id).limit(1)) is None:
        admin = db.scalar(select(User).where(User.role == "admin"))
        for title, category, audience, summary, body in ARTICLES:
            db.add(Article(title=title, category=category, audience=audience, summary=summary, body=body, created_by=admin.id if admin else None))
    if db.scalar(select(SupportResource.id).limit(1)) is None:
        for name, kind, description, phone, website, area, hours in RESOURCES:
            db.add(SupportResource(name=name, kind=kind, description=description, phone=phone, website=website, area=area, hours=hours,
                                   is_verified=False))
