
import importlib
import inspect
import pkgutil
import re

from pydantic import BaseModel

from app.modules.base import Module


class ModuleRegistry:
    def __init__(self):
        self._modules: dict[str, type[Module]] = {}

    def register(self, module_class: type[Module]) -> None:
        """Register a module class.

        Inputs:
            module_class: Module implementation class

        Returns:
            None
        """
        self._validate(module_class)

        identifier = module_class.identifier
        if identifier in self._modules:
            raise ValueError(f"Module already registered: {identifier}")

        self._modules[identifier] = module_class

    def discover(self, package_name: str = "app.modules") -> None:
        """Discover and register concrete Module subclasses.

        Inputs:
            package_name: Package to search recursively

        Returns:
            None
        """
        package = importlib.import_module(package_name)

        for _, module_name, _ in pkgutil.walk_packages(package.__path__, package.__name__ + "."):
            imported = importlib.import_module(module_name)

            for _, candidate in inspect.getmembers(imported, inspect.isclass):
                if (
                    candidate is not Module
                    and issubclass(candidate, Module)
                    and candidate.__module__ == imported.__name__
                    and not inspect.isabstract(candidate)
                ):
                    self.register(candidate)

    def _validate(self, module_class: type[Module]) -> None:
        """Validate a module implementation.

        Inputs:
            module_class: Module implementation class

        Returns:
            None
        """
        for attribute in ("name", "identifier", "description", "version"):
            value = getattr(module_class, attribute, None)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Invalid module {module_class.__name__}: missing or invalid {attribute}")

        if not re.fullmatch(r"[a-z][a-z0-9_]*", module_class.identifier):
            raise ValueError(f"Invalid module identifier: {module_class.identifier}")

        for attribute in ("config_schema", "input_schema", "output_schema"):
            schema = getattr(module_class, attribute, None)
            if not isinstance(schema, type) or not issubclass(schema, BaseModel):
                raise ValueError(f"Invalid module {module_class.name}: {attribute} must be a Pydantic model")

        for attribute in ("event_subscriptions", "event_publications"):
            events = getattr(module_class, attribute, None)
            if not isinstance(events, list) or not all(isinstance(event, str) and event.strip() for event in events):
                raise ValueError(f"Invalid module {module_class.name}: {attribute} must be a list of strings")

        for event in module_class.event_publications:
            if not event.startswith(f"{module_class.identifier}."):
                raise ValueError(f"Invalid published event for {module_class.name}: {event}")

    def get(self, identifier: str) -> type[Module]:
        """Get a registered module class.

        Inputs:
            identifier: Module identifier

        Returns:
            type[Module]: Registered module class
        """
        if identifier not in self._modules:
            raise KeyError(f"Unknown module: {identifier}")

        return self._modules[identifier]

    def create(self, identifier: str, subscriptions: list[str] | None = None) -> Module:
        """Create a configured module instance.

        Inputs:
            identifier: Module identifier
            subscriptions: Selected event subscriptions

        Returns:
            Module: Configured module instance
        """
        return self.get(identifier)(subscriptions=subscriptions)

    def list(self) -> list[dict]:
        """List registered modules and their schemas.

        Inputs:
            None

        Returns:
            list[dict]: Module metadata
        """
        return [
            {
                "name": module.name,
                "identifier": module.identifier,
                "description": module.description,
                "version": module.version,
                "event_subscriptions": module.event_subscriptions,
                "event_publications": module.event_publications,
                "config_schema": module.config_schema.model_json_schema(),
                "input_schema": module.input_schema.model_json_schema(),
                "output_schema": module.output_schema.model_json_schema()
            }
            for module in self._modules.values()
        ]


registry = ModuleRegistry()
registry.discover()