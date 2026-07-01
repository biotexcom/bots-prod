"""DeepEval G-Eval judge backed by Gemini 3.5 Flash on the SAME Vertex client
(no OpenAI key needed — DeepEval's default judge is OpenAI). Imported LAZILY,
ONLY by the `-m gemini_eval` suite (post-GCP, real Vertex creds). Never touched
by the default fast suite, so its deepeval import never loads at collection."""

from __future__ import annotations

from deepeval.models.base_model import DeepEvalBaseLLM
from google import genai

from libs.core.config import Settings
from libs.llm.gemini.client import build_gemini_client


class GeminiFlashJudge(DeepEvalBaseLLM):  # type: ignore[no-untyped-call]
    """G-Eval judge on gemini-3.5-flash over Vertex ADC. The client is built in
    __init__ BEFORE super().__init__ (the base calls self.load_model()).

    The `type: ignore`s below are unavoidable friction with DeepEval's
    partially-typed base: it declares `load_model(...) -> DeepEvalBaseLLM`, but a
    concrete judge must return its own model handle (a genai.Client here)."""

    def __init__(self, settings: Settings, model: str = "gemini-3.5-flash") -> None:
        self._model = model
        self._client: genai.Client = build_gemini_client(settings)
        super().__init__(model)

    def load_model(self) -> genai.Client:  # type: ignore[override]
        return self._client

    def get_model_name(self) -> str:
        return self._model

    def generate(self, prompt: str, *args: object, **kwargs: object) -> str:
        resp = self._client.models.generate_content(model=self._model, contents=prompt)
        return resp.text or ""

    async def a_generate(self, prompt: str, *args: object, **kwargs: object) -> str:
        resp = await self._client.aio.models.generate_content(
            model=self._model, contents=prompt
        )
        return resp.text or ""
