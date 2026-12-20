import logging
import os
import secrets
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Request

from .schemas import Brief, RunResult, validate_evidence
from .store import RunStore

logger = logging.getLogger('launch_studio')


@dataclass(frozen=True)
class Settings:
    api_key: str
    mode: str = 'demo'
    model: str = ''
    db_path: str = 'data/runs.sqlite3'

    def validate(self):
        if len(self.api_key) < 24:
            raise ValueError('APP_API_KEY must contain at least 24 characters')
        if self.mode not in ('demo', 'live'):
            raise ValueError('APP_MODE must be demo or live')
        if self.mode == 'live' and (not self.model.startswith('openai/') or not os.getenv('OPENAI_API_KEY')):
            raise ValueError('Live mode requires an openai/ model and OPENAI_API_KEY')

    @classmethod
    def from_env(cls):
        return cls(api_key=os.getenv('APP_API_KEY', ''), mode=os.getenv('APP_MODE', 'demo'),
                   model=os.getenv('LLM_MODEL', ''), db_path=os.getenv('DATABASE_PATH', 'data/runs.sqlite3'))


class BodyLimit:
    """Bound JSON request bytes before the application parses or validates them."""

    def __init__(self, app, limit=65536):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            body.extend(message.get('body', b''))
            if len(body) > self.limit:
                await send({'type': 'http.response.start', 'status': 413,
                            'headers': [(b'content-type', b'application/json')]})
                await send({'type': 'http.response.body', 'body': b'{"detail":"Request body too large"}'})
                return
            if not message.get('more_body', False):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()

        await self.app(scope, replay, send)


def create_app(settings=None, runner=None):
    gate = threading.BoundedSemaphore(1)

    @asynccontextmanager
    async def lifespan(app):
        config = settings or Settings.from_env()
        config.validate()
        app.state.settings = config
        app.state.store = RunStore(config.db_path)
        if runner is None:
            from .crew import run_crew
            app.state.runner = run_crew
        else:
            app.state.runner = runner
        yield

    app = FastAPI(title='CrewAI Launch Studio', version='1.0.0', lifespan=lifespan)
    app.add_middleware(BodyLimit)

    def authenticate(request: Request, x_api_key: str = Header(default='')):
        if not secrets.compare_digest(x_api_key.encode(), request.app.state.settings.api_key.encode()):
            raise HTTPException(401, 'Invalid API key')

    @app.get('/health/live')
    def live():
        return {'status': 'alive'}

    @app.get('/health/ready')
    def ready(request: Request):
        return {'status': 'ready', 'mode': request.app.state.settings.mode}

    @app.post('/plans', response_model=RunResult, dependencies=[Depends(authenticate)])
    def generate(brief: Brief, request: Request):
        if not gate.acquire(blocking=False):
            raise HTTPException(503, 'Crew is busy; retry later', headers={'Retry-After': '10'})
        start = time.monotonic()
        run_id = str(uuid4())
        try:
            state = request.app.state
            plan = state.runner(brief, mode=state.settings.mode, model=state.settings.model)
            validate_evidence(plan, brief)
            result = RunResult(run_id=run_id, mode=state.settings.mode,
                               elapsed_ms=int((time.monotonic() - start) * 1000), plan=plan)
            state.store.put(result)
            logger.info('run_id=%s mode=%s status=success elapsed_ms=%s',
                        run_id, state.settings.mode, result.elapsed_ms)
            return result
        except Exception:
            # Do not leak provider messages, prompts, or secrets in responses/logs.
            logger.error('run_id=%s status=failed', run_id)
            raise HTTPException(502, 'Plan generation failed; retry or contact the operator') from None
        finally:
            gate.release()

    @app.get('/runs/{run_id}', response_model=RunResult, dependencies=[Depends(authenticate)])
    def get_run(run_id: UUID, request: Request):
        result = request.app.state.store.get(str(run_id))
        if result is None:
            raise HTTPException(404, 'Run not found')
        return result

    return app


app = create_app()
