from app.core.config import Settings, settings
from app.services.llm.base import ProviderChain
from app.services.llm.openai_compat import OpenAICompatProvider

# name -> (base URL, key setting, model setting)
PRESETS: dict[str, tuple[str, str, str]] = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "KAI_OPENROUTER_MODEL"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai",
               "GEMINI_API_KEY", "KAI_GEMINI_MODEL"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "KAI_GROQ_MODEL"),
}


def build_chain(cfg: Settings = settings) -> ProviderChain:
    """The providers named in KAI_PROVIDERS that have a key, in that order."""
    providers = []
    for name in cfg.kai_provider_names:
        preset = PRESETS.get(name)
        if preset is None:
            continue
        base_url, key_attr, model_attr = preset
        key = getattr(cfg, key_attr)
        if not key:
            continue
        providers.append(OpenAICompatProvider(
            name=name, base_url=base_url, api_key=key, model=getattr(cfg, model_attr)))
    return ProviderChain(providers)
