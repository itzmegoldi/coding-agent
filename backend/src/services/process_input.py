import asyncio
import hashlib
from src.pkg.logging import get_logger
from pathlib import Path
from typing import BinaryIO

from fastapi import UploadFile

from src.dto.process_input import (
    ProcessInputResponseDTO,
    ProcessInputStatus,
)
from src.models.process_input import ProcessInputModel
from src.pkg.s3 import S3Client
from src.repositories.process import ProcessRepository
from src.repositories.process_input import ProcessInputRepository

logger = get_logger(__name__)


class ProcessInputNotFoundError(Exception):
    pass


class ProcessNotFoundError(Exception):
    pass


class InvalidProcessInputError(Exception):
    pass


class ProcessInputService:

    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

    ALLOWED_CONTENT_TYPES = {
        ".pdf": {"application/pdf"},
        ".txt": {"text/plain"},
        ".md": {"text/markdown", "text/plain"},
        ".docx": {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        },
    }

    def __init__(
        self,
        process_repository: ProcessRepository,
        process_input_repository: ProcessInputRepository,
        s3_client: S3Client,
    ):
        self.process_repository = process_repository
        self.process_input_repository = process_input_repository
        self.s3_client = s3_client

    async def _validate_process(self, process_id: str) -> None:
        process = await self.process_repository.get_by_id(process_id)

        if process is None:
            raise ProcessNotFoundError(f"Process '{process_id}' not found")

    async def create_prompt(
        self,
        process_id: str,
        content: str,
    ) -> ProcessInputResponseDTO:

        await self._validate_process(process_id)

        if not content.strip():
            raise InvalidProcessInputError("Prompt content cannot be empty")

        process_input = await self.process_input_repository.create(
            process_id=process_id,
            input_type="prompt",
            content=content.strip(),
            status=ProcessInputStatus.READY.value,
        )

        return ProcessInputResponseDTO.model_validate(process_input)

    def _validate_file_type(self, filename: str, content_type: str) -> None:
        extension = Path(filename).suffix.lower()

        allowed_types = self.ALLOWED_CONTENT_TYPES.get(extension)

        if not allowed_types or content_type not in allowed_types:
            raise InvalidProcessInputError("Unsupported file type")

    def _calculate_checksum(
        self,
        file_obj: BinaryIO,
    ) -> tuple[int, str]:

        file_obj.seek(0)

        checksum = hashlib.sha256()
        file_size = 0

        while True:
            chunk = file_obj.read(1024 * 1024)

            if not chunk:
                break

            file_size += len(chunk)

            if file_size > self.MAX_FILE_SIZE:
                raise InvalidProcessInputError("File size exceeds the 10 MB limit")

            checksum.update(chunk)

        file_obj.seek(0)

        if file_size == 0:
            raise InvalidProcessInputError("Uploaded file is empty")

        return file_size, checksum.hexdigest()

    async def upload_document(
        self,
        process_id: str,
        file: UploadFile,
    ) -> ProcessInputResponseDTO:

        await self._validate_process(process_id)

        if not file.filename:
            raise InvalidProcessInputError("Filename is required")

        content_type = file.content_type or ""
        filename = Path(file.filename).name

        self._validate_file_type(filename, content_type)

        file_size, checksum = await asyncio.to_thread(
            self._calculate_checksum,
            file.file,
        )

        process_input = await self.process_input_repository.create(
            process_id=process_id,
            input_type="document",
            filename=filename,
            content_type=content_type,
            file_size=file_size,
            checksum=checksum,
            status=ProcessInputStatus.PENDING.value,
        )

        storage_key = f"processes/{process_id}/inputs/{process_input.id}"

        upload_completed = False

        try:
            await asyncio.to_thread(file.file.seek, 0)
            await asyncio.to_thread(
                self.s3_client.upload_fileobj,
                file.file,
                self.s3_client.requirement_bucket,
                storage_key,
                content_type,
                {"process-input-id": process_input.id},  # type: ignore
            )

            upload_completed = True

            # Persist the S3 key after successful upload.
            # This is kept separate from the upload operation.
            process_input = await self._save_storage_key(
                process_id=process_id,
                input_id=process_input.id,  # type: ignore
                storage_key=storage_key,
            )

            if process_input is None:
                raise ProcessInputNotFoundError("Unable to save S3 storage key")

            updated_input = await self.process_input_repository.update_status(
                process_id=process_id,
                input_id=process_input.id,  # type: ignore
                status=ProcessInputStatus.READY.value,
            )

            if updated_input is None:
                raise ProcessInputNotFoundError("Unable to update uploaded input")

            return ProcessInputResponseDTO.model_validate(updated_input)

        except Exception:
            if upload_completed:
                try:
                    await asyncio.to_thread(
                        self.s3_client.delete_object,
                        self.s3_client.requirement_bucket,
                        storage_key,
                    )
                except Exception:
                    logger.exception(
                        "Failed to clean up S3 object for input %s",
                        process_input.id,
                    )

            try:
                await self.process_input_repository.update_status(
                    process_id=process_id,
                    input_id=process_input.id,  # type: ignore
                    status=ProcessInputStatus.FAILED.value,
                )
            except Exception:
                logger.exception(
                    "Failed to mark process input %s as failed",
                    process_input.id,
                )

            raise

    async def _save_storage_key(
        self,
        process_id: str,
        input_id: str,
        storage_key: str,
    ) -> ProcessInputModel:

        return await self.process_input_repository.update_storage_key(
            process_id=process_id,
            input_id=input_id,
            storage_key=storage_key,
        )

    async def list_inputs(
        self,
        process_id: str,
    ) -> list[ProcessInputResponseDTO]:

        await self._validate_process(process_id)

        inputs = await self.process_input_repository.list_by_process(
            process_id=process_id,
        )

        return [ProcessInputResponseDTO.model_validate(item) for item in inputs]

    async def get_input(
        self,
        process_id: str,
        input_id: str,
    ) -> ProcessInputResponseDTO:

        await self._validate_process(process_id)

        process_input = await self.process_input_repository.get_by_id(
            process_id=process_id,
            input_id=input_id,
        )

        if process_input is None:
            raise ProcessInputNotFoundError(f"Process input '{input_id}' not found")

        return ProcessInputResponseDTO.model_validate(process_input)
