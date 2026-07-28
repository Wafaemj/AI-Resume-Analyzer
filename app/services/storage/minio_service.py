import os
import io
from minio import Minio
from minio.error import S3Error

# ── Configuration from environment ──────────────────────────────────────────
MINIO_ENDPOINT  = os.getenv("MINIO_ENDPOINT",   "minio:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "admin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "admin123")
MINIO_BUCKET    = os.getenv("MINIO_BUCKET",     "cvs")

# ── Singleton client (one connection reused across requests) ─────────────────
_client: Minio | None = None


def get_client() -> Minio:
    """Return the shared Minio client, creating it on first call."""
    global _client
    if _client is None:
        import urllib3
        # Configure a short timeout of 2 seconds to fail fast if MinIO is down
        http_client = urllib3.PoolManager(
            timeout=urllib3.Timeout(connect=2.0, read=2.0),
            retries=False
        )
        _client = Minio(
            MINIO_ENDPOINT,
            access_key=MINIO_ACCESS_KEY,
            secret_key=MINIO_SECRET_KEY,
            secure=False,  # plain HTTP inside Docker network
            http_client=http_client,
        )
    return _client


def ensure_bucket_exists() -> None:
    """
    Create the CV bucket if it does not already exist.
    Called once at application startup.
    """
    client = get_client()
    try:
        if not client.bucket_exists(MINIO_BUCKET):
            client.make_bucket(MINIO_BUCKET)
    except S3Error as exc:
        raise RuntimeError(
            f"MinIO: could not ensure bucket '{MINIO_BUCKET}' exists — {exc}"
        ) from exc


def _sanitize(name: str, max_len: int = 40) -> str:
    """
    Remove special characters from a name to make it safe for use
    as a MinIO folder name.
    e.g. 'Wafae Majdoub' -> 'Wafae_Majdoub'
         'jean-paul@email.com' -> 'jean-paul_email.com'
    """
    import re
    # Replace spaces and special chars (except letters, digits, dash, dot) with _
    safe = re.sub(r"[^\w\-.]", "_", name.strip())
    # Collapse multiple underscores
    safe = re.sub(r"_+", "_", safe)
    # Trim and limit length
    return safe.strip("_")[:max_len]


def upload_cv(
    file_bytes: bytes,
    job_id: str,
    candidate_id: str,
    filename: str,
    sender_name: str = "",
    sender_email: str = "",
    received_at: str = "",
    source: str = "",
) -> str:
    """
    Upload a CV file to MinIO and return its storage key.

    Clé standardisée (toutes sources) :
        {job_id}/{candidate_id}/{filename}

    Préfixe spécial LinkedIn :
        linkedin/{job_id}/{candidate_id}/{filename}
    """
    client = get_client()

    # ── 1. Normaliser le job_id ──────────────────────────────────────────────
    clean_job_id = _sanitize(job_id) if job_id and job_id.strip() else "default"

    # ── 2. Construire la clé de stockage standardisée ────────────────────────
    #    Format : {job_id}/{uuid}/{filename}  (spec section 4.4)
    #    LinkedIn garde un préfixe dédié pour faciliter la gestion des droits.
    if source == "linkedin":
        storage_key = f"linkedin/{clean_job_id}/{candidate_id}/{filename}"
    else:
        storage_key = f"{clean_job_id}/{candidate_id}/{filename}"

    # ── 3. Upload vers MinIO ─────────────────────────────────────────────────
    data = io.BytesIO(file_bytes)
    length = len(file_bytes)

    try:
        client.put_object(
            bucket_name=MINIO_BUCKET,
            object_name=storage_key,
            data=data,
            length=length,
        )
    except S3Error as exc:
        raise RuntimeError(
            f"MinIO: upload failed for key '{storage_key}' — {exc}"
        ) from exc

    return storage_key


def download_cv(storage_key: str) -> bytes:
    """
    Télécharger un CV depuis MinIO à partir de sa clé de stockage.
    Retourne les octets bruts du fichier.
    """
    client = get_client()
    try:
        response = client.get_object(MINIO_BUCKET, storage_key)
        return response.read()
    except S3Error as exc:
        raise RuntimeError(
            f"MinIO: download failed for key '{storage_key}' — {exc}"
        ) from exc
