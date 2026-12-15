from app.core.config import Settings


def test_default_cors_includes_next_dev_origins():
    origins = Settings().cors_origin_list
    assert "http://localhost:3000" in origins
    assert "http://127.0.0.1:3000" in origins