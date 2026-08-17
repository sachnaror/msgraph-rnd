import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    azure_tenant_id: str
    azure_client_id: str
    azure_client_secret: str
    graph_mailbox: str
    graph_webhook_url: str
    graph_client_state: str
    attachment_directory: Path
    event_log_path: Path

    @classmethod
    def from_environment(cls) -> "Settings":
        required_names = (
            "AZURE_TENANT_ID",
            "AZURE_CLIENT_ID",
            "AZURE_CLIENT_SECRET",
            "GRAPH_MAILBOX",
            "GRAPH_WEBHOOK_URL",
            "GRAPH_CLIENT_STATE",
        )
        missing_names = [name for name in required_names if not os.getenv(name)]
        if missing_names:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing_names)}")

        return cls(
            azure_tenant_id=os.environ["AZURE_TENANT_ID"],
            azure_client_id=os.environ["AZURE_CLIENT_ID"],
            azure_client_secret=os.environ["AZURE_CLIENT_SECRET"],
            graph_mailbox=os.environ["GRAPH_MAILBOX"],
            graph_webhook_url=os.environ["GRAPH_WEBHOOK_URL"],
            graph_client_state=os.environ["GRAPH_CLIENT_STATE"],
            attachment_directory=PROJECT_ROOT / "tmp" / "attachments",
            event_log_path=PROJECT_ROOT / "logs" / "graph-events.jsonl",
        )


settings = Settings.from_environment()
