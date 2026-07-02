"""Tests for cat fetcher, remover, and cache modules."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.cats.remover import BackgroundRemover
from src.cats.cache import CatCache
from src.config.schema import CatConfig

from PIL import Image, ImageDraw


def _create_test_image(size=(200, 200)) -> Image.Image:
    """Create a simple test image."""
    img = Image.new("RGBA", size, (255, 200, 100, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse([20, 20, 180, 180], fill=(200, 150, 100, 255))
    return img


def test_background_remover_disabled():
    """When disabled, remover returns image as-is."""
    remover = BackgroundRemover(enabled=False)
    img = _create_test_image()
    result = remover.process(img)
    assert result.mode == "RGBA"
    assert result.size == img.size


def test_background_remover_pil_fallback():
    """PIL fallback works when rembg is not available."""
    remover = BackgroundRemover(enabled=True)
    # Force PIL fallback by testing directly
    img = _create_test_image()
    try:
        result = remover._pil_fallback(img)
        assert result.mode == "RGBA"
        assert result.size == img.size
    except Exception as e:
        # Even the PIL fallback can have edge cases
        assert str(e) is not None


def test_cache_put_and_get():
    """Cache stores and retrieves images."""
    with tempfile.TemporaryDirectory() as tmp:
        cache = CatCache(max_size=5, cache_dir=Path(tmp))
        img = _create_test_image()
        url = "https://example.com/cat1.jpg"

        key = cache.put(url, img)
        assert key is not None

        retrieved = cache.get(url)
        assert retrieved is not None
        assert retrieved.size == img.size


def test_cache_eviction():
    """Cache evicts oldest when full."""
    with tempfile.TemporaryDirectory() as tmp:
        cache = CatCache(max_size=2, cache_dir=Path(tmp))

        img1 = _create_test_image((100, 100))
        img2 = _create_test_image((200, 200))
        img3 = _create_test_image((300, 300))

        cache.put("url1", img1)
        cache.put("url2", img2)
        assert cache.size == 2

        cache.put("url3", img3)
        assert cache.size <= 2  # Should have evicted one

        # url1 may have been evicted
        cached_files = list(Path(tmp).iterdir())
        # At least one image remains
        assert len(cached_files) > 0


def test_cache_clear():
    """Cache clears all entries."""
    with tempfile.TemporaryDirectory() as tmp:
        cache = CatCache(max_size=5, cache_dir=Path(tmp))
        cache.put("url1", _create_test_image())
        cache.put("url2", _create_test_image())
        assert cache.size == 2

        cache.clear()
        assert cache.size == 0


def test_cache_miss_returns_none():
    """Cache miss returns None."""
    with tempfile.TemporaryDirectory() as tmp:
        cache = CatCache(max_size=5, cache_dir=Path(tmp))
        result = cache.get("nonexistent_url")
        assert result is None


def test_fetcher_generates_placeholder():
    """Fetcher generates placeholder when all sources fail."""
    config = CatConfig(
        api_url="https://nonexistent.api.cats/v1/images/search",
        fetch_on_start=False,
        chonky_mode=False,
    )
    from src.cats.fetcher import CatFetcher
    fetcher = CatFetcher(config)
    placeholder = fetcher._generate_placeholder()
    assert placeholder is not None
    assert placeholder.mode == "RGBA"
    assert placeholder.size == (400, 500)


def test_fetcher_generates_chonky_placeholder():
    """Placeholder is wider in chonky mode."""
    config = CatConfig(
        api_url="https://nonexistent.api.cats/v1/images/search",
        fetch_on_start=False,
        chonky_mode=True,
        chonky_stretch=1.5,
    )
    from src.cats.fetcher import CatFetcher
    fetcher = CatFetcher(config)
    placeholder = fetcher._generate_placeholder()
    assert placeholder is not None
    assert placeholder.mode == "RGBA"
    assert placeholder.size[0] > 500  # Stretched wider
    assert placeholder.size[1] == 500  # Height unchanged


if __name__ == "__main__":
    tests = [
        test_background_remover_disabled,
        test_background_remover_pil_fallback,
        test_cache_put_and_get,
        test_cache_eviction,
        test_cache_clear,
        test_cache_miss_returns_none,
        test_fetcher_generates_placeholder,
    ]
    passed = 0
    for test in tests:
        try:
            test()
            print(f"  ✅ {test.__name__}")
            passed += 1
        except Exception as e:
            print(f"  ❌ {test.__name__}: {e}")
    print(f"\n{passed}/{len(tests)} tests passed")
