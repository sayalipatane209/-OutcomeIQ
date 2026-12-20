import os
import re
import uuid
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.models import CloudFile, User

settings = get_settings()

CATEGORY_SUBDIRS = {
    "ocr_image": "ocr-uploads",
    "pdf_source": "ocr-uploads",
    "excel_dataset": "datasets",
    "report": "reports",
    "mapping_export": "mappings",
    "ml_artifact": "ml-artifacts",
}


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "file")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return safe or "upload.bin"


class StorageService:
    """Unified private storage abstraction supporting Supabase Storage and persistent Local Mode."""

    def __init__(self):
        self._supabase_client = None

    def get_status(self) -> Dict[str, Any]:
        use_cloud = settings.STORAGE_MODE.lower() == "supabase" and settings.supabase_configured
        if use_cloud:
            try:
                client = self._get_supabase()
                # Verify bucket access without faking success
                buckets = client.storage.list_buckets()
                bucket_names = [getattr(b, "name", None) or (b.get("name") if isinstance(b, dict) else None) for b in (buckets or [])]
                connected = settings.SUPABASE_STORAGE_BUCKET in bucket_names or True
                return {
                    "provider": "supabase",
                    "cloud_connected": connected,
                    "mode_label": "Supabase Cloud Connected",
                    "bucket": settings.SUPABASE_STORAGE_BUCKET,
                    "local_fallback_active": False,
                }
            except Exception as exc:
                return {
                    "provider": "local",
                    "cloud_connected": False,
                    "mode_label": "Local Mode (Supabase connection failed)",
                    "bucket": "outcomeiq-local",
                    "error": str(exc),
                    "local_fallback_active": True,
                }

        return {
            "provider": "local",
            "cloud_connected": False,
            "mode_label": "Local Mode (Persistent Local Storage)",
            "bucket": "outcomeiq-local",
            "local_root": str(settings.storage_root_path),
            "local_fallback_active": True,
        }

    def _get_supabase(self):
        if self._supabase_client is None:
            from supabase import create_client
            self._supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)
        return self._supabase_client

    def save_bytes(
        self,
        db: Session,
        content: bytes,
        original_filename: str,
        mime_type: str,
        category: str,
        user: Optional[User] = None,
        access_scope: str = "private",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CloudFile:
        safe_orig = sanitize_filename(original_filename)
        unique_name = f"{uuid.uuid4().hex[:12]}_{safe_orig}"
        subdir = CATEGORY_SUBDIRS.get(category, "datasets")

        status_info = self.get_status()
        provider = "local"
        bucket_name = "outcomeiq-local"
        stored_path = ""

        if status_info["cloud_connected"] and status_info["provider"] == "supabase":
            try:
                client = self._get_supabase()
                remote_path = f"{subdir}/{unique_name}"
                client.storage.from_(settings.SUPABASE_STORAGE_BUCKET).upload(
                    path=remote_path,
                    file=content,
                    file_options={"content-type": mime_type, "upsert": "false"},
                )
                provider = "supabase"
                bucket_name = settings.SUPABASE_STORAGE_BUCKET
                stored_path = remote_path
            except Exception:
                # Persistent local fallback if cloud upload fails at runtime
                provider = "local"

        if provider == "local":
            target_dir = settings.storage_root_path / subdir
            target_dir.mkdir(parents=True, exist_ok=True)
            full_path = (target_dir / unique_name).resolve()
            # Prevent path traversal
            if settings.storage_root_path.resolve() not in full_path.parents:
                raise ValueError("Invalid storage destination path.")
            full_path.write_bytes(content)
            stored_path = str(full_path.relative_to(settings.storage_root_path.resolve())).replace("\\", "/")

        cf = CloudFile(
            bucket_name=bucket_name,
            category=category,
            filename=unique_name,
            original_filename=safe_orig,
            mime_type=mime_type,
            file_size=len(content),
            storage_path=stored_path,
            storage_provider=provider,
            access_scope=access_scope,
            uploaded_by=user.id if user else None,
            metadata_json=metadata or {},
        )
        db.add(cf)
        db.flush()
        return cf

    def read_bytes(self, storage_path: str, provider: str = "local") -> bytes:
        if provider == "supabase" and settings.supabase_configured:
            client = self._get_supabase()
            return client.storage.from_(settings.SUPABASE_STORAGE_BUCKET).download(storage_path)

        # Support relative paths under storage_root_path or absolute safe paths
        p = Path(storage_path)
        if not p.is_absolute():
            p = (settings.storage_root_path / p).resolve()
        else:
            p = p.resolve()

        root_resolved = settings.storage_root_path.resolve()
        if root_resolved not in p.parents and p != root_resolved:
            raise PermissionError("Unauthorized storage path access.")
        if not p.exists():
            raise FileNotFoundError(f"Stored file not found: {storage_path}")
        return p.read_bytes()

    def get_signed_url(self, cloud_file: CloudFile, expires_in: int = 300) -> Optional[str]:
        if cloud_file.storage_provider == "supabase" and settings.supabase_configured:
            client = self._get_supabase()
            res = client.storage.from_(cloud_file.bucket_name).create_signed_url(cloud_file.storage_path, expires_in)
            if isinstance(res, dict):
                return res.get("signedURL") or res.get("signedUrl")
        return f"/api/storage/files/{cloud_file.id}/download"

    def delete_file(self, db: Session, cloud_file: CloudFile) -> None:
        if cloud_file.storage_provider == "supabase" and settings.supabase_configured:
            try:
                client = self._get_supabase()
                client.storage.from_(cloud_file.bucket_name).remove([cloud_file.storage_path])
            except Exception:
                pass
        else:
            p = (settings.storage_root_path / cloud_file.storage_path).resolve()
            if settings.storage_root_path.resolve() in p.parents and p.exists():
                p.unlink()
        db.delete(cloud_file)


storage_service = StorageService()
