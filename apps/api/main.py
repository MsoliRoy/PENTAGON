from pentagon.api.app import create_app
from pentagon.core.logging import configure_logging

configure_logging(service="pentagon-api", disable_uvicorn_access=True)
app = create_app()
