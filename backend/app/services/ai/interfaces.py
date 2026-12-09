from abc import ABC, abstractmethod
from typing import Any


class ImageAnalyzer(ABC):
    @abstractmethod
    def analyze_image(
        self,
        file_path: str,
        crop: str,
        growth_stage: str,
        case_id: int | None = None,
        field_id: Any | None = None,
        farmer_description: str | None = None,
        db: Any | None = None,
        **kwargs: Any,
    ) -> Any:
        """
        Analyzes field imagery and returns visual observations with confidence scores.
        """


class Recommender(ABC):
    @abstractmethod
    def generate_recommendations(
        self,
        crop: str,
        growth_stage: str,
        observations: list[dict[str, Any]],
        soil_data: dict[str, Any],
        weather_data: dict[str, Any],
        case_id: int | None = None,
        farmer_description: str | None = None,
        farmer_language: str | None = "en",
        field_profile: dict[str, Any] | None = None,
        retriever: Any | None = None,
        db: Any | None = None,
        sensor_summary: dict[str, Any] | None = None,
        interpretation: list[dict[str, Any]] | None = None,
        sensor_facts: str | None = None,
        **kwargs: Any,
    ) -> Any:
        """
        Generates candidate agronomic recommendations ranked with confidence and citations.
        """


class Retriever(ABC):
    @abstractmethod
    def retrieve_guidance(self, query: str, top_k: int = 4, **kwargs: Any) -> list[dict[str, Any]]:
        """
        Retrieves grounded agronomic extension documents.
        """


class Translator(ABC):
    @abstractmethod
    def translate(self, text: str, target_lang: str = "en", **kwargs: Any) -> str:
        """
        Translates guidance text to target language (e.g. 'hi', 'kn').
        """


class TTS(ABC):
    @abstractmethod
    def synthesize_speech(self, text: str, lang: str = "en", **kwargs: Any) -> str:
        """
        Synthesizes plain-language report audio, returning an audio stream URL.
        """

    def generate_audio_url(self, text: str, lang: str = "en", **kwargs: Any) -> str:
        """
        Alias for synthesize_speech for backwards compatibility.
        """
        return self.synthesize_speech(text, lang=lang, **kwargs)
