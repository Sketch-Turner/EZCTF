import importlib
import inspect
import pkgutil

from app.modules.base import Module


class ModuleRegistry:
    def __init__(self):
        self._modules: dict[str, Module] = {}

    def register(self, module: Module) -> None:
        """Register a module.

        Inputs:
            module: Module instance

        Returns:
            None
        """
        if module.name in self._modules:
            raise ValueError(f"Module already registered: {module.name}")

        self._modules[module.name] = module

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
                    self.register(candidate())

    def get(self, name: str) -> Module:
        """Get a registered module.

        Inputs:
            name: Module name

        Returns:
            Module: Registered module
        """
        if name not in self._modules:
            raise KeyError(f"Unknown module: {name}")

        return self._modules[name]

    def list(self) -> list[dict]:
        """List registered modules and their schemas.

        Returns:
            list[dict]: Module metadata
        """
        return [
            {
                "name": module.name,
                "description": module.description,
                "version": module.version,
                "event_subscriptions": module.event_subscriptions,
                "config_schema": module.config_schema.model_json_schema(),
                "input_schema": module.input_schema.model_json_schema(),
                "output_schema": module.output_schema.model_json_schema()
            }
            for module in self._modules.values()
        ]

    def subscribers(self, event_type: str) -> list[Module]:
        """Find modules subscribed to an event type.

        Inputs:
            event_type: Event type identifier

        Returns:
            list[Module]: Subscribed modules
        """
        return [
            module for module in self._modules.values()
            if event_type in module.event_subscriptions
        ]


registry = ModuleRegistry()
registry.discover()