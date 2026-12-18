from src.clients.document_extractor import (
    DocumentExtractionError,
    DocumentExtractor,
)
from src.pkg.s3 import S3Client


class DocumentService:
    def __init__(
        self,
        s3_client: S3Client,
        document_extractor: DocumentExtractor,
    ) -> None:
        self.s3_client = s3_client
        self.document_extractor = document_extractor

    def extract_document(
        self,
        storage_key: str,
        filename: str,
        bucket: str,
    ) -> str:
        if not storage_key:
            raise ValueError("Document storage key is required")

        file_content = self.s3_client.download_file(
            bucket=bucket,
            key=storage_key,
        )

        return self.document_extractor.extract(
            filename=filename,
            content=file_content,
        )
