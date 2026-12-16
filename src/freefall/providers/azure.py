"""Azure OpenAI through the configured gateway using stateless v1 Responses."""

from urllib.parse import urlsplit

from .base import ProviderError
from .openai_responses import OpenAIResponses


class AzureResponses(OpenAIResponses):
    vendor = "azure"

    def headers(self) -> dict[str, str]:
        if not self.api_key:
            raise ProviderError("no Azure gateway subscription key (set GATEWAY_API_KEY)")
        return {"api-key": self.api_key}


def create(model, config):
    url = config.base_url("azure")
    if urlsplit(url).scheme != "https" or "?" in url or "#" in url:
        raise ValueError("Set FREEFALL_AZURE_BASE_URL to the HTTPS gateway v1 URL without query or fragment")
    return AzureResponses(model, api_key=config.api_key("azure"), base_url=url)
