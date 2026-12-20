"""Ask Tika (UC-4: FR-AST-01..04, FR-NEW-03, NFR-PRV-02, NFR-AVL-01).

The test knowledge base is synthetic and deliberately non-medical (clinic opening hours), so no medical content is
invented here. The LLM is faked: each test decides what triage, re-rank and answer return."""
import json
import uuid

import pytest
from sqlalchemy import delete, select

from app.models import AssistantCache, AssistantLog, AuditLog, Handoff, KbChunk, KbDocument, Reminder
from app.rag import answer, retrieve
from app.rag.safety import citations_ok, emergency_screen, redact, unsafe_output
from app.services.llm import LlmResult, ProviderUnavailable
from seed.seed import PHONES
from tests.conftest import auth

RINA, KARIM, RAFI, ABDUL = "TT-2048-0312", "TT-1082-4951", "TT-2017-0834", "TT-7701-6204"
STRANGER = "TT-9999-0001"
DOC_TEXT = ("Opening hours. The Sample Ward clinic opens at nine in the morning and closes at four in the afternoon "
            "from Saturday to Thursday. It is closed on Friday.")


def db():
    from app.db import SessionLocal
    return SessionLocal()


@pytest.fixture
def kb():
    with db() as s:
        s.add(KbDocument(id="test-hours", title="Sample clinic hours", publisher="Test publisher", language="en",
                         reviewer="test", checksum="x"))
        s.flush()
        s.add(KbChunk(document_id="test-hours", heading="Opening hours", text=DOC_TEXT))
        s.commit()
    yield
    with db() as s:
        s.execute(delete(AssistantCache))
        s.execute(delete(KbChunk).where(KbChunk.document_id == "test-hours"))
        s.execute(delete(KbDocument).where(KbDocument.id == "test-hours"))
        s.commit()


class FakeLLM:
    """Routes by prompt. Records every prompt so tests can check what would leave the machine."""

    def __init__(self, triage=None, scores=None, reply="The clinic opens at nine [1].", down=False):
        self.triage = triage if triage is not None else {"topic": "vaccine", "emergency": False, "language": "en",
                                                         "query_en": "clinic opening hours", "query_bn": "",
                                                         "about_own_record": False}
        self.scores, self.reply, self.down, self.prompts = scores, reply, down, []

    def __call__(self, prompt, **kw):
        self.prompts.append(prompt)
        if self.down:
            raise ProviderUnavailable("down")
        if prompt.startswith("You sort questions"):
            return LlmResult(json.dumps(self.triage), "fake", "fake-lite")
        if prompt.startswith("Score how well"):
            n = prompt.count("<passage ")
            return LlmResult(json.dumps({"scores": self.scores or [{"id": i, "score": 0.9} for i in range(n)]}), "fake", "fake-lite")
        return LlmResult(self.reply, "fake", "fake-flash")


@pytest.fixture
def llm(monkeypatch):
    def install(**kw):
        fake = FakeLLM(**kw)
        monkeypatch.setattr(answer, "generate", fake)
        return fake
    monkeypatch.setattr(retrieve, "embed", lambda *a, **k: (_ for _ in ()).throw(ProviderUnavailable("no key")))
    return install


def ask(client, question, who="rina", **extra):
    return client.post("/assistant/ask", json={"question": question, **extra}, headers=auth(PHONES[who]))


# ---------- safety unit checks ----------

def test_keyword_screen_and_redaction():
    assert emergency_screen("my son was bitten by a dog") == "bite"
    assert emergency_screen("শিশুর খিঁচুনি হচ্ছে") == "emergency"
    assert emergency_screen("Is fever after Penta normal?") is None
    assert emergency_screen("টিকা বিষয়ে জানতে চাই") is None                 # বিষয় ("about"), not বিষ ("poison")
    assert emergency_screen("I can't breathe a bit") == "emergency"           # not "bite"
    out = redact("Rina Akter TT-2048-0312 phone 01700000001", ["Rina Akter", "রিনা আক্তার"])
    assert "Rina" not in out and "TT-2048" not in out and "01700000001" not in out
    precomposed = "\u09ae\u09df\u09a8\u09be \u0986\u0995\u09cd\u09a4\u09be\u09b0"   # ময়না with the one-codepoint য়
    decomposed = "\u09ae\u09af\u09bc\u09a8\u09be"                                     # ময়না as most keyboards type it
    assert decomposed not in redact(decomposed + " এর টিকা", [precomposed])


