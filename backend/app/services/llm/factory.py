from app.core.config import Settings, settings
from app.services.llm.base import ProviderChain
from app.services.llm.openai_compat import OpenAICompatProvider

# name -> (base URL, key setting, model setting, extra request fields)
# "groq-fast" is a second Groq model on the same key: free quotas are per model, so it keeps
# Kai answering when the first one has used its daily tokens. gpt-oss models "think" first;
# low effort keeps the token bill (and the wait) small.
PRESETS: dict[str, tuple[str, str, str, dict]] = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "KAI_OPENROUTER_MODEL", {}),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai",
               "GEMINI_API_KEY", "KAI_GEMINI_MODEL", {}),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "KAI_GROQ_MODEL",
             {"reasoning_effort": "low"}),
    "groq-fast": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "KAI_GROQ_FAST_MODEL",
                  {"reasoning_effort": "low"}),
}


def build_chain(cfg: Settings = settings) -> ProviderChain:
    """The providers named in KAI_PROVIDERS that have a key, in that order."""
    providers = []
    for name in cfg.kai_provider_names:
        preset = PRESETS.get(name)
        if preset is None:
            continue
        base_url, key_attr, model_attr, extra = preset
        key = getattr(cfg, key_attr)
        if not key:
            continue
        providers.append(OpenAICompatProvider(
            name=name, base_url=base_url, api_key=key, model=getattr(cfg, model_attr),
            extra=extra))
    return ProviderChain(providers)
