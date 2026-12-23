"""Viva rounds: the names people see say what each round means in TalentPath."""

def test_round_names_say_what_each_round_means_here_and_every_round_is_explained():
    from app.core import viva_plan
    assert [viva_plan.ROUND_NAMES[r] for r, _, _ in viva_plan.ROUNDS] == [
        "Explain your solution", "Questions on your own code", "Predict your program's output",
        "Speed and memory of your code", "Tricky inputs and bugs", "Extend your code"]
    plan = [{"round": r} for r, n, _ in viva_plan.ROUNDS for _ in range(n)]
    rows = viva_plan.round_scores(plan, {})
    assert len(rows) == 6 and all(row["about"] for row in rows)
    assert sum(row["weight"] for row in rows) == 1.0
