from typing import TYPE_CHECKING

from pydantic import ValidationError

from app.database import save_event, save_log, get_workflow, create_event_dispatch, update_event_dispatch
from app.models.event import Event
from app.modules.registry import ModuleRegistry
from app.models.resource import WorkflowResource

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
        if event.workflow_id:
            workflow = get_workflow(event.workflow_id)

            if not workflow or workflow.status != "running":
                return

            next_depth = event.event_depth + 1

            if next_depth > workflow.max_event_depth:
                return

            subscribers = [
                (self.registry.get(item.module_name), item.config)
                for item in workflow.modules
                if item.enabled
                and event.event_type in self.registry.get(item.module_name).event_subscriptions
            ]
        else:
            subscribers = [
                (module, {})
                for module in self.registry.subscribers(event.event_type)
            ]

        for module, config in subscribers:
            if not create_event_dispatch(event.event_id, module.name):
                continue

            try:
                module.input_schema.model_validate(event.payload)
                module.config_schema.model_validate(config)

                job = await self.executor.start(
                    module.name,
                    config,
                    event.payload,
                    workflow_id=event.workflow_id,
                    event_depth=next_depth,
                    event_id=event.event_id,
                    resource_type=event.resource_type,
                    resource_key=event.resource_key
                )

                if job:
                    save_log(job.job_id, f"Event received: {event.event_type} ({event.event_id})")

            except ValidationError as exc:
                update_event_dispatch(
                    event.event_id,
                    module.name,
                    "failed",
                    error=str(exc)
                )
                print(f"Module {module.name} rejected event: {exc}")

            except Exception as exc:
                update_event_dispatch(
                    event.event_id,
                    module.name,
                    "failed",
                    error=str(exc)
                )
                print(f"Failed to dispatch event to {module.name}: {exc}")
