"""Conduit blob storage — the BlobStore port + GcsStore adapter (GCS archive,
foundation §10). One APP-scope storage.Client; every sync call wrapped in
asyncio.to_thread; uploads/downloads stream from/to disk (never in memory)."""
