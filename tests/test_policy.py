from backend.policy import load_policy


def test_policy_uses_mode_specific_label_thresholds() -> None:
    policy = load_policy("configs/policies/v1.yaml")

    assert policy.threshold_for("block", "first_name") == 0.90
    assert policy.threshold_for("review", "first_name") == 0.55
    assert policy.action_for("block") == "redact"
    assert policy.action_for("review") == "review"
