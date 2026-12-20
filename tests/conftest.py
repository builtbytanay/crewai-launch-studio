import os
from pathlib import Path

import pytest

os.environ['OTEL_SDK_DISABLED'] = 'true'
os.environ['CREWAI_TELEMETRY_ENABLED'] = 'false'
os.environ['CREWAI_TRACING_ENABLED'] = 'false'


@pytest.fixture
def brief_data():
    import json
    return json.loads((Path(__file__).parents[1] / 'examples/brief.json').read_text())
