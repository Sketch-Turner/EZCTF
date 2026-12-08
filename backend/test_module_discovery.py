from types import ModuleType
from unittest.mock import patch

from pydantic import BaseModel

import app.modules.registry as registry_module
from app.modules.base import Module
from app.modules.registry import ModuleRegistry


class EmptySchema(BaseModel):
    pass


async def execute(self, context, config, inputs):
    return EmptySchema()


def make_module(module_name: str, class_name: str, name: str, identifier: str, version: str = "1.0.0") -> type:
    return type(class_name, (Module,), {
        "__module__": module_name,
        "name": name,
        "identifier": identifier,
        "description": "Test module",
        "version": version,
        "event_subscriptions": [],
        "event_publications": [],
        "config_schema": EmptySchema,
        "input_schema": EmptySchema,
        "output_schema": EmptySchema,
        "execute": execute
    })


def make_package(modules: dict[str, ModuleType]):
    package_name = "test_modules"
    package = ModuleType(package_name)
    package.__path__ = []

    def import_module(name: str):
        if name == package_name:
            return package
        if name in modules:
            return modules[name]
        raise ImportError(f"Cannot import {name}")

    return package_name, import_module


def test_discovers_modules():
    module_name = "test_modules.example"
    imported = ModuleType(module_name)
    imported.Example = make_module(module_name, "Example", "Example", "example")

    package_name, import_module = make_package({module_name: imported})
    registry = ModuleRegistry()

    with patch.object(registry_module.importlib, "import_module", side_effect=import_module):
        with patch.object(registry_module.pkgutil, "walk_packages", return_value=[(None, module_name, False)]):
            registry.discover(package_name)

    assert registry.get("example").version == "1.0.0"
    print("Module discovery test passed")


def test_duplicate_module_names():
    modules = {}

    for module_name in ("test_modules.first", "test_modules.second"):
        imported = ModuleType(module_name)
        imported.Example = make_module(module_name, "Example", "Duplicate", "duplicate")
        modules[module_name] = imported

    package_name, import_module = make_package(modules)
    registry = ModuleRegistry()
    discovered = [(None, name, False) for name in modules]

    try:
        with patch.object(registry_module.importlib, "import_module", side_effect=import_module):
            with patch.object(registry_module.pkgutil, "walk_packages", return_value=discovered):
                registry.discover(package_name)
    except ValueError as error:
        assert "Module already registered: duplicate" in str(error)
    else:
        raise AssertionError("Duplicate module names were not rejected")

    print("Duplicate module name test passed")


def test_invalid_module():
    module_name = "test_modules.invalid"
    imported = ModuleType(module_name)

    invalid = make_module(module_name, "Invalid", "Invalid", "invalid")
    invalid.version = ""
    imported.Invalid = invalid

    package_name, import_module = make_package({module_name: imported})
    registry = ModuleRegistry()

    try:
        with patch.object(registry_module.importlib, "import_module", side_effect=import_module):
            with patch.object(registry_module.pkgutil, "walk_packages", return_value=[(None, module_name, False)]):
                registry.discover(package_name)
    except ValueError as error:
        assert "version" in str(error)
    else:
        raise AssertionError("Invalid module was not rejected")

    print("Invalid module test passed")


def test_import_failure():
    module_name = "test_modules.broken"
    package_name, import_module = make_package({})

    registry = ModuleRegistry()

    try:
        with patch.object(registry_module.importlib, "import_module", side_effect=import_module):
            with patch.object(registry_module.pkgutil, "walk_packages", return_value=[(None, module_name, False)]):
                registry.discover(package_name)
    except ImportError as error:
        assert module_name in str(error)
    else:
        raise AssertionError("Module import failure was not propagated")

    print("Module import failure test passed")


def test_global_registry():
    from app.modules.registry import registry

    assert registry.get("ping").identifier == "ping"
    assert registry.list()

    print("Global registry test passed")


def main():
    test_discovers_modules()
    test_duplicate_module_names()
    test_invalid_module()
    test_import_failure()
    test_global_registry()

    print("\nAll module discovery tests passed")


if __name__ == "__main__":
    main()
