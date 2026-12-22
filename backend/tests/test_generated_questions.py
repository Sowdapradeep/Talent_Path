"""Generated topic questions offer wrong options from the same technology only, never from another one."""
from app.core import assessment, catalog


def test_a_generated_question_offers_only_statements_from_its_own_technology(db):
    concept = catalog.get_concept(db, "linux.shell")
    item = assessment.generate_item(db, concept)
    assert item is not None
    linux_text = " ".join(c.notes + " " + (catalog.why(c.id) or "") for c in catalog.concepts_of(db, "linux"))
    # every option, right or wrong, comes from the Linux topics' own notes (no Selenium, no cross-browser testing)
    for option in item["options"]:
        assert option.rstrip(".") in linux_text, option
    assert item["options"][item["answer"]].rstrip(".") in concept.notes
    assert len(item["options"]) >= 3 and len(set(item["options"])) == len(item["options"])


def test_a_technology_without_enough_material_gets_no_made_up_question(db):
    for tech in ("azure", "gcp", "mysql"):  # one topic each: nothing in the same technology to compare with
        only = catalog.concepts_of(db, tech)
        if len(only) == 1:
            assert assessment.generate_item(db, only[0]) is None


def test_every_generated_question_stays_within_its_technology(db):
    for tech in {c.technology_id for c in db.query(type(catalog.concepts_of(db, "linux")[0])).all()}:
        concepts = catalog.concepts_of(db, tech)
        text = " ".join(c.notes + " " + (catalog.why(c.id) or "") for c in concepts)
        for c in concepts:
            item = assessment.generate_item(db, c)
            if item is not None:
                assert all(o.rstrip(".") in text for o in item["options"]), (tech, c.id)
