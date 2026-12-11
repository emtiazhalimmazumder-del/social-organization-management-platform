"""What this feature shows on the dashboard."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import EduEvent, Material, Quiz, QuizAttempt
from .service import percent, utcnow


def stats(db: Session, user) -> list[dict]:
    upcoming = db.scalar(select(func.count(EduEvent.id)).where(EduEvent.status == "scheduled", EduEvent.starts_at >= utcnow()))
    result = [{"label": "Learning materials", "value": db.scalar(select(func.count(Material.id)).where(Material.is_active))},
              {"label": "Upcoming seminars and competitions", "value": upcoming}]
    attempts = db.execute(select(QuizAttempt.score, QuizAttempt.total).where(QuizAttempt.user_id == user.id)).all()
    if attempts:
        result.append({"label": "My average quiz score", "value": f"{round(sum(percent(s, t) for s, t in attempts) / len(attempts))}%"})
    return result


def activity(db: Session, user) -> list[dict]:
    items = [{"text": f"{e.kind.title()}: {e.title}", "time": e.created_at, "link": "/features/learning/#events"}
             for e in db.scalars(select(EduEvent).where(EduEvent.status == "scheduled", EduEvent.starts_at >= utcnow())
                                 .order_by(EduEvent.id.desc()).limit(3))]
    for a in db.scalars(select(QuizAttempt).where(QuizAttempt.user_id == user.id).order_by(QuizAttempt.id.desc()).limit(2)):
        quiz = db.get(Quiz, a.quiz_id)
        items.append({"text": f"You scored {a.score}/{a.total} in '{quiz.title}'", "time": a.created_at,
                      "link": "/features/learning/#progress"})
    return items