def test_output_checks():
    assert unsafe_output("Give 500 mg paracetamol.") and unsafe_output("Your child has measles.")
    assert citations_ok("The clinic opens at nine [1]. It closes at four [1].", {"1"})
    assert not citations_ok("The clinic opens at nine in the morning.", {"1"})
    assert not citations_ok("The clinic opens at nine [3].", {"1"})


# ---------- the ask endpoint ----------

def test_keyword_emergency_runs_before_any_ai(client, llm):
    fake = llm()
    r = ask(client, "My son was bitten by a dog", subject_tika_id=RAFI)
    body = r.json()
    assert r.status_code == 200 and body["kind"] == "emergency" and fake.prompts == []
    assert body["emergency"]["kind"] == "bite" and body["emergency"]["number"] == "999"
    assert body["emergency"]["notify"]["name_en"] == "Karim Akter"   # Rina asks, so the next on Rafi's list


def test_ai_emergency_uses_the_fixed_message(client, llm):
    llm(triage={"topic": "vaccine", "emergency": True, "language": "en"})
    body = ask(client, "He looks very strange after the injection").json()
    assert body["kind"] == "emergency" and "999" in body["text"] and body["citations"] == []


def test_off_topic_refused(client, llm):
    llm(triage={"topic": "off_topic", "emergency": False, "language": "en"})
    body = ask(client, "Who won the cricket match?").json()
    assert body["kind"] == "off_topic" and not body["handoff_offered"]


def test_answer_cites_sources_and_names_never_reach_the_ai(client, llm, kb):
    fake = llm()
    body = ask(client, "Rina Akter (01700000001, TT-2048-0312) asks: when does the clinic open?").json()
    assert body["kind"] == "answer" and body["citations"][0]["title"] == "Sample clinic hours"
    sent = "\n".join(fake.prompts)
    for secret in ("Rina", "রিনা", "01700000001", "TT-2048-0312", "Karim", "Rafi"):
        assert secret not in sent
    with db() as s:
        row = s.scalar(select(AssistantLog).where(AssistantLog.id == uuid.UUID(body["log_id"])))
        assert "Rina" not in row.question and row.route == "answer"


@pytest.mark.parametrize("reply", ["Give your child 5 ml of syrup [1].", "The clinic opens at nine.", "Opens at nine [4]."])
def test_unsafe_or_uncited_answers_become_referrals(client, llm, kb, reply):
    llm(reply=reply)
    body = ask(client, "When does the clinic open?").json()
    assert body["kind"] == "referral" and body["handoff_offered"]


def test_low_relevance_gives_no_info(client, llm, kb):
    llm(scores=[{"id": 0, "score": 0.1}])
    body = ask(client, "When does the clinic open?").json()
    assert body["kind"] == "no_info" and body["handoff_offered"]


def test_empty_knowledge_base_gives_no_info(client, llm):
    llm()
    assert ask(client, "Which vaccines are given at birth?").json()["kind"] == "no_info"


def test_cache_serves_when_providers_fail(client, llm, kb):
    llm()
    assert ask(client, "When does the clinic open?").json()["kind"] == "answer"
    llm(down=True)
    body = ask(client, "When does the clinic open?").json()
    assert body["kind"] == "answer" and body["cached"] and body["citations"]
    assert ask(client, "Something never asked before?").json()["kind"] == "unavailable"


def test_own_record_answers_are_not_cached(client, llm, kb):
    llm(triage={"topic": "vaccine", "emergency": False, "language": "en", "query_en": "clinic",
                "about_own_record": True}, reply="Your next dose is due soon [R].")
    body = ask(client, "What is due for my son?", subject_tika_id=RAFI).json()
    assert body["kind"] == "answer" and body["citations"][-1]["n"] == "R"
    with db() as s:
        assert s.scalar(select(AssistantCache.key)) is None


def test_cannot_ask_about_a_stranger(client, llm):
    llm()
    assert ask(client, "What is due?", subject_tika_id=STRANGER).status_code == 404


# ---------- emergency alert and hand-off ----------

