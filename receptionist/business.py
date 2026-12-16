"""The business the receptionist answers for: a fictional dental clinic. Hours, services and FAQ
facts live here, so the agent's prompt and the booking rules read one source."""

from datetime import date, time
from zoneinfo import ZoneInfo

NAME = "Northside Dental"
TZ = ZoneInfo("Europe/London")
# Monday = 0. Closed on weekends.
HOURS = {d: (time(9, 0), time(17, 0)) for d in range(5)}
LUNCH = (time(12, 30), time(13, 30))
SERVICES = {"checkup": 30, "cleaning": 45, "consultation": 20, "emergency": 30}
# England and Wales bank holidays (gov.uk), when the clinic is closed.
HOLIDAYS = {
    date(2026, 12, 25): "Christmas Day",
    date(2026, 12, 28): "Boxing Day (substitute day)",
    date(2027, 1, 1): "New Year's Day",
    date(2027, 3, 26): "Good Friday",
    date(2027, 3, 29): "Easter Monday",
    date(2027, 5, 3): "Early May bank holiday",
    date(2027, 5, 31): "Spring bank holiday",
    date(2027, 8, 30): "Summer bank holiday",
    date(2027, 12, 27): "Christmas Day (substitute day)",
    date(2027, 12, 28): "Boxing Day (substitute day)",
}

FAQ = {
    "address": "14 Larch Street, Leeds, LS2 7EX, next to the Larch Street tram stop.",
    "parking": "There are 6 free parking spaces behind the building; street parking is 2 pounds per hour.",
    "price_checkup": "A checkup costs 45 pounds; a cleaning costs 65 pounds.",
    "insurance": "We accept Bupa, Denplan and AXA dental plans.",
    "cancellation": "Please cancel at least 24 hours ahead; late cancellations cost 20 pounds.",
    "emergency": "For severe pain or swelling we keep two emergency slots every weekday at 9:00 and 14:00.",
}

# Words that point a question at one FAQ fact, so a question the facts answer is never handed over.
FAQ_TOPICS = {
    "address": ["address", "where are you", "located", "how do i get", "directions"],
    "parking": ["parking", "park", "car"],
    "price_checkup": ["cost", "price", "how much", "fee", "charge for"],
    "insurance": ["insurance", "bupa", "denplan", "axa", "plan"],
    "cancellation": ["cancel", "cancellation", "reschedule"],
    "emergency": ["emergency", "severe pain", "swelling", "urgent"],
}
# A caller who says any of these wants a person, whatever else they ask.
WANTS_PERSON = [
    "person",
    "human",
    "someone",
    "somebody",
    "staff",
    "manager",
    "receptionist",
    "complain",
    "complaint",
    "charged twice",
    "refund",
    "bill",
    "wrong",
    "angry",
    "not happy",
    "speak to",
]
