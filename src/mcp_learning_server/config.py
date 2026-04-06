from pathlib import Path

from pydantic_settings import BaseSettings


class ServerConfig(BaseSettings):
    """Server configuration loaded from environment or .env file.

    All keys are prefixed with MCP_ in the environment. The LRS fields are
    optional — xAPI tools gracefully degrade when no LRS is configured.
    """

    lrs_endpoint: str = ""
    lrs_username: str = ""
    lrs_password: str = ""
    scorm_storage_path: str = "./scorm_packages"
    course_db_path: str = "./data/courses.db"
    server_host: str = "0.0.0.0"
    server_port: int = 8080
    transport: str = "stdio"

    model_config = {
        "env_file": ".env",
        "env_prefix": "MCP_",
    }

    @property
    def lrs_configured(self) -> bool:
        return bool(self.lrs_endpoint)

    @property
    def lrs_auth(self) -> tuple[str, str] | None:
        if self.lrs_username and self.lrs_password:
            return (self.lrs_username, self.lrs_password)
        return None

    @property
    def db_path(self) -> Path:
        p = Path(self.course_db_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


_config: ServerConfig | None = None


def get_config() -> ServerConfig:
    global _config
    if _config is None:
        _config = ServerConfig()
    return _config
