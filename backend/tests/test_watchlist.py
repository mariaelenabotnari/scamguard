from app.dtos.watchlist_dto import normalize_telegram_handle


def test_telegram_handle_normalization_and_validation() -> None:
    assert normalize_telegram_handle("@moldova_news_md") == "@moldova_news_md"
    assert normalize_telegram_handle("https://t.me/chisinau_alert_24/") == "@chisinau_alert_24"
    assert normalize_telegram_handle("t.me/balti_monitor") == "@balti_monitor"
    assert normalize_telegram_handle("bad") is None
    assert normalize_telegram_handle("https://example.com/channel") is None
