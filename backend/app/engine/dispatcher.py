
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
        """Schedule jobs for modules subscribed to an event type.

        Inputs:
            event: Persisted event to dispatch

        Returns:
            None
        """
        subscribers = self.registry.subscribers(event.event_type)

        logging.info(
            "Dispatching event %s (%s): %s subscribers",
            event.event_id,
            event.event_type,
            len(subscribers)
        )

        for module in subscribers:
            logging.info("Dispatching to module: %s", module.name)

            try:
                module.input_schema.model_validate(event.payload)
                module.config_schema.model_validate({})

                job = await self.executor.start(module.name, {}, event.payload)

                logging.info("Created downstream job: %s", job.job_id)

            except ValidationError as exc:
                logging.warning("Module %s rejected event: %s", module.name, exc)
            except Exception:
                logging.exception("Failed to dispatch event to %s", module.name)
