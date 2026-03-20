from sticker_downloader.ads import AdManager
import json


def test_ad_manager(tmp_path):
    ad_file = tmp_path / "ad.json"

    # Write fake ads
    ads_data = {
        "max_shown": 2,
        "ads": [
            {"title": "Ad 1", "url": "http://ad1.com", "probability": 1.0},
            {"title": "Ad 2", "url": "http://ad2.com", "probability": 0.0},
            {"title": "Ad 3", "url": "http://ad3.com", "probability": 1.0},
        ],
    }
    ad_file.write_text(json.dumps(ads_data))

    mgr = AdManager(ad_file)
    ads = mgr.get_ads()

    assert len(ads) == 2  # bounded by max_shown
    titles = [a["title"] for a in ads]
    assert "Ad 2" not in titles  # 0.0 probability
    assert "Ad 1" in titles or "Ad 3" in titles
