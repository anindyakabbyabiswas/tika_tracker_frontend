"""Schedule rules (FR-SCH-01, FR-SCH-02, FR-SCH-04). SRS section 10: 100% of rule cases must pass."""
from datetime import date, timedelta

from app.rules.engine import CourseInfo, GivenDose, Subject, check_hajj, compute_schedule, load_rules

TODAY = date(2026, 12, 21)


def status_of(schedule, code, no):
    return next(d for d in schedule.doses if d.vaccine_code == code and d.dose_no == no)


def test_rules_file_is_versioned_and_every_series_cites_a_source():
    rules = load_rules()
    assert rules["version"]
    for s in rules["series"]:
        assert s["source"], s["id"]
        assert s["reviewed"] is False  # flips to true only after doctor review


def test_newborn_six_days_has_bcg_and_opv0_due_and_penta_upcoming():
    s = compute_schedule(Subject(TODAY - timedelta(days=6), "F"), [], [], TODAY)
    assert status_of(s, "BCG", 1).status == "due"
    assert status_of(s, "OPV", 0).status == "due"
    assert status_of(s, "PENTA", 1).status == "upcoming"
    assert s.overall == "due"


def test_birth_dose_becomes_overdue_after_window():
    s = compute_schedule(Subject(TODAY - timedelta(days=20), "M"), [], [], TODAY)
    bcg = status_of(s, "BCG", 1)
    assert bcg.status == "overdue" and bcg.days_overdue == 20


def test_only_first_open_dose_in_a_series_is_actionable():
    s = compute_schedule(Subject(TODAY - timedelta(days=200), "M"), [], [], TODAY)
    assert status_of(s, "PENTA", 1).status == "overdue"
    assert status_of(s, "PENTA", 2).status == "upcoming"
    assert status_of(s, "PENTA", 3).status == "upcoming"


def test_late_start_uses_interval_from_actual_previous_dose():
    dob = TODAY - timedelta(days=150)
    given = [GivenDose("PENTA", 1, TODAY - timedelta(days=10))]
    s = compute_schedule(Subject(dob, "M"), given, [], TODAY)
    p2 = status_of(s, "PENTA", 2)
    assert p2.due_date == TODAY + timedelta(days=18)  # 28 days after the late dose 1, not age 70 days
    assert p2.status == "upcoming"


def test_series_past_catch_up_age_with_no_record_is_not_listed():
    s = compute_schedule(Subject(date(2017, 3, 1), "M"), [], [], TODAY)
    assert not any(d.vaccine_code == "PENTA" for d in s.doses)


def test_partial_series_past_catch_up_age_shows_missed_without_driving_overall():
    given = [GivenDose("PENTA", 1, date(2017, 4, 15))]
    s = compute_schedule(Subject(date(2017, 3, 1), "M"), given, [], TODAY)
    assert status_of(s, "PENTA", 2).status == "missed"
    assert s.overall == "up_to_date"


def test_rabies_pep_dose3_due_tomorrow_then_overdue_with_12h_escalation():
    start = TODAY - timedelta(days=6)
    given = [GivenDose("RABIES", 1, start), GivenDose("RABIES", 2, start + timedelta(days=3))]
    course = [CourseInfo("rabies_pep", start)]
    subj = Subject(date(2017, 3, 1), "M")
    s = compute_schedule(subj, given, course, TODAY)
    d3 = status_of(s, "RABIES", 3)
    assert d3.status == "due_soon" and d3.due_date == TODAY + timedelta(days=1)
    assert d3.escalate_after_hours == 12
    assert compute_schedule(subj, given, course, TODAY + timedelta(days=1)).overall == "due"
    later = compute_schedule(subj, given, course, TODAY + timedelta(days=2))
    assert status_of(later, "RABIES", 3).status == "overdue"
    assert status_of(later, "RABIES", 4).status == "upcoming"


def test_td_for_women_15_to_49_not_for_men():
    woman = compute_schedule(Subject(date(1994, 5, 1), "F"), [], [], TODAY)
    man = compute_schedule(Subject(date(1988, 5, 1), "M"), [], [], TODAY)
    assert status_of(woman, "TD", 1).status == "overdue"
    assert not any(d.vaccine_code == "TD" for d in man.doses)


def test_td_completed_five_doses_is_up_to_date():
    dates = [date(2010, 1, 1), date(2010, 2, 1), date(2010, 9, 1), date(2011, 9, 1), date(2012, 9, 1)]
    given = [GivenDose("TD", i + 1, d) for i, d in enumerate(dates)]
    s = compute_schedule(Subject(date(1994, 5, 1), "F"), given, [], TODAY)
    assert s.overall == "up_to_date"


def test_men_adult_td_record_kept_as_history():
    given = [GivenDose("TD", 2, date(2025, 6, 4))]
    s = compute_schedule(Subject(date(1988, 5, 1), "M"), given, [], TODAY)
    assert [h.vaccine_code for h in s.history] == ["TD"]


