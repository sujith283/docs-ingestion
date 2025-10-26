from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    # Pinecone
    PINECONE_API_KEY: str
    PINECONE_INDEX: str = "docs-rag"
    PINECONE_CLOUD: str = "aws"
    PINECONE_REGION: str = "us-east-1"

    # Embeddings
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIM: int = 384

    # Crawl
    HTTP_MAX_CONCURRENCY: int = 8
    HTTP_RATE_LIMIT_PER_HOST: int = 3
    USER_AGENT: str = "docs-ingestor/1.0 (+https://example.com)"

    # Segmenting
    CHUNK_SIZE_TOKENS: int = 1024
    CHUNK_OVERLAP_RATIO: float = 0.12

    class Config:
        env_file = ".env"

settings = Settings()
