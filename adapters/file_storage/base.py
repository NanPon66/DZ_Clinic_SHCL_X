from abc import ABC, abstractmethod


class FileStorageAdapter(ABC):
    @abstractmethod
    async def ensure_bucket(self) -> None:
        pass

    @abstractmethod
    async def upload_file(self, key: str, data: bytes, content_type: str) -> str:
        pass

    @abstractmethod
    async def download_file(self, key: str) -> bytes:
        pass

    @abstractmethod
    async def delete_file(self, key: str) -> None:
        pass
