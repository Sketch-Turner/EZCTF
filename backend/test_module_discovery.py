from app.modules.registry import ModuleRegistry


def test_module_discovery():
    registry = ModuleRegistry()
    registry.discover()

    modules = registry.list()
    names = {module["name"] for module in modules}

    assert "Ping" in names
    assert "io_test" in names
    assert "host_info" in names

    print("Module discovery test passed")
    print(f"Discovered {len(modules)} modules:")
    for name in sorted(names):
        print(f"  - {name}")


if __name__ == "__main__":
    test_module_discovery()