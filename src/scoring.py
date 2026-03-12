import logging
from src.db import get_app, get_reviews_for_app, get_pain_points_for_app, get_opportunity_for_app

logger = logging.getLogger(__name__)


def score_opportunity(db, app_id, weights):
    app = get_app(db, app_id)
    reviews = get_reviews_for_app(db, app_id)
    pain_points = get_pain_points_for_app(db, app_id)
    opportunity = get_opportunity_for_app(db, app_id)

    review_volume = len(reviews)
    review_volume_norm = min(review_volume / 500, 1.0)

    if pain_points:
        avg_severity = sum(pp["severity_score"] for pp in pain_points) / len(pain_points)
    else:
        avg_severity = 0.0

    price_model = app["price_model"] if app else "unknown"
    if price_model == "subscription":
        wtp_signal = 1.0
    elif price_model == "paid":
        wtp_signal = 0.7
    else:
        wtp_signal = 0.3

    complexity_str = opportunity["build_complexity_estimate"] if opportunity else "medium"
    complexity_penalty = {"low": 0.1, "medium": 0.5, "high": 0.9}.get(complexity_str, 0.5)

    score = (
        weights["review_volume"] * review_volume_norm
        + weights["avg_severity"] * avg_severity
        + weights["willingness_to_pay"] * wtp_signal
        - weights["build_complexity_penalty"] * complexity_penalty
    )
    score = max(0.0, min(1.0, score))

    db.execute(
        "UPDATE opportunities SET opportunity_score = ?, willingness_to_pay_signal = ?, avg_severity = ? WHERE app_id = ?",
        (score, wtp_signal, avg_severity, app_id),
    )
    db.commit()

    return score


def run_score_stage(db, config):
    weights = config["scoring_weights"]
    rows = db.execute("SELECT DISTINCT app_id FROM opportunities").fetchall()
    for row in rows:
        score = score_opportunity(db, row["app_id"], weights)
        logger.info(f"App {row['app_id']}: score={score:.3f}")
