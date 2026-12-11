from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ...core import ai
from ...core.database import get_db
from ...core.deps import get_current_user, get_optional_user, require_admin
from ...core.ratelimit import RateLimit
from ...models import User
from . import schemas, service
from .models import (EduEvent, EduRegistration, Material, MaterialRequest, Quiz, QuizAttempt, QuizQuestion)

router = APIRouter(prefix="/learning")


def staff_only(user: User = Depends(get_current_user)) -> User:
    if not service.is_staff(user):
        raise HTTPException(403, "Only volunteers and admins can do this")
    return user


def get_or_404(db: Session, model, ident: int, what: str):
    item = db.get(model, ident)
    if item is None:
        raise HTTPException(404, f"{what} not found")
    return item


# ================= Materials =================
def my_request_map(db: Session, user: User | None) -> dict[int, str]:
    if user is None:
        return {}
    rows = db.execute(select(MaterialRequest.material_id, MaterialRequest.status)
                      .where(MaterialRequest.user_id == user.id, MaterialRequest.status == "requested"))
    return {material_id: status for material_id, status in rows}


@router.get("/materials", response_model=list[schemas.MaterialOut], tags=["Learning materials"])
def list_materials(subject: str = "", level: str = "", kind: str = "", search: str = "", include_hidden: bool = False,
                   user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    query = select(Material).order_by(Material.subject, Material.title).limit(200)
    if not (include_hidden and user and user.role == "admin"):
        query = query.where(Material.is_active)
    if subject:
        query = query.where(Material.subject == subject)
    if level:
        query = query.where(or_(Material.level == level, Material.level == "general"))
    if kind:
        query = query.where(Material.kind == kind)
    if search:
        query = query.where(or_(Material.title.icontains(search, autoescape=True),
                                Material.description.icontains(search, autoescape=True),
                                Material.topics.icontains(search, autoescape=True)))
    mine = my_request_map(db, user)
    return [service.material_out(m, mine.get(m.id)) for m in db.scalars(query)]


@router.post("/materials", response_model=schemas.MaterialOut, status_code=201, tags=["Learning materials"])
def create_material(data: schemas.MaterialIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    material = Material(**data.model_dump(), copies_available=data.copies_total)
    db.add(material)
    db.commit()
    return service.material_out(material)


@router.put("/materials/{material_id}", response_model=schemas.MaterialOut, tags=["Learning materials"])
def update_material(material_id: int, data: schemas.MaterialIn, _: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    material = db.scalar(select(Material).where(Material.id == material_id).with_for_update())
    if material is None:
        raise HTTPException(404, "Material not found")
    reserved = material.copies_total - material.copies_available  # copies already given or promised
    if data.kind == "physical" and data.copies_total < reserved:
        raise HTTPException(409, f"{reserved} copies are already reserved or handed over, so the total cannot be lower")
    for key, value in data.model_dump().items():
        setattr(material, key, value)
    material.copies_available = max(material.copies_total - reserved, 0) if data.kind == "physical" else 0
    db.commit()
    return service.material_out(material)


@router.delete("/materials/{material_id}", status_code=204, tags=["Learning materials"])
def delete_material(material_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    material = get_or_404(db, Material, material_id, "Material")
    if db.scalar(select(MaterialRequest.id).where(MaterialRequest.material_id == material_id).limit(1)):
        raise HTTPException(409, "This material has requests, so it cannot be deleted. Hide it instead.")
    db.delete(material)
    db.commit()


@router.post("/materials/{material_id}/request", response_model=schemas.MaterialRequestOut, status_code=201,
             tags=["Learning materials"], dependencies=[Depends(RateLimit(10, 600))])
def request_copy(material_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Reserves one physical copy. Staff hand it over later."""
    material = db.scalar(select(Material).where(Material.id == material_id).with_for_update())
    if material is None or not material.is_active:
        raise HTTPException(404, "Material not found")
    if material.kind != "physical":
        raise HTTPException(400, "This material is digital. Just open the link.")
    active = db.scalars(select(MaterialRequest).where(MaterialRequest.user_id == user.id,
                                                      MaterialRequest.status == "requested")).all()
    if any(r.material_id == material.id for r in active):
        raise HTTPException(409, "You already requested a copy of this material")
    if len(active) >= service.MAX_ACTIVE_REQUESTS:
        raise HTTPException(409, f"You already have {service.MAX_ACTIVE_REQUESTS} requests waiting")
    if material.copies_available < 1:
        raise HTTPException(409, "No copies are left")
    material.copies_available -= 1
    item = MaterialRequest(material_id=material.id, user_id=user.id, user_name=user.name)
    db.add(item)
    db.commit()
    return service.request_out(item, user)


@router.get("/material-requests", response_model=list[schemas.MaterialRequestOut], tags=["Learning materials"])
def list_material_requests(status: str = "", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = (select(MaterialRequest, User.phone).outerjoin(User, MaterialRequest.user_id == User.id)
             .options(selectinload(MaterialRequest.material)).order_by(MaterialRequest.id.desc()).limit(200))
    if not service.is_staff(user):
        query = query.where(MaterialRequest.user_id == user.id)
    if status:
        query = query.where(MaterialRequest.status == status)
    result = []
    for item, phone in db.execute(query):
        data = service.request_out(item, user)
        data["user_phone"] = phone if service.is_staff(user) else None
        result.append(data)
    return result


@router.patch("/material-requests/{request_id}", response_model=schemas.MaterialRequestOut, tags=["Learning materials"])
def update_material_request(request_id: int, data: schemas.MaterialRequestUpdate,
                            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.scalar(select(MaterialRequest).where(MaterialRequest.id == request_id)
                     .options(selectinload(MaterialRequest.material)).with_for_update(of=MaterialRequest))
    if item is None or not (item.user_id == user.id or service.is_staff(user)):
        raise HTTPException(404, "Request not found")
    if item.status != "requested":
        raise HTTPException(409, f"This request is already {item.status}")
    if data.status == "handed_over" and not service.is_staff(user):
        raise HTTPException(403, "Only volunteers and admins can hand over a copy")
    if data.status == "cancelled":
        material = db.scalar(select(Material).where(Material.id == item.material_id).with_for_update())
        material.copies_available = min(material.copies_available + 1, material.copies_total)
    item.status = data.status
    item.handled_at = service.utcnow()
    item.handled_by = user.id
    db.commit()
    return service.request_out(item, user)


# ================= Seminars and competitions =================
def load_events(query):
    return query.options(selectinload(EduEvent.registrations))


def find_event(db: Session, event_id: int, lock: bool = False) -> EduEvent:
    query = load_events(select(EduEvent).where(EduEvent.id == event_id))
    if lock:
        query = query.with_for_update(of=EduEvent)
    event = db.scalar(query)
    if event is None:
        raise HTTPException(404, "Event not found")
    return event


@router.get("/events", response_model=list[schemas.EventOut], tags=["Seminars and competitions"])
def list_events(kind: str = "", when: str = "upcoming", user: User | None = Depends(get_optional_user),
                db: Session = Depends(get_db)):
    """when: upcoming (default), past or all."""
    query = load_events(select(EduEvent)).limit(100)
    now = service.utcnow()
    if when == "upcoming":
        query = query.where(EduEvent.starts_at >= now).order_by(EduEvent.starts_at)
    elif when == "past":
        query = query.where(EduEvent.starts_at < now).order_by(EduEvent.starts_at.desc())
    else:
        query = query.order_by(EduEvent.starts_at.desc())
    if kind:
        query = query.where(EduEvent.kind == kind)
    return [service.event_out(e, user) for e in db.scalars(query)]


@router.get("/events/{event_id}", response_model=schemas.EventDetail, tags=["Seminars and competitions"])
def get_event(event_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    event = find_event(db, event_id)
    return {**service.event_out(event, user), "results": service.results_of(event)}


@router.post("/events", response_model=schemas.EventOut, status_code=201, tags=["Seminars and competitions"])
def create_event(data: schemas.EventIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    event = EduEvent(**data.model_dump(), created_by=admin.id)
    db.add(event)
    db.commit()
    return service.event_out(find_event(db, event.id), admin)


@router.put("/events/{event_id}", response_model=schemas.EventOut, tags=["Seminars and competitions"])
def update_event(event_id: int, data: schemas.EventIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    event = find_event(db, event_id, lock=True)
    if data.capacity and data.capacity < len(event.registrations):
        raise HTTPException(409, f"{len(event.registrations)} people are already registered, so the capacity cannot be lower")
    for key, value in data.model_dump().items():
        setattr(event, key, value)
    db.commit()
    return service.event_out(find_event(db, event_id), admin)


@router.post("/events/{event_id}/cancel", response_model=schemas.EventOut, tags=["Seminars and competitions"])
def cancel_event(event_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    event = find_event(db, event_id)
    event.status = "cancelled"
    db.commit()
    return service.event_out(find_event(db, event_id), admin)


@router.post("/events/{event_id}/register", response_model=schemas.EventOut, status_code=201,
             tags=["Seminars and competitions"], dependencies=[Depends(RateLimit(30, 600))])
def register_for_event(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    event = find_event(db, event_id, lock=True)  # locked, so the last spot cannot be taken twice
    if event.status != "scheduled" or event.starts_at < service.utcnow():
        raise HTTPException(400, "Registration is closed for this event")
    if any(r.user_id == user.id for r in event.registrations):
        raise HTTPException(409, "You are already registered")
    if event.capacity and len(event.registrations) >= event.capacity:
        raise HTTPException(409, "This event is full")
    event.registrations.append(EduRegistration(user_id=user.id, user_name=user.name))
    db.commit()
    return service.event_out(find_event(db, event_id), user)


@router.delete("/events/{event_id}/register", response_model=schemas.EventOut, tags=["Seminars and competitions"])
def cancel_registration(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    event = find_event(db, event_id, lock=True)
    mine = next((r for r in event.registrations if r.user_id == user.id), None)
    if mine is None:
        raise HTTPException(404, "You are not registered")
    if event.starts_at < service.utcnow():
        raise HTTPException(400, "This event has already started")
    event.registrations.remove(mine)
    db.commit()
    return service.event_out(find_event(db, event_id), user)


@router.get("/events/{event_id}/registrations", response_model=list[schemas.RegistrationOut],
            tags=["Seminars and competitions"])
def list_registrations(event_id: int, _: User = Depends(staff_only), db: Session = Depends(get_db)):
    rows = db.execute(select(EduRegistration, User.phone, User.email).outerjoin(User, EduRegistration.user_id == User.id)
                      .where(EduRegistration.event_id == event_id).order_by(EduRegistration.id))
    return [{"user_id": r.user_id, "name": r.user_name, "phone": phone or "", "email": email or "",
             "created_at": r.created_at, "rank": r.rank, "score": r.score} for r, phone, email in rows]


@router.post("/events/{event_id}/results", response_model=schemas.EventDetail, tags=["Seminars and competitions"])
def publish_results(event_id: int, data: schemas.ResultsIn, admin: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    event = find_event(db, event_id, lock=True)
    if event.kind != "competition":
        raise HTTPException(400, "Only competitions have results")
    if event.starts_at > service.utcnow():
        raise HTTPException(400, "The competition has not started yet")
    by_user = {r.user_id: r for r in event.registrations}
    unknown = [line.user_id for line in data.results if line.user_id not in by_user]
    if unknown:
        raise HTTPException(422, "These people are not registered for this competition: " + ", ".join(map(str, unknown)))
    for registration in event.registrations:
        registration.rank = registration.score = None
    for line in data.results:
        by_user[line.user_id].rank, by_user[line.user_id].score = line.rank, line.score
    db.commit()
    event = find_event(db, event_id)
    return {**service.event_out(event, admin), "results": service.results_of(event)}


# ================= Quizzes =================
def visible_quiz(db: Session, quiz_id: int, user: User) -> Quiz:
    quiz = db.scalar(select(Quiz).where(Quiz.id == quiz_id).options(selectinload(Quiz.questions)))
    if quiz is None or not (quiz.owner_id is None or quiz.owner_id == user.id):
        raise HTTPException(404, "Quiz not found")
    return quiz


def quiz_out(quiz: Quiz, stats: dict) -> dict:
    attempts, best = stats.get(quiz.id, (0, None))
    return {"id": quiz.id, "title": quiz.title, "subject": quiz.subject, "topic": quiz.topic, "level": quiz.level,
            "source": quiz.source, "question_count": len(quiz.questions), "created_at": quiz.created_at,
            "attempts": attempts, "best_percent": best}


def attempt_stats(db: Session, user: User) -> dict[int, tuple[int, int]]:
    rows = db.execute(select(QuizAttempt.quiz_id, func.count(QuizAttempt.id), func.max(QuizAttempt.score * 100 / QuizAttempt.total))
                      .where(QuizAttempt.user_id == user.id).group_by(QuizAttempt.quiz_id))
    return {quiz_id: (count, round(float(best))) for quiz_id, count, best in rows}


@router.get("/quizzes", response_model=list[schemas.QuizOut], tags=["Quizzes"])
def list_quizzes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The sample quizzes and the ones this member generated."""
    quizzes = db.scalars(select(Quiz).where(or_(Quiz.owner_id.is_(None), Quiz.owner_id == user.id))
                         .options(selectinload(Quiz.questions)).order_by(Quiz.id.desc()).limit(100))
    stats = attempt_stats(db, user)
    return [quiz_out(q, stats) for q in quizzes]


@router.get("/quizzes/{quiz_id}", response_model=schemas.QuizDetail, tags=["Quizzes"])
def get_quiz(quiz_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = visible_quiz(db, quiz_id, user)
    return {**quiz_out(quiz, attempt_stats(db, user)),
            "questions": [{"position": q.position, "text": q.text, "options": q.options} for q in quiz.questions]}


@router.post("/quizzes/generate", response_model=schemas.QuizOut, status_code=201, tags=["Quizzes"],
             dependencies=[Depends(RateLimit(6, 600))])
def generate_quiz(data: schemas.QuizGenerateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Gemini writes a new quiz for the chosen subject and topic."""
    try:
        generated = service.generate_quiz(data.subject, data.topic, data.level, data.count)
    except ai.AIError as error:
        raise HTTPException(error.status if error.status in (429, 503, 422) else 502, error.message) from None
    quiz = Quiz(owner_id=user.id, title=generated.title, subject=data.subject, topic=data.topic, level=data.level, source="ai")
    quiz.questions = [QuizQuestion(position=i, text=q.question, options=q.options, correct_index=q.correct_index,
                                   explanation=q.explanation, topic=q.topic or data.topic)
                      for i, q in enumerate(generated.questions)]
    db.add(quiz)
    db.commit()
    return quiz_out(quiz, {})


@router.delete("/quizzes/{quiz_id}", status_code=204, tags=["Quizzes"])
def delete_quiz(quiz_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = visible_quiz(db, quiz_id, user)
    if quiz.owner_id != user.id and user.role != "admin":
        raise HTTPException(403, "Sample quizzes can only be deleted by an admin")
    db.delete(quiz)
    db.commit()


@router.post("/quizzes/{quiz_id}/attempts", response_model=schemas.AttemptResult, status_code=201, tags=["Quizzes"],
             dependencies=[Depends(RateLimit(60, 600))])
def submit_attempt(quiz_id: int, data: schemas.AttemptIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The score is worked out here from the stored answers, never from anything the browser claims."""
    quiz = visible_quiz(db, quiz_id, user)
    if len(data.answers) != len(quiz.questions):
        raise HTTPException(422, f"This quiz has {len(quiz.questions)} questions")
    score = sum(1 for q, a in zip(quiz.questions, data.answers) if a == q.correct_index)
    attempt = QuizAttempt(quiz_id=quiz.id, user_id=user.id, score=score, total=len(quiz.questions),
                          answers=data.answers, explanations={})
    db.add(attempt)
    db.commit()
    return service.attempt_result(attempt)


@router.get("/attempts", response_model=list[schemas.AttemptBrief], tags=["Quizzes"])
def my_attempts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    attempts = db.scalars(select(QuizAttempt).where(QuizAttempt.user_id == user.id).options(selectinload(QuizAttempt.quiz))
                          .order_by(QuizAttempt.id.desc()).limit(50))
    return [{"id": a.id, "quiz_id": a.quiz_id, "quiz_title": a.quiz.title, "subject": a.quiz.subject, "score": a.score,
             "total": a.total, "percent": service.percent(a.score, a.total), "created_at": a.created_at} for a in attempts]


@router.get("/attempts/{attempt_id}", response_model=schemas.AttemptResult, tags=["Quizzes"])
def get_attempt(attempt_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    attempt = db.scalar(select(QuizAttempt).where(QuizAttempt.id == attempt_id, QuizAttempt.user_id == user.id)
                        .options(selectinload(QuizAttempt.quiz).selectinload(Quiz.questions)))
    if attempt is None:
        raise HTTPException(404, "Attempt not found")
    return service.attempt_result(attempt)


@router.post("/attempts/{attempt_id}/explain", response_model=schemas.ExplainOut, tags=["Quizzes"],
             dependencies=[Depends(RateLimit(20, 600))])
def explain(attempt_id: int, data: schemas.ExplainIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Gemini explains one answer. Explanations are kept, so asking again costs nothing."""
    attempt = db.scalar(select(QuizAttempt).where(QuizAttempt.id == attempt_id, QuizAttempt.user_id == user.id)
                        .options(selectinload(QuizAttempt.quiz).selectinload(Quiz.questions)))
    question = next((q for q in attempt.quiz.questions if q.position == data.position), None) if attempt else None
    if question is None:
        raise HTTPException(404, "Question not found")
    saved = (attempt.explanations or {}).get(str(data.position))
    if saved:
        return {"text": saved, "ai_used": True}
    try:
        text = service.explain_answer(question, attempt.answers[question.position])
    except ai.AIError:  # without AI the explanation written with the quiz is shown instead
        return {"text": question.explanation or "No explanation is available for this question.", "ai_used": False}
    attempt.explanations = {**(attempt.explanations or {}), str(data.position): text}
    db.commit()
    return {"text": text, "ai_used": True}


@router.get("/performance", response_model=schemas.Performance, tags=["Quizzes"])
def my_performance(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.performance(db, user)


@router.post("/recommendations", response_model=schemas.Recommendation, tags=["Quizzes"],
             dependencies=[Depends(RateLimit(10, 600))])
def recommend(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Materials for the topics where the member scores lowest, plus short study tips written by Gemini."""
    weak = service.weak_topics(service.topic_stats(db, user))
    materials = service.pick_materials(db, weak)
    mine = my_request_map(db, user)
    result = {"weak_topics": weak, "materials": [service.material_out(m, mine.get(m.id)) for m in materials],
              "tips": None, "ai_used": False, "note": None}
    if not weak:
        result["note"] = "Take a few quizzes first. Recommendations appear when a topic needs more practice."
        return result
    try:
        result["tips"] = service.study_tips(weak)
        result["ai_used"] = True
    except ai.AIError as error:
        result["note"] = "Study tips are not available right now (" + error.message + ")"
    return result
