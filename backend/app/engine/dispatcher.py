
import logging
from typing import TYPE_CHECKING

from pydantic import ValidationError

from app.database import save_event
from app.models.event import Event
from app.modules.registry import ModuleRegistry

if TYPE_CHECKING:
    from app.engine.executor import Executor


class EventDispatcher:
    def __init__(self, registry: ModuleRegistry, executor: "Executor"):
        self.registry = registry
        self.executor = executor

    async def publish(self, event: Event) -> None:
        """Persist an event and dispatch it to subscribed modules.

        Inputs:
            event: Event to publish

        Returns:
            None
        """
        save_event(event)
        await self.dispatch(event)

    async def dispatch(self, event: Event) -> None:
        """Schedule jobs for modules subscribed to an event.

        Inputs:
            event: Persisted event to dispatch

        Returns:
            None
        """
        for module in self.registry.subscribers(event.event_type):
            try:
                module.input_schema.model_validate(event.payload)
                module.config_schema.model_validate({})

                await self.executor.start(module.name, {}, event.payload)

            except ValidationError as exc:
                logging.warning(
                    "Skipping module %s for event %s: incompatible input or configuration: %s",
                    module.name,
                    event.event_id,
                    exc
                )
            except Exception:
                logging.exception(
                    "Failed to dispatch event %s to module %s",
                    event.event_id,
                    module.name
                )
