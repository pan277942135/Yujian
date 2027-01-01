import logging
import os

from fastapi import HTTPException

from app.historical_duplicate_closure import write_fence_active
from app.detector_runtime import load_detector
from app.main import app, templates as main_templates
from app.fishpose.router import router as fishpose_router
from app.platform.routes.api import router as platform_api_router
from app.platform.routes.portrait import router as platform_portrait_router
from app.platform.routes.qwen_image_edit_lab import router as qwen_image_edit_lab_router
from app.platform.routes.image_studio import router as image_studio_router
from app.platform.routes.qwen_gpu import router as qwen_gpu_router
from app.platform.routes.bside_visual import api_router as bside_visual_api_router, page_router as bside_visual_page_router
from app.platform.routes.bside_assets import router as bside_assets_router
from app.platform.routes.bside_jobs import router as bside_jobs_router
from app.model_publish_api import router as model_publish_router
from app.presence import router as presence_router
from app.dedupe import router as dedupe_router
from app.bulk_review import router as bulk_review_router, templates as bulk_review_templates
from app.inspect import router as inspect_router, templates as inspect_templates
from app.dataset_api import router as dataset_freeze_router
from app.training_api import router as training_router, templates as training_templates
from app.inference_api import router as inference_router, templates as inference_templates
from app.feedback_ingest_api import router as feedback_ingest_router
from app.inference_upload_api import router as inference_upload_router
from app.auth_api import me_router, router as auth_router
from app.catches_api import router as catches_router
from app.batch_upload_api import router as batch_upload_router, templates as batch_upload_templates
from app.intelligence_api import router as intelligence_router, templates as intelligence_templates
from app.crop_qa import router as crop_qa_router, templates as crop_qa_templates
from app.crop_dataset_api import router as crop_dataset_router
from app.crop_review import router as crop_review_router, templates as crop_review_templates
from app.dataset_crop_review import router as dataset_crop_review_router
from app.accepted_bbox_review import router as accepted_bbox_router, templates as accepted_bbox_templates
from app.crop_audit_api import router as crop_audit_router
from app.detector_parity_api import router as detector_parity_router, templates as detector_parity_templates
from app.segmentation_api import router as segmentation_router, templates as segmentation_templates
from app.fish_completion_lab import router as fish_completion_router, templates as fish_completion_templates
from app.fish_completion_auto import router as fish_completion_auto_router, templates as fish_completion_auto_templates
from app.powerpaint_direct_lab import router as powerpaint_direct_router, templates as powerpaint_direct_templates
from app.powerpaint_shape_guided_lab import router as powerpaint_shape_guided_router, templates as powerpaint_shape_guided_templates
from app.segmentation.mask_generator import initialize_segmentation_model
from app.fish_knowledge.api import router as fish_knowledge_router
from app.fish_knowledge.admin import (
    compat_router as fish_knowledge_admin_compat_router,
    router as fish_knowledge_admin_router,
)
from app.fish_knowledge.import_batch import asset_router as fish_knowledge_asset_v13_router, page_router as fish_asset_import_page_router, router as fish_asset_import_router
from app.fish_knowledge.content_seed import seed_fish_knowledge_content
from app.fish_knowledge.seed import seed_initial_fish_knowledge
from app.p0_automation import install_feedback_automation, router as automation_router
from app.unified_nav import install_unified_nav
from app.db import SessionLocal
from app.species_policy import ensure_target_species
from app.platform.routes.pages import router as platform_pages_router
from app.det_fish_console import router as det_fish_console_router
from app.det_fish_negative_pool import router as det_fish_negative_pool_router
from app.services.fish_bside_jobs import recover_pending_bside_jobs
from app.services.image_studio_jobs import recover_pending_image_studio_jobs


logger = logging.getLogger(__name__)


for template_engine in (
    main_templates,
    bulk_review_templates,
    inspect_templates,
    training_templates,
    inference_templates,
    batch_upload_templates,
    intelligence_templates,
    crop_qa_templates,
    crop_review_templates,
    accepted_bbox_templates,
    detector_parity_templates,
    segmentation_templates,
    fish_completion_templates,
    fish_completion_auto_templates,
    powerpaint_direct_templates,
    powerpaint_shape_guided_templates,
):
    install_unified_nav(template_engine)

install_feedback_automation(app)


@app.on_event("startup")
def seed_target_species_catalog() -> None:
    portrait_worker_url = os.getenv("FISH_PORTRAIT_WORKER_URL", "").strip().rstrip("/")
    qwen_worker_url = os.getenv("FISH_QWEN_REFINE_WORKER_URL", "").strip().rstrip("/")
    logger.info(
        "Fish Portrait Worker Config configured=%s url=%s; Qwen Refine Worker configured=%s url=%s",
        bool(portrait_worker_url),
        portrait_worker_url or "<not-configured>",
        bool(qwen_worker_url),
        qwen_worker_url or "<not-configured>",
    )
    initialize_segmentation_model()
    db = SessionLocal()
    try:
        ensure_target_species(db)
        seed_initial_fish_knowledge(db)
        seed_fish_knowledge_content(db)
    finally:
        db.close()
    recovered = recover_pending_bside_jobs()
    logger.info("B-side durable queue recovery dispatched=%s", recovered)
    studio_recovered = recover_pending_image_studio_jobs()
    logger.info("Image Studio durable queue recovery pending=%s", studio_recovered)


