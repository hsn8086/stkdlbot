import json
import logging
import random
from pathlib import Path
from typing import TypedDict

logger = logging.getLogger(__name__)


class AdConfig(TypedDict):
    title: str
    url: str
    probability: float


class AdsData(TypedDict):
    max_shown: int
    ads: list[AdConfig]


class AdManager:
    def __init__(self, ad_file_path: str = "ad.json") -> None:
        self.ad_file_path = Path(ad_file_path)
        self._cache: AdsData | None = None
        self._last_mtime: float = 0.0

    def _load_ads(self) -> AdsData:
        if not self.ad_file_path.exists():
            return {"max_shown": 0, "ads": []}

        current_mtime = self.ad_file_path.stat().st_mtime
        if self._cache is not None and current_mtime == self._last_mtime:
            return self._cache

        try:
            with open(self.ad_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self._cache = data
                self._last_mtime = current_mtime
                return data
        except Exception as e:
            logger.error("Failed to load ads from %s: %s", self.ad_file_path, e)
            return {"max_shown": 0, "ads": []}

    def get_ads(self) -> list[AdConfig]:
        """Get a list of ads based on their probability and max_shown limits."""
        data = self._load_ads()
        max_shown = data.get("max_shown", 1)
        available_ads = data.get("ads", [])

        if not available_ads or max_shown <= 0:
            return []

        # Shuffle ads to avoid always checking the same ads first
        random.shuffle(available_ads)

        selected_ads: list[AdConfig] = []
        for ad in available_ads:
            prob = ad.get("probability", 1.0)
            if random.random() < prob:
                selected_ads.append(ad)
                if len(selected_ads) >= max_shown:
                    break

        return selected_ads
