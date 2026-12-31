from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import relationship, synonym

from app.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class Batch(Base):
    __tablename__ = "batches"

    batch_id = Column(String(128), primary_key=True)
    source = Column(String(128), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    image_count = Column(Integer, nullable=False, default=0)
    manifest_uri = Column(Text, nullable=False)
    raw_uri = Column(Text, nullable=False)
    status = Column(String(64), nullable=False, default="INGESTED")
    notes = Column(Text)

    images = relationship("ImageAsset", back_populates="batch", cascade="all, delete-orphan")
    crop_reviews = relationship("BatchCropReview", back_populates="batch", cascade="all, delete-orphan")


class SpeciesCatalog(Base):
    """Stable species identity independent from any one model's class index."""

    __tablename__ = "species_catalog"

    species_key = Column(String(128), primary_key=True)
    catalog_order = Column(Integer, nullable=False, unique=True, index=True)
    common_name_zh = Column(String(128), nullable=False, unique=True, index=True)
    common_name_en = Column(String(256))
    scientific_name = Column(String(256))
    status = Column(String(32), nullable=False, default="candidate", index=True)
    is_other = Column(Boolean, nullable=False, default=False)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class AppUser(Base):
    """A YuJian App account, deliberately separate from the Model Factory console."""

    __tablename__ = "users"

    id = Column(String(36), primary_key=True)
    username = Column(String(64), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    nickname = Column(String(64), nullable=False)
    disabled = Column(Boolean, nullable=False, default=False, server_default="false")
    token_version = Column(Integer, nullable=False, default=0, server_default="0")
    profile_version = Column(Integer, nullable=False, default=1, server_default="1")
    avatar_url = Column(Text)
    # The object name stays server-side.  The App receives only its
    # authenticated media gateway URL, never a bucket path or public GCS URL.
    avatar_object_name = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    catches = relationship("FishCatch", back_populates="user", cascade="all, delete-orphan")
    bside_jobs = relationship("FishBsideJob", back_populates="user", cascade="all, delete-orphan")
    privacy_setting = relationship(
        "UserPrivacySetting", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    privacy_audits = relationship("UserPrivacyAudit", back_populates="user", cascade="all, delete-orphan")


class UserPrivacySetting(Base):
    """Current server-side privacy state for one consumer App account."""

    __tablename__ = "user_privacy_settings"

    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    ai_model_improvement_enabled = Column(Boolean, nullable=False, default=False)
    ai_model_improvement_updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    ai_model_improvement_consent_version = Column(String(128))

    user = relationship("AppUser", back_populates="privacy_setting")


class UserPrivacyAudit(Base):
    """Append-only consent and withdrawal record; never overwrite history."""

    __tablename__ = "user_privacy_audit"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ai_model_improvement_enabled = Column(Boolean, nullable=False)
    consent_version = Column(String(128), nullable=False)
    source = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = relationship("AppUser", back_populates="privacy_audits")


class FishCatch(Base):
    """One user-confirmed recognition result in the MVP fishing archive."""

    __tablename__ = "fish_catches"
    __table_args__ = (
        UniqueConstraint("user_id", "client_record_id", name="uq_fish_catches_user_client_record"),
        CheckConstraint("length_cm IS NULL OR (length_cm > 0 AND length_cm <= 1000)", name="ck_fish_catches_length_cm_range"),
        CheckConstraint("weight_kg IS NULL OR (weight_kg > 0 AND weight_kg <= 1000)", name="ck_fish_catches_weight_kg_range"),
    )

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    image_url = Column(Text, nullable=False)
    # The GCS path is internal.  App clients only receive the authenticated
    # /api/v1/catches/{id}/media gateway URL stored in image_url.
    image_object_name = Column(Text, nullable=False)
    species_id = Column(String(128), nullable=False, index=True)
    species_name = Column(String(128), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    model_version = Column(String(128), nullable=False, index=True)
    detector_result_json = Column(Text)
    classifier_result_json = Column(Text)
    # Product-facing metadata is stored independently of the diagnostic JSON.
    # metadata_version=0 marks legacy rows eligible for read-only JSON fallback;
    # new writes set it to 1, making explicit nulls authoritative.
    length_cm = Column(Float)
    weight_kg = Column(Float)
    location = Column(Text)
    story = Column(Text)
    metadata_version = Column(Integer, nullable=False, default=0, server_default="0")
    client_record_id = Column(String(128))
    deleted_at = Column(DateTime(timezone=True))
    captured_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    # The record remains the product-facing source of truth; the job stores
    # the detailed per-stage trace for the asynchronous B-side pipeline.
    bside_status = Column(String(16), nullable=False, default="NONE", index=True)
    bside_result_uri = Column(Text)
    bside_result_object_name = Column(Text)
    bside_generated_at = Column(DateTime(timezone=True))
    bside_job_id = Column(String(36), index=True)

    user = relationship("AppUser", back_populates="catches")
    bside_jobs = relationship("FishBsideJob", back_populates="fish_record", cascade="all, delete-orphan")


class FishBsideJob(Base):
    """Durable, user-owned work item for the existing B-side visual pipeline."""

    __tablename__ = "fish_bside_job"

    id = Column(String(36), primary_key=True)
    fish_record_id = Column(String(36), ForeignKey("fish_catches.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(16), nullable=False, default="PENDING", index=True)
    input_image_uri = Column(Text)
    transparent_fish_uri = Column(Text)
    standardized_fish_uri = Column(Text)
    pose_metadata_json = Column(Text)
    outlined_fish_uri = Column(Text)
    background_id = Column(Integer, ForeignKey("bside_background.id", ondelete="SET NULL"), index=True)
    outline_style_id = Column(Integer, ForeignKey("bside_outline_style.id", ondelete="SET NULL"), index=True)
    outline_profile_id = Column(Integer, ForeignKey("bside_background_outline_profile.id", ondelete="SET NULL"), index=True)
    style_seed = Column(Integer)
    result_uri = Column(Text)
    result_object_name = Column(Text)
    error_code = Column(String(128))
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))

    fish_record = relationship("FishCatch", back_populates="bside_jobs")
    user = relationship("AppUser", back_populates="bside_jobs")


class ImageAsset(Base):
    __tablename__ = "image_assets"
    __table_args__ = (UniqueConstraint("batch_id", "image_id", name="uq_image_batch_image"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(128), ForeignKey("batches.batch_id"), nullable=False, index=True)
    image_id = Column(String(256), nullable=False, index=True)
    file_name = Column(String(512), nullable=False)
    object_name = Column(Text, nullable=False)
    gcs_uri = Column(Text, nullable=False)
    source_url = Column(Text)
    source_platform = Column(String(128))
    claimed_species = Column(String(128))
    truth_species = Column(String(128), index=True)
    truth_status = Column(String(64), nullable=False, default="UNCERTAIN", index=True)
    review_status = Column(String(64), nullable=False, default="pending", index=True)
    training_eligible = Column(Boolean, nullable=False, default=True, index=True)
    training_exclusion_reason = Column(String(64), index=True)
    duplicate_of_image_asset_id = Column(Integer, ForeignKey("image_assets.id"), index=True)
    training_eligibility_source = Column(Text)
    training_eligibility_updated_at = Column(DateTime(timezone=True))
    scene = Column(String(64))
    lighting = Column(String(64))
    quality = Column(String(64))
    group_id = Column(String(256), index=True)
    notes = Column(Text)
    reviewed_by = Column(String(256))
    reviewed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    batch = relationship("Batch", back_populates="images")
    review_events = relationship("ReviewEvent", back_populates="image", cascade="all, delete-orphan")
    crop_review = relationship("BatchCropReview", back_populates="image", uselist=False, cascade="all, delete-orphan")
    duplicate_of_image_asset = relationship(
        "ImageAsset",
        remote_side=[id],
        foreign_keys=[duplicate_of_image_asset_id],
        uselist=False,
    )


class GlobalImageContent(Base):
    """One globally unique exact image content identity.

    This registry deliberately sits beside ``ImageAsset`` instead of adding a
    uniqueness constraint to it.  Historical batches can contain duplicates;
    new ingestion paths must consult this table before creating another live
    asset.
    """

    __tablename__ = "global_image_contents"
    __table_args__ = (UniqueConstraint("sha256", name="uq_global_image_content_sha256"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    sha256 = Column(String(64), nullable=False, index=True)
    lifecycle_status = Column(String(16), nullable=False, default="RESERVED", index=True)
    status = synonym("lifecycle_status")
    canonical_batch_id = Column(String(128), index=True)
    canonical_image_id = Column(String(256), index=True)
    canonical_image_asset_id = Column(Integer, ForeignKey("image_assets.id"), index=True)
    canonical_object_name = Column(Text)
    incoming_batch_id = Column(String(128), index=True)
    incoming_path = Column(Text)
    source = Column(String(128))
    last_error = Column(Text)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    canonical_image_asset = relationship("ImageAsset", foreign_keys=[canonical_image_asset_id])


class GlobalDuplicateAudit(Base):
    """Append-only record of every new-ingestion exact duplicate decision."""

    __tablename__ = "global_duplicate_audits"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sha256 = Column(String(64), nullable=False, index=True)
    incoming_batch_id = Column(String(128), nullable=False, index=True)
    incoming_path = Column(Text, nullable=False)
    source = Column(String(128), nullable=False)
    canonical_batch_id = Column(String(128))
    canonical_image_id = Column(String(256))
    canonical_image_asset_id = Column(Integer, ForeignKey("image_assets.id"))
    canonical_object_name = Column(Text)
    reason = Column(String(64), nullable=False, default="GLOBAL_EXACT_DUPLICATE")
    blocked_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


class GlobalImageDuplicateMember(Base):
    """Historical ImageAsset membership for a global exact-content group."""

    __tablename__ = "global_image_duplicate_members"
    __table_args__ = (
        UniqueConstraint("sha256", "image_asset_id", name="uq_global_duplicate_member_asset"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    sha256 = Column(String(64), nullable=False, index=True)
    image_asset_id = Column(Integer, ForeignKey("image_assets.id"), nullable=False, index=True)
    batch_id = Column(String(128), nullable=False, index=True)
    image_id = Column(String(256), nullable=False)
    object_name = Column(Text)
    recorded_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    image_asset = relationship("ImageAsset", foreign_keys=[image_asset_id])


class BatchCropReview(Base):
    """Human gate for turning a normal Batch image into a reviewed crop.

    ``candidate_bbox_json`` is a detector/presence suggestion only.  The
    builder consumes ``accepted_bbox_json`` and rows in ACCEPTED or
    TRAINING_READY state; it never promotes the candidate implicitly.
    """

    __tablename__ = "batch_crop_reviews"
    __table_args__ = (
        UniqueConstraint("image_asset_id", name="uq_batch_crop_review_image"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(128), ForeignKey("batches.batch_id"), nullable=False, index=True)
    image_asset_id = Column(Integer, ForeignKey("image_assets.id"), nullable=False, index=True)
    image_id = Column(String(256), nullable=False, index=True)
    candidate_bbox_json = Column(Text)
    accepted_bbox_json = Column(Text)
    detector_version = Column(String(128), index=True)
    species_key = Column(String(128), index=True)
    species_name = Column(String(128))
    # Contract aliases keep the physical schema compact while accepting the
    # explicit names used by API clients and review exports.
    accepted_species_key = synonym("species_key")
    accepted_species_name = synonym("species_name")
    status = Column(String(32), nullable=False, default="REVIEW_REQUIRED", index=True)
    reviewer = Column(String(256))
    reviewed_at = Column(DateTime(timezone=True))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    image = relationship("ImageAsset", back_populates="crop_review")
    batch = relationship("Batch", back_populates="crop_reviews")


class DatasetCropReview(Base):
    """Human bbox gate for images inherited from an immutable Dataset Freeze.

    Species, class index and split are copied from the parent manifest for
    traceability; they are never edited by the crop reviewer.
    """

    __tablename__ = "dataset_crop_reviews"
    __table_args__ = (
        UniqueConstraint("source_dataset_version", "image_id", name="uq_dataset_crop_review_source_image"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_dataset_version = Column(String(128), ForeignKey("datasets.dataset_version"), nullable=False, index=True)
    source_manifest_uri = Column(Text, nullable=False)
    image_id = Column(String(256), nullable=False, index=True)
    source_image_id = Column(String(256), nullable=False)
    source_image_gcs_uri = Column(Text, nullable=False)
    species_key = Column(String(128), nullable=False, index=True)
    species_name = Column(String(128), nullable=False)
    class_index = Column(Integer, nullable=False)
    split = Column(String(16), nullable=False, index=True)
    group_id = Column(String(256))
    candidate_bbox_json = Column(Text)
    detector_version = Column(String(128), index=True)
    detector_confidence = Column(Float)
    bbox_area_ratio = Column(Float)
    aspect_ratio = Column(Float)
    quality_score = Column(Float)
    quality_status = Column(String(32), index=True)
    all_detections_json = Column(Text)
    detector_error = Column(Text)
    accepted_bbox_json = Column(Text)
    bbox_source = Column(String(64))
    crop_uri = Column(Text)
    crop_status = Column(String(32), index=True)
    crop_error = Column(Text)
    review_status = Column(String(32), nullable=False, default="BBOX_REQUIRED", index=True)
    reviewer = Column(String(256))
    reviewed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class DatasetCropReviewEvent(Base):
    __tablename__ = "dataset_crop_review_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_dataset_version = Column(String(128), nullable=False, index=True)
    image_id = Column(String(256), nullable=False, index=True)
    action = Column(String(64), nullable=False)
    reviewer = Column(String(256))
    before_json = Column(Text)
    after_json = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class ReviewEvent(Base):
    __tablename__ = "review_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    image_asset_id = Column(Integer, ForeignKey("image_assets.id"), nullable=False, index=True)
    action = Column(String(64), nullable=False)
    reviewer = Column(String(256))
    before_json = Column(Text)
    after_json = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    image = relationship("ImageAsset", back_populates="review_events")


class DetectorNegativePoolEntry(Base):
    """Current DET_FISH-only membership for a human-confirmed no-fish scene.

    This table is intentionally separate from ImageAsset review state and the
    frozen bulk-review workflow. Membership is soft-removed so a user can
    inspect, remove, and later re-add the same source without losing history.
    """

    __tablename__ = "det_fish_negative_pool_entries"
    __table_args__ = (
        UniqueConstraint("image_asset_id", name="uq_det_fish_negative_pool_asset"),
        CheckConstraint("state IN ('ACTIVE', 'REMOVED')", name="ck_det_fish_negative_pool_state"),
        Index(
            "uq_det_fish_negative_pool_active_source_sha256",
            "source_image_sha256",
            unique=True,
            sqlite_where=text("state = 'ACTIVE' AND source_image_sha256 IS NOT NULL"),
            postgresql_where=text("state = 'ACTIVE' AND source_image_sha256 IS NOT NULL"),
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    image_asset_id = Column(Integer, ForeignKey("image_assets.id"), nullable=False, index=True)
    source_kind = Column(String(32), nullable=False, index=True)
    source_record_id = Column(String(256), nullable=False)
    source_dataset_version = Column(String(128))
    source_uri = Column(Text, nullable=False)
    source_status = Column(String(32), nullable=False)
    source_provider = Column(String(128))
    source_model_version = Column(String(128))
    source_evidence_sha256 = Column(String(64))
    source_snapshot_json = Column(Text, nullable=False, default="{}")
    source_image_sha256 = Column(String(64))
    state = Column(String(16), nullable=False, default="ACTIVE", index=True)
    added_by = Column(String(256), nullable=False)
    added_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    removed_by = Column(String(256))
    removed_at = Column(DateTime(timezone=True))


class DetectorNegativePoolEvent(Base):
    """Append-only audit event for add, remove, and re-add operations."""

    __tablename__ = "det_fish_negative_pool_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pool_entry_id = Column(
        Integer,
        ForeignKey("det_fish_negative_pool_entries.id"),
        nullable=False,
        index=True,
    )
    image_asset_id = Column(Integer, ForeignKey("image_assets.id"), nullable=False, index=True)
    action = Column(String(16), nullable=False, index=True)
    actor = Column(String(256), nullable=False)
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    before_state = Column(String(16))
    after_state = Column(String(16), nullable=False)
    source_snapshot_json = Column(Text, nullable=False, default="{}")


class DatasetVersion(Base):
    __tablename__ = "datasets"

    dataset_version = Column(String(128), primary_key=True)
    parent_version = Column(String(128), ForeignKey("datasets.dataset_version"))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    manifest_uri = Column(Text, nullable=False)
    class_map_uri = Column(Text)
    train_count = Column(Integer, nullable=False, default=0)
    val_count = Column(Integer, nullable=False, default=0)
    test_count = Column(Integer, nullable=False, default=0)
    species_count = Column(Integer, nullable=False, default=0)
    gold_version = Column(String(128))
    git_commit = Column(String(128), nullable=False)
    selection_mode = Column(String(64), nullable=False, default="ALL_APPROVED")
    source_cutoff_at = Column(DateTime(timezone=True))
    status = Column(String(64), nullable=False)
    pipeline_type = Column(String(64), nullable=False, default="WHOLE_IMAGE_V1")
    # Additive JSON envelope for pipeline-specific Freeze metadata.  Existing
    # whole-image snapshots leave this null; crop snapshots record the accepted
    # bbox source, input type and preprocessing contract here as well as in GCS.
    metadata_json = Column(Text)


class FeedbackEvent(Base):
    """Online inference feedback that feeds back into the data factory."""

    __tablename__ = "feedback_events"
    __table_args__ = (UniqueConstraint("source_event_id", name="uq_feedback_source_event"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_event_id = Column(String(256), nullable=False, index=True)
    source = Column(String(64), nullable=False, default="app")
    image_gcs_uri = Column(Text)
    model_version = Column(String(128), index=True)
    predicted_species = Column(String(128), index=True)
    confidence = Column(Float)
    feedback_type = Column(String(64), nullable=False, index=True)
    corrected_species = Column(String(128), index=True)
    user_note = Column(Text)
    pipeline_status = Column(String(64), nullable=False, default="NEW", index=True)
    # A feedback batch exists in incoming/ before it is promoted/synced into batches,
    # so this reference intentionally is not a database FK.
    materialized_batch_id = Column(String(128), index=True)
    materialized_image_id = Column(String(256))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class AcceptedPoolSyncRequest(Base):
    """Durable, lightweight signal for downstream Accepted Pool materialisation.

    Review persistence owns the transaction that creates this row.  The worker
    claims it later and performs the expensive source scan/GCS work outside the
    review HTTP request.
    """

    __tablename__ = "accepted_pool_sync_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    status = Column(String(32), nullable=False, default="PENDING", index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    claimed_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    attempts = Column(Integer, nullable=False, default=0)
    last_error = Column(Text)


class InferenceAsset(Base):
    """Immutable App inference asset awaiting the existing human review gate."""

    __tablename__ = "inference_assets"

    image_id = Column(String(256), primary_key=True)
    source = Column(String(64), nullable=False, default="android_detector")
    source_batch = Column(String(128), index=True)
    status = Column(String(32), nullable=False, default="RECEIVED", index=True)
    record_gcs_uri = Column(Text, nullable=False)
    image_gcs_uri = Column(Text, nullable=False)
    crop_gcs_uri = Column(Text)
    record_sha256 = Column(String(64), nullable=False)
    image_sha256 = Column(String(64), nullable=False)
    crop_sha256 = Column(String(64))
    detector_version = Column(String(128), index=True)
    classifier_version = Column(String(128), index=True)
    accepted_bbox_json = Column(Text)
    accepted_species = Column(String(128), index=True)
    reviewed_by = Column(String(256))
    reviewed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class TrainingRun(Base):
    __tablename__ = "training_runs"

    run_id = Column(String(128), primary_key=True)
    dataset_version = Column(String(128), ForeignKey("datasets.dataset_version"), nullable=False, index=True)
    git_commit = Column(String(128), nullable=False)
    model_family = Column(String(128), nullable=False)
    params_json = Column(Text, nullable=False)
    seed = Column(Integer)
    started_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    finished_at = Column(DateTime(timezone=True))
    status = Column(String(64), nullable=False)
    artifact_uri = Column(Text)
    metrics_uri = Column(Text)
    pipeline_type = Column(String(64), nullable=False, default="WHOLE_IMAGE_V1")
    detector_version = Column(String(128))
    crop_version = Column(String(128))
    classifier_version = Column(String(128))


class ModelVersion(Base):
    __tablename__ = "models"

    model_version = Column(String(128), primary_key=True)
    run_id = Column(String(128), ForeignKey("training_runs.run_id"), nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    artifact_uri = Column(Text, nullable=False)
    metrics_uri = Column(Text)
    status = Column(String(64), nullable=False)
    notes = Column(Text)
    pipeline_type = Column(String(64), nullable=False, default="WHOLE_IMAGE_V1")
    detector_version = Column(String(128))
    crop_version = Column(String(128))
    classifier_version = Column(String(128))
    dataset_version = Column(String(128))
    is_production = Column(Boolean, nullable=False, default=False, index=True)
    published_at = Column(DateTime(timezone=True))


class ModelPublishJob(Base):
    """Durable, idempotent promotion of one trained classifier to Android."""

    __tablename__ = "model_publish_jobs"

    publish_job_id = Column(String(128), primary_key=True)
    run_id = Column(String(128), ForeignKey("training_runs.run_id"), nullable=False, index=True)
    model_version = Column(String(128), ForeignKey("models.model_version"), nullable=False, index=True)
    source_artifact_uri = Column(Text, nullable=False)
    model_prefix = Column(Text, nullable=False)
    target_artifact_uri = Column(Text)
    published_filename = Column(String(256), nullable=False, default="fish_classifier_v0_2.tflite")
    status = Column(String(32), nullable=False, default="NOT_PUBLISHED", index=True)
    stage = Column(String(64))
    # A nullable unique value is the database-backed global production publish lock.
    # Active jobs hold "production"; terminal jobs clear it.
    active_lock = Column(String(32), unique=True)
    callback_token_sha256 = Column(String(64), nullable=False)
    workflow_run_id = Column(String(128))
    workflow_run_url = Column(Text)
    github_release_url = Column(Text)
    sha256 = Column(String(64))
    error_code = Column(String(64))
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    published_at = Column(DateTime(timezone=True))


class Evaluation(Base):
    __tablename__ = "evaluations"

    evaluation_id = Column(String(128), primary_key=True)
    model_version = Column(String(128), ForeignKey("models.model_version"), nullable=False)
    gold_version = Column(String(128))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    metrics_uri = Column(Text, nullable=False)
    confusion_matrix_uri = Column(Text)
    errors_uri = Column(Text)


class ErrorCase(Base):
    __tablename__ = "error_pool"

    error_id = Column(String(128), primary_key=True)
    evaluation_id = Column(String(128), ForeignKey("evaluations.evaluation_id"), nullable=False)
    image_id = Column(String(256), nullable=False)
    truth_species = Column(String(128))
    predicted_species = Column(String(128))
    confidence = Column(Float)
    hard_pair_type = Column(String(128))
    scene = Column(String(64))
    status = Column(String(64), nullable=False, default="OPEN")
    source_uri = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
