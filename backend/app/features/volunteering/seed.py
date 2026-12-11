"""Sample volunteer activities, hours and chat rooms, for demonstrations. Replace them with real data."""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import User
from .models import ChatMember, ChatMessage, ChatRoom, HourLog, VolEvent, VolRegistration, VolunteerProfile

EVENTS = [
    # title, description, category, days from now, hours, venue, capacity, skills needed
    ("Weekend reading class for children (sample)", "Help primary school children practise reading in Bangla and English.",
     "teaching", 4, 2.5, "Community Library, Mirpur", 12, "teaching, english, patience"),
    ("Free health check-up camp (sample)", "Register patients, measure blood pressure and guide families to the doctors.",
     "health", 11, 4, "Union Health Centre, Savar", 20, "first aid, medical, communication"),
    ("Riverbank clean-up and tree care (sample)", "Collect waste along the river and water newly planted trees.",
     "environment", 18, 3, "Buriganga Riverside, Dhaka", 30, "outdoor work, teamwork"),
    ("Flood relief packing day (sample)", "Pack rice, lentils and water purifying tablets into family relief kits.",
     "relief", 25, 5, "Central Warehouse, Tejgaon", 25, "packing, lifting, logistics"),
    ("Charity bake sale helpers (sample)", "Run stalls and handle money at our fundraising bake sale.",
     "fundraising", 32, 3, "Dhanmondi Lake Park", 10, "sales, accounting, cooking"),
    ("Winter clothes distribution (sample)", "Sort and hand out warm clothes to families.",
     "community", -9, 3, "Kamrangirchar Community Centre", 15, "sorting, communication"),
]

PROFILES = {
    "nusrat@example.com": ("teaching, children, reading", "english, patience, drawing", "Weekends"),
    "tanvir@example.com": ("environment, trees, rivers", "photography, outdoor work", "Friday and Saturday"),
    "karima@example.com": ("health, first aid", "nursing, communication", "Evenings"),
}

ROOMS = [("General volunteers", "Announcements and chat for everyone."),
         ("Teaching volunteers", "Share lesson ideas and plan classes together.")]


def seed(db: Session) -> None:
    if db.scalar(select(VolEvent.id).limit(1)):
        return
    admin = db.scalar(select(User).where(User.role == "admin"))
    users = {u.email: u for u in db.scalars(select(User))}
    now = datetime.now(timezone.utc)
    events = []
    for title, description, category, days, hours, venue, capacity, skills in EVENTS:
        event = VolEvent(title=title, description=description, category=category, starts_at=now + timedelta(days=days),
                         duration_hours=hours, venue=venue, capacity=capacity, skills_needed=skills,
                         created_by=admin.id if admin else None)
        db.add(event)
        events.append(event)
    db.flush()
    rooms = {}
    for event in events:
        room = ChatRoom(name=event.title[:80], description="Chat for the people registered for this activity.", kind="event",
                        event_id=event.id, created_by=admin.id if admin else None)
        db.add(room)
        rooms[event.id] = room
    for name, description in ROOMS:
        room = ChatRoom(name=name, description=description, kind="group", created_by=admin.id if admin else None)
        db.add(room)
        rooms[name] = room
    for email, (interests, skills, availability) in PROFILES.items():
        if email in users:
            db.add(VolunteerProfile(user_id=users[email].id, interests=interests, skills=skills, availability=availability))
    db.flush()

    joined = set()

    def join(room, user):
        if (room.id, user.id) not in joined:
            joined.add((room.id, user.id))
            db.add(ChatMember(room_id=room.id, user_id=user.id))

    registrations = [(0, "nusrat@example.com"), (1, "karima@example.com"), (2, "tanvir@example.com"), (3, "rahim@example.com"),
                     (3, "sajid@example.com"), (5, "nusrat@example.com"), (5, "tanvir@example.com"), (5, "karima@example.com")]
    for index, email in registrations:
        user, event = users.get(email), events[index]
        if user is None:
            continue
        past = event.starts_at < now
        db.add(VolRegistration(event_id=event.id, user_id=user.id, user_name=user.name, attended=past))
        join(rooms[event.id], user)
        if past:
            db.add(HourLog(user_id=user.id, event_id=event.id, hours=event.duration_hours, work_date=event.starts_at.date(),
                           description=f"Volunteered at: {event.title}"[:300], source="attendance", status="approved",
                           decided_by=admin.id if admin else None, decided_at=now))
    manual = [("nusrat@example.com", 2, 6, "Taught maths to two neighbours' children", "approved"),
              ("tanvir@example.com", 1.5, 3, "Helped at a local tree planting", "approved"),
              ("tanvir@example.com", 2, 1, "Distributed leaflets about the clean-up", "pending"),
              ("karima@example.com", 4, 2, "Volunteered at a community vaccination point", "pending")]
    for email, hours, days_ago, text, status in manual:
        if email in users:
            db.add(HourLog(user_id=users[email].id, hours=hours, work_date=date.today() - timedelta(days=days_ago), description=text,
                           source="manual", status=status, decided_by=admin.id if admin and status != "pending" else None,
                           decided_at=now if status != "pending" else None))
    for room_name, messages in (("General volunteers", [("rahim@example.com", "Welcome everyone! Check the new activities this month."),
                                                        ("nusrat@example.com", "Is there anything for people who can only help on weekends?")]),
                                ("Teaching volunteers", [("nusrat@example.com", "I am preparing picture cards for the reading class.")])):
        for email in {m[0] for m in messages}:
            if email in users:
                join(rooms[room_name], users[email])
        for offset, (email, body) in enumerate(messages):
            if email in users:
                db.add(ChatMessage(room_id=rooms[room_name].id, user_id=users[email].id, user_name=users[email].name, body=body,
                                   created_at=now - timedelta(hours=3 - offset)))
