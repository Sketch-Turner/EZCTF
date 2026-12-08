from abc import ABC, abstractmethod
from pydantic import BaseModel
from app.engine.context import JobContext


class Module(ABC):
    name: str
    identifier: str
    description: str
    version: str
    event_subscriptions: list[str] = []
    event_publications: list[str] = []
    current_subscriptions: list[str] = []
    config_schema: type[BaseModel]
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]

    def __init__(self, subscriptions: list[str] | None = None):
        """Initialize and validate module subscriptions.

        Inputs:
            subscriptions: Fully qualified event subscriptions

        Returns:
            None
        """
        self.subscriptions = []

        for subscription in subscriptions or []:
            parts = subscription.split(".")

            if len(parts) < 3 or any(not part for part in parts):
                raise ValueError(f"Invalid subscription: {subscription}")

            publisher, *event_parts = parts
            event_type = ".".join(event_parts)

            if publisher != "*" and not publisher.replace("_", "").isalnum():
                raise ValueError(f"Invalid subscription publisher: {publisher}")

            if event_type not in self.event_subscriptions:
                raise ValueError(f"Unsupported subscription: {subscription}")

            if subscription in self.subscriptions:
                raise ValueError(f"Duplicate subscription: {subscription}")

            self.subscriptions.append(subscription)

    @abstractmethod
    async def execute(self, context: JobContext, config: BaseModel, inputs: BaseModel) -> BaseModel:
        """Execute the module.

        Inputs:
            context: JobContext
            config: Module configuration
            inputs: Module input data

        Returns:
            BaseModel: Structured module output
        """