import re

from app.core.config import Settings, settings
from app.services.llm.base import ProviderChain
from app.services.llm.openai_compat import OpenAICompatProvider

# name -> (base URL, key setting, model setting, extra request fields)
# "groq-fast" is a second Groq model on the same key: free quotas are per model, so it keeps
# Kai answering when the first one has used its daily tokens. gpt-oss models "think" first;
# low effort keeps the token bill (and the wait) small.
# A base URL may name another setting in braces (Cloudflare's URL holds the account id); the
# provider is skipped while that setting is empty. DeepSeek is the only paid provider here.
PRESETS: dict[str, tuple[str, str, str, dict]] = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "KAI_OPENROUTER_MODEL", {}),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai",
               "GEMINI_API_KEY", "KAI_GEMINI_MODEL", {}),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "KAI_GROQ_MODEL",
             {"reasoning_effort": "low"}),
    "groq-fast": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "KAI_GROQ_FAST_MODEL",
                  {"reasoning_effort": "low"}),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY", "KAI_CEREBRAS_MODEL",
                 {"reasoning_effort": "low"}),
    "cloudflare": ("https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/v1",
                   "CLOUDFLARE_API_TOKEN", "KAI_CLOUDFLARE_MODEL", {}),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY", "KAI_MISTRAL_MODEL", {}),
    "cohere": ("https://api.cohere.ai/compatibility/v1", "COHERE_API_KEY", "KAI_COHERE_MODEL", {}),
    "deepseek": ("https://api.deepseek.com", "DEEPSEEK_API_KEY", "KAI_DEEPSEEK_MODEL", {}),
}


# Providers whose API wants the "id" fields in tool results as strings.
STRING_IDS = {"cohere"}


def _base_url(template: str, cfg: Settings) -> str | None:
    """Fill `{SETTING}` placeholders from settings; None when one of them is empty."""
    names = re.findall(r"{([A-Z_]+)}", template)
    values = {n: getattr(cfg, n, None) for n in names}
    if not all(values.values()):
        return None
    return template.format(**values)


def build_chain(cfg: Settings = settings) -> ProviderChain:
    """The providers named in KAI_PROVIDERS that have a key, in that order."""
    providers = []
    for name in cfg.kai_provider_names:
        preset = PRESETS.get(name)
        if preset is None:
            continue
        base_url, key_attr, model_attr, extra = preset
        key = getattr(cfg, key_attr)
        url = _base_url(base_url, cfg)
        if not key or not url:
            continue
        providers.append(OpenAICompatProvider(
            name=name, base_url=url, api_key=key, model=getattr(cfg, model_attr),
            extra=extra, string_ids=name in STRING_IDS))
    return ProviderChain(providers)