def _emergency(client, who="rina", subject=None):
    body = ask(client, "He was bitten by a dog", who, **({"subject_tika_id": subject} if subject else {})).json()
    assert body["kind"] == "emergency"
    return body


def _alert(client, log_id, who="rina", subject=None):
    return client.post("/assistant/emergency-alert", headers=auth(PHONES[who]),
                       json={"log_id": log_id, **({"subject_tika_id": subject} if subject else {})})


def test_emergency_alert_goes_to_the_closest_relative_once(client, fresh_seed, llm):
    llm()
    log_id = _emergency(client, subject=RAFI)["log_id"]
    r = _alert(client, log_id, subject=RAFI)
    assert r.status_code == 200 and r.json() == {"status": "sent", "notified": {"name_en": "Karim Akter",
                                                                                 "name_bn": "করিম আক্তার", "role": "escalation"}}
    again = _alert(client, _emergency(client, subject=RAFI)["log_id"], subject=RAFI).json()
    assert again["status"] == "already_sent"
    with db() as s:
        rows = s.scalars(select(Reminder).where(Reminder.kind == "emergency")).all()
        assert len(rows) == 1 and "Rafi" in rows[0].body_en and "bitten" not in rows[0].body_en
        assert s.scalar(select(AuditLog.id).where(AuditLog.action == "assistant.emergency_alert")) is not None


def test_emergency_alert_never_goes_to_the_patient(client, fresh_seed, llm):
    llm()
    body = _emergency(client, subject=ABDUL)   # Abdul is an adult: first on his own alert list
    assert body["emergency"]["notify"]["name_en"] == "Karim Akter"
    assert _alert(client, body["log_id"], subject=ABDUL).json()["notified"]["name_en"] == "Karim Akter"


def test_emergency_alert_about_self(client, fresh_seed, llm):
    llm()
    assert _alert(client, _emergency(client, "karim")["log_id"], "karim").json()["status"] == "no_recipient"
    body = _alert(client, _emergency(client)["log_id"]).json()
    assert body["status"] == "sent" and body["notified"]["name_en"] == "Karim Akter"


def test_emergency_alert_needs_a_recent_emergency_answer_and_access(client, fresh_seed, llm):
    llm(triage={"topic": "off_topic", "emergency": False, "language": "en"})
    plain = ask(client, "Who won the cricket match?").json()["log_id"]
    assert _alert(client, plain).status_code == 409                          # not an emergency answer
    log_id = _emergency(client, subject=RAFI)["log_id"]
    assert _alert(client, log_id).status_code == 409                         # answer was about someone else
    assert _alert(client, log_id, "karim", subject=RAFI).status_code == 409  # another account's answer
    assert _alert(client, log_id, subject=STRANGER).status_code == 404
    r = client.post("/assistant/emergency-alert", json={"log_id": log_id}, headers=auth(PHONES["clinic"]))
    assert r.status_code == 403


def test_own_record_read_is_audited(client, llm):
    llm(triage={"topic": "off_topic", "emergency": False, "language": "en"})
    with db() as s:
        before = len(s.scalars(select(AuditLog.id).where(AuditLog.action == "assistant.subject", AuditLog.target == RINA)).all())
    ask(client, "Who won the cricket match?")
    with db() as s:
        after = len(s.scalars(select(AuditLog.id).where(AuditLog.action == "assistant.subject", AuditLog.target == RINA)).all())
    assert after == before + 1


def test_handoff_goes_to_the_clinic(client, fresh_seed):
    r = client.post("/handoffs", json={"question": "Can my son get two vaccines on one day?", "subject_tika_id": RAFI},
                    headers=auth(PHONES["rina"]))
    assert r.status_code == 201 and r.json()["clinic"]
    with db() as s:
        assert s.scalar(select(Handoff.question)) == "Can my son get two vaccines on one day?"


