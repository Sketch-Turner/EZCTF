from typing import TYPE_CHECKING

from pydantic import ValidationError

from app.database import save_event, save_log, get_workflow, create_event_dispatch, update_event_dispatch
from app.models.event import Event
from app.modules.registry import ModuleRegistry

if TYPE_CHECKING:
    from app.engine.executor import Executor


class EventDispatcher:
    def __init__(self, registry: ModuleRegistry, executor: "Executor"):
        self.registry = registry
        self.executor = executor

    async def publish(self, event: Event) -> None:
        """Qualify, persist, and dispatch a published event.

        Inputs:
            event: Event published by a module.

        Returns:
            None
        """
        prefix = f"{event.source_module}."

        if not event.event_type.startswith(prefix):
            event = event.model_copy(update={
                "event_type": f"{prefix}{event.event_type}"
            })

        save_event(event)
        await self.dispatch(event)

    def _matches_subscription(self, subscription: str, event_type: str) -> bool:
        """Check whether a subscription matches an event type.

        Inputs:
            subscription: Selected event subscription
            event_type: Fully qualified published event type

        Returns:
            bool: Whether the subscription matches
        """
        subscription_parts = subscription.split(".")
        event_parts = event_type.split(".")

        if len(subscription_parts) != len(event_parts):
            return False

        return (
            subscription_parts[0] == "*" or subscription_parts[0] == event_parts[0]
        ) and subscription_parts[1:] == event_parts[1:]

    async def dispatch(self, event: Event) -> None:
        """Schedule jobs for modules subscribed to an event type.

        Inputs:
            event: Persisted event to dispatch

        Returns:
            None
        """
        if not event.workflow_id:
            return

        workflow = get_workflow(event.workflow_id)
        print(f"Dispatching {event.event_type} from {event.source_module}")

        if not workflow or workflow.status != "running":
            return

        next_depth = event.event_depth + 1

        if next_depth > workflow.max_event_depth:
            return

        subscribers = []

        for item in workflow.modules:
            if not item.enabled:
                continue

            module = self.registry.create(item.module_identifier, item.subscriptions)
            print(f"Checking {module.identifier}: {module.subscriptions}")

            if any(self._matches_subscription(subscription, event.event_type) for subscription in module.subscriptions):
                print(f"Matched {module.identifier}")
                subscribers.append((module, item.config))

        for module, config in subscribers:
            if not create_event_dispatch(event.event_id, module.identifier):
                continue

            try:
                module.input_schema.model_validate(event.payload)
                module.config_schema.model_validate(config)

                job = await self.executor.start(
                    module.identifier,
                    config,
                    event.payload,
                    workflow_id=event.workflow_id,
                    event_depth=next_depth,
                    event_id=event.event_id,
                    resource_type=event.resource_type,
                    resource_key=event.resource_key,
                    subscriptions=module.subscriptions
                )
                print(f"Created job for {module.identifier}: {job.job_id if job else None}")

                if job:
                    save_log(job.job_id, f"Event received: {event.event_type} ({event.event_id})")

            except (ValidationError, ValueError) as exc:
                update_event_dispatch(event.event_id, module.identifier, "failed", error=str(exc))
                print(f"Module {module.name} rejected event: {exc}")

            except Exception as exc:
                update_event_dispatch(event.event_id, module.identifier, "failed", error=str(exc))
                print(f"Failed to dispatch event to {module.name}: {exc}")