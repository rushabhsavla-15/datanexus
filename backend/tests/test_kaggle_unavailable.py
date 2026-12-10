import httpx

from app.core.exceptions import FatalConnectorError, TransientConnectorError
from app.curation.connectors.kaggle_connector import KaggleConnector, KaggleDatasetUnavailable


def test_kaggle_404_is_a_per_dataset_skip():
    request = httpx.Request("GET", "https://www.kaggle.com/api/v1/datasets/view/owner/dataset")
    error = httpx.HTTPStatusError("Not accessible", request=request, response=httpx.Response(404))
    classified = KaggleConnector._classify_error(error, "owner/dataset")
    assert isinstance(classified, KaggleDatasetUnavailable)
    assert "Skipping this dataset for this run" in str(classified)


def test_kaggle_http_status_takes_precedence_over_unrelated_error_text():
    request = httpx.Request("GET", "https://www.kaggle.com/api/v1/datasets/view/owner/dataset")
    error = httpx.HTTPStatusError("Upstream: artifact not found", request=request, response=httpx.Response(503))
    assert isinstance(KaggleConnector._classify_error(error, "owner/dataset"), TransientConnectorError)


def test_kaggle_permission_error_is_not_classified_as_unavailable():
    classified = KaggleConnector._classify_error(RuntimeError("403 Client Error"), "owner/dataset")
    assert isinstance(classified, FatalConnectorError)
    assert not isinstance(classified, KaggleDatasetUnavailable)