@app.get("/health/deploy")
def deployment_health() -> dict:
    feedback_ingest_key_configured = bool(os.getenv("FEEDBACK_INGEST_KEY", "").strip())
    model_publish_configured = bool(os.getenv("YUJIAN_GITHUB_RELEASE_TOKEN", "").strip())
    portrait_worker_url = os.getenv("FISH_PORTRAIT_WORKER_URL", "").strip().rstrip("/")
    portrait_worker_configured = bool(portrait_worker_url)
    qwen_worker_url = os.getenv("FISH_QWEN_REFINE_WORKER_URL", "").strip().rstrip("/")
    qwen_worker_configured = bool(qwen_worker_url)
    return {
        "status": "ok",
        "version": app.version,
        "git_commit": os.getenv("APP_GIT_COMMIT", "unknown"),
        "revision": os.getenv("K_REVISION", "unknown"),
        "service": os.getenv("K_SERVICE", "unknown"),
        "feedback_ingest_path": "/api/feedback/ingest",
        "inference_upload_path": "/api/v1/inference/upload",
        "user_auth_path": "/api/v1/auth/login",
        "account_profile_path": "/api/v1/me",
        "account_privacy_path": "/api/v1/me/privacy",
        "user_catches_path": "/api/v1/catches",
        "feedback_ingest_key_configured": feedback_ingest_key_configured,
        "historical_duplicate_closure_write_fence_active": write_fence_active(),
        "model_publish_path": "/api/models/{model_id}/publish",
        "model_publish_configured": model_publish_configured,
        "portrait_worker_path": "/api/platform/portrait/jobs",
        "portrait_worker_configured": portrait_worker_configured,
        "portrait_worker_url": portrait_worker_url or None,
        "qwen_refine_worker_path": "/api/platform/portrait/worker-health?mode=fish_preserve_refine_qwen_v1",
        "qwen_refine_worker_configured": qwen_worker_configured,
        "qwen_refine_worker_url": qwen_worker_url or None,
    }


@app.get("/health/detector")
def detector_health() -> dict:
    try:
        detector = load_detector()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="production detector is unavailable") from exc
    return {
        "status": "ok",
        "model_version": detector.model_version,
        "onnx_sha256": detector.onnx_sha256,
        "onnx_bytes": detector.onnx_bytes,
        "input_size": detector.input_size,
    }


app.include_router(presence_router)
app.include_router(dedupe_router)
app.include_router(bulk_review_router)
app.include_router(inspect_router)
app.include_router(dataset_freeze_router)
app.include_router(training_router)
app.include_router(inference_router)
app.include_router(feedback_ingest_router)
app.include_router(inference_upload_router)
app.include_router(auth_router)
app.include_router(me_router)
if os.getenv("AC_API") == "1":
    from app.achievements.api import laboratory_router
    from app.db import engine

    app.include_router(laboratory_router(engine))
else:
    app.include_router(catches_router)
app.include_router(bside_jobs_router)
app.include_router(batch_upload_router)
app.include_router(automation_router)
app.include_router(intelligence_router)
app.include_router(crop_qa_router)
app.include_router(crop_dataset_router)
app.include_router(crop_review_router)
app.include_router(dataset_crop_review_router)
app.include_router(accepted_bbox_router)
app.include_router(crop_audit_router)
app.include_router(detector_parity_router)
app.include_router(segmentation_router)
app.include_router(fish_completion_router)
app.include_router(fish_completion_auto_router)
app.include_router(powerpaint_direct_router)
app.include_router(powerpaint_shape_guided_router)
app.include_router(fish_knowledge_router)
app.include_router(fish_knowledge_admin_router)
app.include_router(fish_knowledge_admin_compat_router)

app.include_router(fish_asset_import_router)
app.include_router(fish_knowledge_asset_v13_router)
app.include_router(fish_asset_import_page_router)
app.include_router(platform_pages_router)
app.include_router(det_fish_console_router)
app.include_router(det_fish_negative_pool_router)
app.include_router(platform_portrait_router)
app.include_router(qwen_image_edit_lab_router)
app.include_router(image_studio_router)
app.include_router(qwen_gpu_router)
app.include_router(bside_visual_page_router)
app.include_router(bside_visual_api_router)
app.include_router(bside_assets_router)
app.include_router(platform_api_router)
app.include_router(model_publish_router)
app.include_router(fishpose_router)
