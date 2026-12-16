# 0002. Appointments through CalDAV

Date: 2026-12-16. Status: accepted.

## Decision
- **Interface:** one calendar interface (`receptionist/calendar.py`) and one slot rule set (opening hours, lunch break, service lengths, no overlaps, nothing in the past).
- **Storage:** CalDAV. Radicale locally; in production any CalDAV server, or Google Calendar through its CalDAV endpoint or a small adapter on the same two methods.
- **Booking:** the free-slot check and the write happen in one call, with a re-check before the write: a slot taken meanwhile returns "not free, offer other times" to the agent instead of a double booking.
- **Mirror:** every booking is also written to Postgres with the call id, so the dashboard links a booking to its call.
