import pytest

from app.settings import Settings

RESOURCE = "https://dead-stock-doctor.openai.azure.com/"


@pytest.mark.parametrize("endpoint", [
    "https://dead-stock-doctor.openai.azure.com/openai/v1",   # the portal's v1 form: 404 on every call before
    "https://dead-stock-doctor.openai.azure.com/openai/v1/",
    "https://dead-stock-doctor.openai.azure.com",
    " https://dead-stock-doctor.openai.azure.com/ ",
])
def test_endpoint_is_reduced_to_the_resource_url(endpoint):
    assert Settings(azure_openai_endpoint=endpoint).azure_openai_endpoint == RESOURCE


def test_empty_endpoint_stays_empty():
    assert Settings(azure_openai_endpoint="").azure_openai_endpoint == ""
