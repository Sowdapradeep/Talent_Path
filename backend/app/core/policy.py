"""All tunable thresholds and weights in one place (Section 2.3).

These are heuristics, to be calibrated on pilot data (Risk R6)."""

# ---- concept mastery (core/mastery.py) ----
EVIDENCE_WEIGHTS = {
    "diagnostic": 1.0,
    "diagnostic_inferred": 1.0,  # prerequisite of a harder item answered correctly
    "quiz": 0.8,
    "code_run": 0.4,
    "exercise": 1.0,  # a full pass/fail on a practice problem submission
    "assessment": 1.5,
    "viva": 1.5,
    "hint": 0.3,  # hint use counts as weak negative evidence (score 0)
    "topic_check": 1.2,  # answered on your own in a topic check (after asking the chatbot it counts as a quiz)
}

# ---- topic checks (core/topic_check.py) ----
CHECK_PASS_SCORE = 0.70  # share of the check's credit needed to clear a roadmap topic
CHECK_MAX_QUESTIONS = 6
CHECK_MIN_QUESTIONS = 4  # short topics borrow questions from their direct prerequisites
CHECK_OWN_QUESTIONS = 4  # questions on the topic itself (the AI writes more when needed); prerequisites fill in only if too few
CHECKPOINT_CODE_TASKS = 1  # the coding question of a section checkpoint (mandatory: every test must pass)
SECTION_MIN_TOPICS, SECTION_MAX_TOPICS, SECTION_MAX_HOURS = 3, 6, 8.0  # roadmap sections, each ending in a checkpoint
CHECK_EXPIRY_MINUTES = 60  # an abandoned check stops locking the tutor after this
RECENCY_DECAY = 0.85  # each newer observation multiplies older weights by this
MASTERED_SCORE = 0.70
MASTERED_MIN_WEIGHT = 3.0  # direct evidence weight needed: one question is never enough
MASTERED_MIN_EVIDENCE = 3  # separate direct observations (inferred answers and hints do not count)
INDIRECT_SOURCES = ("diagnostic_inferred", "hint")  # shape the score, never prove mastery
NOT_UNDERSTOOD_SCORE = 0.40

# ---- diagnostic assessment (core/assessment.py) ----
DIAGNOSTIC_MAX_ITEMS_PER_TECH = 4
# For an executable technology, this item (0-based, per technology) is a coding problem.
DIAGNOSTIC_CODING_ITEM_AT = 1

# ---- weakness detection (core/weakness.py) ----
WEAKNESS_WINDOW = 8  # most recent observations per concept considered
FAILED_RUNS_THRESHOLD = 3
WRONG_ANSWERS_THRESHOLD = 2
HINTS_THRESHOLD = 3
TEACHING_STRATEGIES = ["simpler_explanation", "worked_example", "step_by_step_trace"]

# ---- roadmap (core/roadmap.py) ----
SLIP_TOLERANCE_DAYS = 2

# ---- verification (core/verification.py) ----
VERIFICATION_WEIGHTS = {
    "initial_assessment": 0.05,
    "concept_mastery": 0.20,
    "independent_assessment": 0.40,
    "viva": 0.30,
    "learning_progress": 0.05,
}
GATE_INDEPENDENT_MIN = 0.60  # must pass the independent coding assessment
GATE_VIVA_MIN = 0.85  # must show understanding of own code
VIVA_PASS_SCORE = 0.50  # viva pass: 50% or more overall...
VIVA_ROUND_MIN = 0.40  # ...and no round below 40%
LEVEL_THRESHOLDS = [(0.85, 3), (0.60, 2)]  # score -> verified level; L4 needs human endorsement (planned)

LEVEL_NAMES = {0: "No knowledge", 1: "Awareness", 2: "Working knowledge", 3: "Practitioner", 4: "Expert"}