def test_hpv_single_dose_girls_only():
    girl = compute_schedule(Subject(date(2012, 6, 1), "F"), [GivenDose("HPV", 1, date(2026, 9, 3))], [], TODAY)
    boy = compute_schedule(Subject(date(2012, 6, 1), "M"), [], [], TODAY)
    assert status_of(girl, "HPV", 1).status == "given"
    assert not any(d.vaccine_code == "HPV" for d in boy.doses)


def test_annual_flu_for_65_plus_recurs():
    given = [GivenDose("FLU", 1, TODAY - timedelta(days=360))]
    s = compute_schedule(Subject(date(1959, 2, 1), "M"), given, [], TODAY)
    flu = next(d for d in s.doses if d.vaccine_code == "FLU")
    assert flu.status == "due_soon" and flu.due_date == TODAY + timedelta(days=5)


def test_pregnancy_flag_does_not_break_schedule():
    s = compute_schedule(Subject(date(1998, 1, 1), "F", pregnant=True), [], [], TODAY)
    assert status_of(s, "TD", 1).status in ("due", "overdue")


def test_future_dob_returns_nothing():
    assert compute_schedule(Subject(TODAY + timedelta(days=3), "F"), [], [], TODAY).doses == []


# ---- Hajj rule: same cases as the Round 1 agency portal ----
DEPARTS = date(2027, 5, 10)


def test_hajj_missing():
    assert check_hajj([], DEPARTS).code == "missing"


def test_hajj_conjugate_within_5_years_ready():
    r = check_hajj([GivenDose("MEN_ACWY", 1, date(2026, 11, 20), product="conjugate")], DEPARTS)
    assert r.ok and r.valid_until == date(2031, 11, 20)


def test_hajj_polysaccharide_older_than_3_years_expired():
    assert check_hajj([GivenDose("MEN_ACWY", 1, date(2023, 2, 14), product="polysaccharide")], DEPARTS).code == "expired"


def test_hajj_dose_less_than_10_days_before_travel_is_late():
    assert check_hajj([GivenDose("MEN_ACWY", 1, date(2027, 5, 5), product="conjugate")], DEPARTS).code == "late"


# ---- review fixes: missed series, course-less course doses, repeat courses, pregnancy ----

def test_doses_after_a_missed_dose_are_missed_and_never_the_next_dose():
    given = [GivenDose("PENTA", 1, date(2017, 4, 15))]
    s = compute_schedule(Subject(date(2017, 3, 1), "M"), given, [], TODAY)
    assert status_of(s, "PENTA", 3).status == "missed"
    assert s.next_open() is None or s.next_open().due_date >= TODAY


def test_abandoned_rabies_course_does_not_point_to_past_dates():
    start = TODAY - timedelta(days=60)
    s = compute_schedule(Subject(date(2017, 3, 1), "M"), [GivenDose("RABIES", 1, start, course_id="c1")],
                         [CourseInfo("rabies_pep", start, id="c1")], TODAY)
    assert {status_of(s, "RABIES", n).status for n in (2, 3, 4)} == {"missed"}
    assert s.next_open() is None and s.overall == "up_to_date"


def test_course_dose_without_a_course_is_history_not_overdue_since_birth():
    s = compute_schedule(Subject(date(2017, 3, 1), "M"), [GivenDose("RABIES", 1, date(2024, 5, 2), source="scan")], [], TODAY)
    assert not any(d.vaccine_code == "RABIES" for d in s.doses)
    assert [h.vaccine_code for h in s.history] == ["RABIES"] and s.overall == "up_to_date"


def test_new_rabies_course_does_not_reuse_old_course_doses():
    old = date(2024, 5, 1)
    given = [GivenDose("RABIES", n, old + timedelta(days=d), course_id="old") for n, d in ((1, 0), (2, 3), (3, 7), (4, 14))]
    courses = [CourseInfo("rabies_pep", old, active=False, id="old"), CourseInfo("rabies_pep", TODAY, id="new")]
    s = compute_schedule(Subject(date(2017, 3, 1), "M"), given, courses, TODAY)
    assert status_of(s, "RABIES", 1).status == "due"
    assert len(s.history) == 4  # the old course stays visible as history


def test_pregnancy_condition_in_rules_is_applied():
    rules = {"version": "t", "series": [{
        "id": "preg_only", "course": "td", "vaccine": "TD", "applies": {"sex": "F", "pregnant": True},
        "doses": [{"no": 1, "label": "Dose 1", "min_age_days": 0}], "due_window_days": 30, "source": "test"}]}
    preg = compute_schedule(Subject(date(1998, 1, 1), "F", pregnant=True), [], [], TODAY, rules)
    not_preg = compute_schedule(Subject(date(1998, 1, 1), "F"), [], [], TODAY, rules)
    assert len(preg.doses) == 1 and not_preg.doses == []