def test_malformed_triage_json_is_retried_once(client, monkeypatch):
    """A model now and then returns broken JSON for the triage step: that must not turn into 'assistant unavailable'."""
    calls = []

    def flaky(prompt, **kw):
        calls.append(prompt[:12])
        if prompt.startswith("You sort questions"):
            n = sum(c == "You sort que" for c in calls)
            return LlmResult("{not json" if n == 1 else json.dumps({"topic": "vaccine", "emergency": False, "language": "en",
                                                                   "query_en": "q", "query_bn": "q", "about_own_record": False}),
                             "fake", "fake-lite")
        return LlmResult("{}", "fake", "fake")
    monkeypatch.setattr(answer, "generate", flaky)
    monkeypatch.setattr(retrieve, "embed", lambda *a, **k: (_ for _ in ()).throw(ProviderUnavailable("no key")))
    r = ask(client, "What is the BCG vaccine for?")
    assert r.status_code == 200
    assert calls.count("You sort que") == 2          # tried twice
    assert r.json()["kind"] == "no_info"             # triage worked on the retry; nothing in the knowledge base matched


def test_demo_only_reviews_are_served_only_in_demo_mode(monkeypatch):
    """A registry entry whose reviewer is fictional test data (demo_only / approval: false) is never served as a real review."""
    from app.config import get_settings
    from app.rag import ingest
    block = {"name": "Dr. Test", "registration_number": "TEST-BMDC-000001", "review_status": "demo_only", "approval": False}
    text, demo = ingest.review_of({"reviewer": block})
    assert demo and text.startswith("DEMO ONLY, not a real review") and "TEST-BMDC-000001" in text
    assert ingest.review_of({"reviewer": "Dr. Real (BMDC 12345)"}) == ("Dr. Real (BMDC 12345)", False)
    assert ingest.review_of({}) == ("", False)
    s = get_settings()
    monkeypatch.setattr(s, "demo_mode", False)
    assert not ingest.served({"reviewer": block}) and ingest.served({"reviewer": "Dr. Real (BMDC 12345)"}) and not ingest.served({})
    monkeypatch.setattr(s, "demo_mode", True)
    assert ingest.served({"reviewer": block})


def test_bangla_digit_citations_are_read_as_numbers():
    from app.rag.answer import _ascii_cites
    from app.rag.safety import citations_ok
    text = "বিসিজি টিকা শিশুদের যক্ষ্মার গুরুতর রূপ থেকে রক্ষা করে [১]। ক্লিনিকে জিজ্ঞেস করুন [১][২]।"
    assert not citations_ok(text, {"1", "2"})          # raw Bangla digits are not source numbers
    assert citations_ok(_ascii_cites(text), {"1", "2"})
    assert not citations_ok(_ascii_cites("এটি একটি দীর্ঘ বাক্য যার উৎস নেই [Sources]।"), {"1"})


def test_grouped_citations_are_split():
    from app.rag.answer import _ascii_cites
    assert _ascii_cites("BCG is given at birth [2, 3]. Ask the clinic [1; R].") == "BCG is given at birth [2][3]. Ask the clinic [1][R]."


def test_questions_about_own_doses_match_the_record_pattern():
    from app.rag.answer import _OWN_QUESTION
    for q in ["What vaccine is due next?", "Did he miss a dose?", "আমার পরবর্তী টিকা কবে?", "Is my son overdue?"]:
        assert _OWN_QUESTION.search(q), q
    for q in ["BCG?", "What is the BCG vaccine for?", "বিসিজি টিকা কেন দেওয়া হয়?"]:
        assert not _OWN_QUESTION.search(q), q


def test_due_next_comes_from_the_schedule_without_any_model(monkeypatch):
    """A short 'what is due' question is answered from the rules-engine summary; no model is called."""
    import app.rag.answer as A
    def boom(*a, **k):
        raise AssertionError("no model call expected")
    monkeypatch.setattr(A, "generate", boom)
    due = {"en": "According to this record: BCG Birth dose: due on 2026-12-21 [R]. Please confirm with your clinic.", "bn": "বাংলা [R]"}
    with db() as s:
        r = A.ask(s, "What vaccine is due next?", names=[], record="rec", due=due)
        assert r.kind == "answer" and r.text == due["en"] and [c.n for c in r.citations] == ["R"]
        r = A.ask(s, "আমার পরবর্তী টিকা কবে?", names=[], record="rec", due=due)
        assert r.text == "বাংলা [R]"
        # a longer, clinical question is not hijacked: it goes on to the normal path (here: the mocked model fails the test)
        import pytest
        with pytest.raises(AssertionError):
            A.ask(s, "Is it safe to give the next dose of the vaccine if my child has a mild cold and runny nose today?",
                  names=[], record="rec", due=due)
