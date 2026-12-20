from typing import Any, Dict, Optional
import httpx
from fastapi import HTTPException, status
from app.core.config import get_settings

settings = get_settings()


class RAnalyticsClient:
    """HTTP client communicating with the mandatory R Plumber analytics and ML service."""

    def __init__(self, base_url: Optional[str] = None, timeout: Optional[int] = None):
        self.base_url = (base_url or settings.R_ENGINE_URL).rstrip("/")
        self.timeout = timeout or settings.R_ENGINE_TIMEOUT_SECONDS

    def _request(self, method: str, path: str, json_payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                if method == "GET":
                    resp = client.get(url)
                else:
                    resp = client.post(url, json=json_payload or {})
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"R Analytics Engine unavailable at {self.base_url}: {exc}",
            ) from exc

        if resp.status_code >= 400:
            try:
                err_data = resp.json()
                msg = err_data.get("message") or err_data.get("error") or resp.text
            except Exception:
                msg = resp.text
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST if resp.status_code < 500 else status.HTTP_502_BAD_GATEWAY,
                detail=f"R Engine error ({path}): {msg}",
            )
        return resp.json()

    def health(self) -> Dict[str, Any]:
        return self._request("GET", "/health")

    def recommend_blooms(self, text: str) -> Dict[str, Any]:
        return self._request("POST", "/recommend-blooms", {"text": text})

    def identify_co(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/identify-co", payload)

    def recommend_mapping(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/recommend-mapping", payload)

    def calculate_co_attainment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/calculate-co-attainment", payload)

    def calculate_po_attainment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/calculate-po-attainment", payload)

    def train_ml(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._request("POST", "/ml/train", payload or {})

    def predict_ml(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/ml/predict", payload)

    def get_ml_metrics(self) -> Dict[str, Any]:
        return self._request("GET", "/ml/metrics")


r_client = RAnalyticsClient()
