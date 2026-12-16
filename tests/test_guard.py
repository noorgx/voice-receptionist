"""The booking guard refuses names and numbers the caller never said (seen in a voice run: the
model booked as "John Smith" before asking)."""

from types import SimpleNamespace as Item

from receptionist.agent import caller_said

SAID = [
    Item(role="assistant", text_content="Can I have your name and number?"),
    Item(role="user", text_content="My name is Daniel Ockeffer, phone number 07-700-900-218."),
]


def test_accepts_details_the_caller_gave():
    assert caller_said(SAID, "Daniel Okafor", "07700 900 218") is None


def test_refuses_an_invented_name():
    assert caller_said(SAID, "John Smith", "07700900218") == "name"


def test_refuses_a_number_not_said_or_too_short():
    assert caller_said(SAID, "Daniel", "07700900999") == "phone number"
    assert caller_said(SAID, "Daniel", "218") == "phone number"


def test_nothing_said_yet():
    assert caller_said(SAID[:1], "Daniel", "07700900218") == "name and phone number"


def test_faq_question_is_answered_not_handed_over():
    from receptionist.agent import faq_instead_of_handoff

    q = [Item(role="user", text_content="How much does a check-up cost?")]
    assert "45 pounds" in faq_instead_of_handoff(q)
    assert "Bupa" in faq_instead_of_handoff([Item(role="user", text_content="Do you take dental insurance?")])


def test_person_or_complaint_still_goes_through():
    from receptionist.agent import faq_instead_of_handoff

    assert faq_instead_of_handoff([Item(role="user", text_content="I was charged twice on my last bill.")]) is None
    assert faq_instead_of_handoff([Item(role="user", text_content="Can you put me through to a real person?")]) is None
    assert faq_instead_of_handoff([Item(role="user", text_content="Yes, that's correct.")]) is None


def test_goodbye_is_not_a_question():
    from receptionist.agent import asks_question

    assert not asks_question([Item(role="user", text_content="Okay, thank you, bye.")])
    assert asks_question([Item(role="user", text_content="Do you do teeth whitening?")])
