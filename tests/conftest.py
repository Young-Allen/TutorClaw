def pytest_addoption(parser):
    parser.addini(
        "asyncio_default_fixture_loop_scope",
        "Compatibility shim for environments without pytest-asyncio.",
        default="function",
    )
