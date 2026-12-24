import os
from pathlib import Path
from dataclasses import dataclass

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    model_name: str = os.getenv("MODEL_NAME", "gpt-4o-mini")
    search_provider: str = os.getenv("SEARCH_PROVIDER", "corpus")
    search_api_key: str = os.getenv("SEARCH_API_KEY", "")
    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{PROJECT_ROOT / 'outputs' / 'research_agent.db'}",
    )
    corpus_dir: Path = Path(os.getenv("CORPUS_DIR", str(PROJECT_ROOT / "corpus")))
    outputs_dir: Path = Path(os.getenv("OUTPUTS_DIR", str(PROJECT_ROOT / "outputs")))
    traces_dir: Path = Path(os.getenv("TRACES_DIR", str(PROJECT_ROOT / "traces")))
    schema_file: Path = Path(
        os.getenv("SCHEMA_FILE", str(PROJECT_ROOT / "database" / "migrations" / "001_init.sql"))
    )
    fetch_min_gap: float = float(os.getenv("FETCH_MIN_GAP_SECONDS", "1.5"))
    fetch_timeout: int = int(os.getenv("FETCH_TIMEOUT_SECONDS", "10"))
    source_drop_threshold: float = float(os.getenv("SOURCE_DROP_THRESHOLD", "0.45"))
    default_resolution_rule: str = os.getenv("DEFAULT_RESOLUTION_RULE", "report_both")
    user_agent: str = "ResearchAgentAssessment/1.0"


settings = Settings()
settings.outputs_dir.mkdir(parents=True, exist_ok=True)
settings.traces_dir.mkdir(parents=True, exist_ok=True)
