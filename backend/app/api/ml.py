from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.config import ROOT_DIR
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.models import MlModel, MlPrediction, ProcessingJob, User
from app.schemas.schemas import MlPredictRequest, MlTrainRequest
from app.services.audit_service import create_notification, record_audit
from app.services.r_client import r_client

router = APIRouter(tags=["Machine Learning (R Engine)"])


@router.post("/ml/train")
def train_ml_models(
    payload: MlTrainRequest,
    current_user: User = Depends(require_roles(["admin", "faculty", "hod"])),
    db: Session = Depends(get_db),
):
    dataset_path = payload.dataset_path
    if not dataset_path:
        default_csv = ROOT_DIR / "datasets" / "synthetic_student_performance_ml.csv"
        if default_csv.exists():
            dataset_path = str(default_csv)

    job = ProcessingJob(
        job_type="ml_train",
        status="processing",
        current_stage="Training Decision Tree, Random Forest & Baseline in R",
        total_stages=2,
        progress_pct=40,
        payload={"dataset_path": dataset_path, "seed": payload.seed},
        created_by=current_user.id,
    )
    db.add(job)
    db.flush()

    try:
        r_res = r_client.train_ml({"dataset_path": dataset_path, "seed": payload.seed})
        # Deactivate older models
        db.query(MlModel).update({MlModel.is_active: False})

        saved_models = []
        for m in r_res.get("models", []):
            row = MlModel(
                model_name=m["model_name"],
                algorithm=m["algorithm"],
                model_version=m["model_version"],
                artifact_path=m["artifact_path"],
                dataset_size=int(m["dataset_size"]),
                train_size=int(m["train_size"]),
                test_size=int(m["test_size"]),
                accuracy=float(m["accuracy"]),
                macro_precision=float(m["macro_precision"]),
                macro_recall=float(m["macro_recall"]),
                macro_f1=float(m["macro_f1"]),
                confusion_matrix=m["confusion_matrix"],
                feature_importance=m.get("feature_importance") or {},
                class_distribution=m.get("class_distribution") or {},
                is_active=bool(m.get("is_active")),
                trained_by=current_user.id,
            )
            db.add(row)
            db.flush()
            saved_models.append({
                "id": row.id,
                **m,
            })

        job.status = "completed"
        job.current_stage = "Models trained and evaluated"
        job.progress_pct = 100
        job.result = {"model_version": r_res.get("model_version"), "active_algorithm": r_res.get("active_algorithm")}

        create_notification(
            db,
            title="ML Models Trained Successfully",
            message=f"Trained Random Forest, Decision Tree, and Baseline ({r_res.get('model_version')}). Active: {r_res.get('active_algorithm')}.",
            category="ml",
            severity="success",
            user_id=current_user.id,
            link_url="/ml",
        )
        record_audit(
            db,
            action="ML_MODELS_TRAINED",
            entity_type="ml_model",
            entity_id=r_res.get("model_version"),
            user=current_user,
            details={"active_algorithm": r_res.get("active_algorithm")},
        )
        db.commit()
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        db.commit()
        raise

    return {
        "job_id": job.id,
        **r_res,
        "models": saved_models,
    }


@router.post("/ml/predict")
def predict_student_attainment(
    payload: MlPredictRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    active_model = db.query(MlModel).filter(MlModel.is_active.is_(True)).order_by(MlModel.trained_at.desc()).first()
    if not active_model:
        raise HTTPException(
            status_code=400,
            detail="No trained ML model exists yet. Please train the R ML models first before making predictions.",
        )

    features = {
        "prev_unit_test_pct": payload.prev_unit_test_pct,
        "assignment_avg_pct": payload.assignment_avg_pct,
        "quiz_avg_pct": payload.quiz_avg_pct,
        "practical_pct": payload.practical_pct,
        "prev_semester_gpa_pct": payload.prev_semester_gpa_pct,
        "historical_co_avg_pct": payload.historical_co_avg_pct,
        "assessment_completion_rate": payload.assessment_completion_rate,
    }

    r_res = r_client.predict_ml({"features": features, "algorithm": payload.algorithm})
    if r_res.get("error"):
        raise HTTPException(status_code=400, detail=r_res.get("message", "ML prediction failed."))

    pred_row = MlPrediction(
        student_id=payload.student_id,
        course_id=payload.course_id,
        model_id=active_model.id,
        input_features=features,
        predicted_level=int(r_res["predicted_level"]),
        probabilities=r_res["probabilities"],
        risk_level=r_res["risk_level"],
        contributing_factors=r_res["contributing_factors"],
        suggested_actions=r_res["suggested_actions"],
        predicted_by=current_user.id,
    )
    db.add(pred_row)
    record_audit(
        db,
        action="ML_PREDICTION_GENERATED",
        entity_type="ml_prediction",
        user=current_user,
        details={"predicted_level": pred_row.predicted_level, "risk_level": pred_row.risk_level},
    )
    db.commit()

    return {
        "prediction_id": pred_row.id,
        **r_res,
    }


@router.get("/ml/metrics")
def get_ml_metrics(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    latest_models = db.query(MlModel).order_by(MlModel.trained_at.desc()).limit(3).all()
    if not latest_models:
        return {"trained": False, "models": [], "message": "No ML models trained yet."}

    return {
        "trained": True,
        "models": [
            {
                "id": m.id,
                "model_name": m.model_name,
                "algorithm": m.algorithm,
                "model_version": m.model_version,
                "dataset_size": m.dataset_size,
                "train_size": m.train_size,
                "test_size": m.test_size,
                "accuracy": float(m.accuracy),
                "macro_precision": float(m.macro_precision),
                "macro_recall": float(m.macro_recall),
                "macro_f1": float(m.macro_f1),
                "confusion_matrix": m.confusion_matrix,
                "feature_importance": m.feature_importance,
                "class_distribution": m.class_distribution,
                "is_active": m.is_active,
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
            }
            for m in latest_models
        ],
    }


@router.get("/ml/models")
def list_ml_models(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(MlModel).order_by(MlModel.trained_at.desc()).limit(20).all()


@router.get("/ml/predictions")
def list_recent_predictions(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(MlPrediction).order_by(MlPrediction.created_at.desc()).limit(30).all()
