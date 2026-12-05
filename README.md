```
EZCTF/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI application and API routes
│   │   ├── database.py              # SQLite connection and initialization
│   │   │
│   │   ├── engine/
│   │   │   ├── __init__.py
│   │   │   ├── context.py           # Job context passed to modules
│   │   │   ├── scheduler.py         # Task scheduling and concurrency
|   |   |   ├── process.py           # Subprocess management
│   │   │   ├── executor.py          # Module execution
│   │   │   ├── resource_manager.py  # Resource management
│   │   │   └── dispatcher.py        # Event creation and dispatch
│   │   │
│   │   ├── modules/
│   │   │   ├── __init__.py
│   │   │   ├── base.py              # Module interface and job context
│   │   │   ├── registry.py          # Available module registration
│   │   │   └── examples/
│   │   │       ├── __init__.py
│   │   │       ├── io_test.py
│   │   │       └── ping.py
│   │   │
│   │   └── models/
│   │       ├── __init__.py
│   │       ├── task.py              # Task state and metadata
│   │       ├── event.py             # Event data
│   │       ├── resource.py          # Resource data and ownership
│   │       └── workflow.py          # Workflow configuration
│   │
│   ├── requirements.txt
│   └── pyproject.toml
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   │   ├── Workflows.tsx
│   │   │   └── Execution.tsx
│   │   ├── api/
│   │   │   └── client.ts            # Backend API communication
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts
│
├── data/
│   └── .gitkeep                     # SQLite database and job artifacts
│
├── .gitignore
└── README.md
```

# EZCTF Module Development Guide

This document defines the conventions, requirements, and implementation patterns for developing modules for EZCTF.

Every module must integrate with the existing module interface, execution engine, job context, persistence layer, and event system. Following these conventions ensures modules can be executed independently, included in workflows, configured through the API, and connected to other modules through events.

This guide is intended to be the authoritative reference for anyone developing an EZCTF module.

---

# 1. Module Architecture

## 1.1 What is a module?

A module is a self-contained unit of functionality that performs a specific task.

Examples include:

- Ping: Test whether a host is reachable.
- DNS Enumeration: Discover DNS records and subdomains.
- Nmap: Discover open ports and running services.
- HTTP Discovery: Identify accessible web services.
- Directory Enumeration: Discover files and directories on web servers.
- Fingerprinting: Identify technologies and service versions.
- Vulnerability Scanning: Identify potential vulnerabilities.

A module should perform one well-defined responsibility and expose its results through a structured output.

Modules should not directly depend on other modules. Instead, they communicate through the event system.

## 1.2 Module execution lifecycle

The execution engine manages the module lifecycle.

At a high level:

1. A job is created for a registered module.
2. The engine validates the supplied configuration against the module's `config_schema`.
3. The engine validates supplied inputs against the module's `input_schema`.
4. The scheduler queues and executes the job.
5. The engine constructs a `JobContext`.
6. The module's `execute()` method is called.
7. The module performs its work, reporting progress and output through the context.
8. The module returns a result matching its `output_schema`.
9. The engine records the job's final status and output.
10. Any events published by the module are dispatched to subscribed modules.

The engine is responsible for scheduling, persistence, job state, and execution lifecycle management. A module is responsible for performing its task and reporting the results.

## 1.3 Important design principles

All modules should follow these principles:

- **Single responsibility:** A module should have one primary purpose.
- **Structured data:** Inputs, configuration, and outputs must use Pydantic schemas.
- **Independence:** Modules should not directly instantiate or invoke other modules.
- **Event-driven communication:** Publish events when other modules may need to react to discoveries.
- **Execution safety:** Respect cancellation and use the provided process management facilities.
- **Persistence awareness:** Use the job context to report output and progress.
- **Reusability:** A module should work both independently and as part of a workflow.
- **Predictability:** The same input and configuration should produce results with a clearly defined structure.

---

# 2. Required Module Interface

Every module must inherit from the project's `Module` base class.

The base class defines the interface:

```python
class Module(ABC):
    name: str
    description: str
    version: str
    event_subscriptions: list[str] = []

    config_schema: type[BaseModel]
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]

    @abstractmethod
    async def execute(
        self,
        context: JobContext,
        config: BaseModel,
        inputs: BaseModel
    ) -> BaseModel:
        ...
```

Every implementation must provide the required metadata, schemas, and execution method.

## 2.1 Required metadata

### `name`

The module's registered name.

```python
name = "DNS Enumeration"
```

The name is used by the registry and execution engine to identify the module.

**Module names are case-sensitive.** The name supplied when creating a job must match the registered name exactly.

For example, a module registered as `"Ping"` should be referenced as `"Ping"`, not `"ping"`.

Use descriptive names that identify the module's functionality.

### `description`

A short explanation of the module's purpose.

```python
description = "Enumerate DNS records and discover related hostnames."
```

Descriptions should explain what the module does rather than advertise its capabilities.

### `version`

The module's version.

```python
version = "1.0.0"
```

Every module must define a version. Use semantic versioning where practical:

- Major: Breaking changes.
- Minor: Backward-compatible functionality.
- Patch: Backward-compatible fixes.

The version belongs to the module implementation, not an individual job.

---

# 3. Module Schemas

Every module must define three Pydantic schemas:

- `config_schema`
- `input_schema`
- `output_schema`

These schemas are fundamental to how EZCTF validates, configures, executes, and connects modules.

## 3.1 Configuration schema

The configuration schema defines user-configurable module behavior.

```python
config_schema = DNSConfig
```

Configuration describes *how the module should perform its task*.

Examples include:

- Request timeout.
- Number of retries.
- Maximum concurrency.
- Enumeration wordlist.
- Whether to perform recursive enumeration.
- Whether to follow redirects.
- Which record types to query.

Configuration should not contain data that another module is expected to supply.

Example:

```python
from pydantic import BaseModel, Field


class DNSConfig(BaseModel):
    timeout: float = Field(default=3.0, gt=0)
    record_types: list[str] = Field(default_factory=lambda: ["A", "AAAA", "MX", "NS", "TXT"])
    include_subdomains: bool = False
```

Configuration fields should have sensible defaults wherever possible.

Use Pydantic validation to reject invalid configuration before execution begins.

For example:

- Timeouts must be positive.
- Concurrency limits must be at least one.
- Lists should contain supported values.
- Numeric limits should have reasonable bounds.

Avoid putting arbitrary execution state in configuration.

## 3.2 Input schema

The input schema defines the data the module receives when a job starts.

```python
input_schema = DNSInput
```

Inputs describe *what the module should operate on*.

Examples include:

- A hostname to enumerate.
- An IP address to scan.
- A URL to inspect.
- A file path to analyze.
- A list of discovered services to fingerprint.

Example:

```python
class DNSInput(BaseModel):
    domain: str
```

### Configuration versus inputs

This distinction is important.

| Configuration | Inputs |
|---|---|
| How the module behaves | What the module operates on |
| User-configurable settings | Data supplied to the job |
| Timeout | Target hostname |
| Enumeration options | Target domain |
| Retry count | Target URL |
| Wordlist selection | Discovered directory |

Do not put target data in configuration simply because it is convenient.

### Modules that initiate work independently

Some modules do not require upstream data.

For these modules, use an empty input schema:

```python
class EmptyInput(BaseModel):
    pass
```

For example, a module that performs a local system inventory might not require any inputs.

A module with an empty input schema can still receive inputs when manually creating a job, but its schema should only define fields that it actually uses.

### Manual job creation

Manual job creation must continue to support inputs separately from configuration.

A module should not assume that all jobs originate from workflows or upstream events.

## 3.3 Output schema

The output schema defines the structured result returned by the module.

```python
output_schema = DNSOutput
```

Outputs describe *what the module discovered or accomplished*.

Example:

```python
class DNSOutput(BaseModel):
    domain: str
    records: list[dict]
    subdomains: list[str]
    errors: list[str]
```

Prefer structured output over formatted text.

For example, return individual DNS records as structured objects rather than a single string containing the entire command output.

Structured output allows:

- The frontend to display results consistently.
- Other modules to consume discovery data.
- The database to persist useful information.
- The event system to distribute discoveries.
- Future reporting and filtering functionality.

### Output validation

The returned object must conform to the module's `output_schema`.

A module should return an instance of its output model:

```python
return DNSOutput(
    domain=inputs.domain,
    records=records,
    subdomains=subdomains,
    errors=errors
)
```

Do not return arbitrary dictionaries, strings, or unrelated objects in place of the declared output model.

---

# 4. Implementing `execute()`

The `execute()` method contains the module's primary functionality.

Its interface is:

```python
async def execute(
    self,
    context: JobContext,
    config: DNSConfig,
    inputs: DNSInput
) -> DNSOutput:
    ...
```

The execution method is asynchronous and receives three arguments.

| Argument | Purpose |
|---|---|
| `self` | Module instance |
| `context` | Job execution context |
| `config` | Validated module configuration |
| `inputs` | Validated job inputs |

The execution engine handles schema validation before invoking the module.

Use the concrete Pydantic model types in the method signature rather than generic `BaseModel` types.

## 4.1 Keep execution logic inside the module

The module should contain the logic necessary to perform its task.

For larger implementations, separate functionality into private methods or dedicated helper modules.

For example:

```python
class DNSEnumeration(Module):
    ...

    async def execute(self, context: JobContext, config: DNSConfig, inputs: DNSInput) -> DNSOutput:
        ...

    async def _resolve_records(self, domain: str, record_types: list[str], timeout: float):
        ...

    async def _enumerate_subdomains(self, domain: str, config: DNSConfig):
        ...
```

Private methods should support the module's responsibility rather than introduce dependencies on other modules.

Avoid putting module-specific logic in the execution engine.

## 4.2 Do not invoke other modules directly

Modules must not directly instantiate or execute other modules.

Avoid patterns such as:

```python
ping = Ping()
await ping.execute(...)
```

This bypasses the scheduler, job persistence, workflow association, and normal execution lifecycle.

Instead, publish an event when another module should act on newly discovered information.

The event dispatcher handles subscriber selection and job creation.

---

# 5. JobContext

The `JobContext` provides a module with access to the facilities associated with its running job.

Modules should use the context rather than managing job state independently.

The context exposes functionality for:

- Logging.
- Progress reporting.
- Cancellation checks.
- Intermediate output updates.
- Event publishing.
- Subprocess execution through the process manager.

## 5.1 Logging

Use:

```python
context.log("Starting DNS enumeration")
```

Logging associates messages with the current job.

Use logs to report meaningful execution milestones, such as:

- Starting an operation.
- Beginning a scan.
- Discovering a resource.
- Encountering an error.
- Completing a major stage.

Avoid excessive logging inside tight loops.

Do not use `print()` as a replacement for job logging.

## 5.2 Progress reporting

Use the context's progress functionality to report execution progress.

For example, a module processing a known number of targets should report progress as work is completed.

Progress reporting helps the frontend communicate job state to users.

Progress should represent meaningful completed work, not merely elapsed time.

When the total amount of work is unknown, do not invent a total just to populate the progress display.

## 5.3 Cancellation

Modules must cooperate with job cancellation.

Use:

```python
await context.check_cancelled()
```

Place cancellation checks at appropriate points in execution, particularly:

- Before beginning expensive operations.
- Between batches of work.
- Inside long-running loops.
- Between subprocess executions.
- Before publishing results from lengthy operations.

Cancellation is cooperative. A module that never checks for cancellation may continue doing work after a user requests cancellation.

For long-running subprocesses, use the provided process manager so the execution engine can manage termination.

## 5.4 Intermediate output

Use the context's output update functionality when intermediate results should be persisted and made available before the job completes.

For example, a module that processes many hosts can periodically update its accumulated results rather than waiting until every host has been processed.

This is useful for long-running jobs where users need to inspect partial results.

Intermediate output should follow the same structure as the module's declared output wherever practical.

## 5.5 Job identity

The context provides information about the current job, including its job ID.

Use the existing job identity and context facilities rather than generating unrelated job records or attempting to update the database directly from module code.

---

# 6. Subprocess Execution

Modules that integrate external tools should use the shared process manager.

The execution context exposes it through:

```python
context.process
```

The process manager provides a common execution path for external commands and integrates with job execution.

## 6.1 Use the process manager

The established interface is:

```python
result = await context.process.run(
    command,
    timeout=30
)
```

The command is supplied as an argument sequence.

For example:

```python
result = await context.process.run(
    ["ping", "-c", "4", inputs.host],
    timeout=config.timeout
)
```

The returned process result exposes:

- `stdout`
- `stderr`
- `returncode`

Use these fields to interpret the command result and construct structured module output.

## 6.2 Never build shell commands from user input

Do not use shell command strings assembled from target data.

Avoid:

```python
command = f"nmap {inputs.host}"
```

Prefer argument lists:

```python
command = ["nmap", inputs.host]
```

The process manager should execute the command without invoking a shell.

This avoids shell injection risks and makes argument handling predictable.

## 6.3 Timeouts

External commands must have appropriate timeouts.

Do not allow a module to wait indefinitely for an external process.

Timeout values should generally be configurable through `config_schema`, with sensible defaults and validation.

## 6.4 Streaming output

The process manager supports stdout and stderr callbacks.

These can be used when a module needs to process output as it is produced rather than waiting for the process to finish.

For example, streaming output can be used to:

- Parse discoveries incrementally.
- Update job output.
- Report progress.
- Forward meaningful tool messages to the job log.

Do not assume that all command output should be copied directly into job output. Prefer extracting useful structured results.

## 6.5 Do not bypass process management

Avoid creating subprocesses directly with `subprocess.run()` or unmanaged `asyncio.create_subprocess_exec()` calls.

Using the shared process manager keeps process execution integrated with the engine's timeout, output, and cancellation behavior.

---

# 7. Event System

The event system allows modules to communicate without directly depending on one another.

A module publishes an event when it discovers something that may be useful to other modules.

The dispatcher identifies subscribers and creates jobs for them.

## 7.1 Event subscriptions

Modules declare the event types they consume through `event_subscriptions`.

Example:

```python
event_subscriptions = ["host.reachable"]
```

A module may subscribe to multiple event types:

```python
event_subscriptions = [
    "host.reachable",
    "host.discovered"
]
```

The event type is an identifier. Publishers and subscribers must use the same exact string.

Use descriptive, consistent event names.

Examples:

- `host.discovered`
- `host.reachable`
- `service.discovered`
- `http.discovered`
- `dns.record.discovered`
- `vulnerability.discovered`

A module should subscribe only to events it knows how to process.

## 7.2 Publishing events

Use the job context:

```python
await context.publish_event(
    "host.reachable",
    {"address": inputs.host}
)
```

The event includes information about its source job and module, as well as its workflow association and event depth.

The payload should contain the data required by the receiving module's `input_schema`.

Keep event payloads structured and focused.

Do not publish large, unrelated output objects when a smaller discovery payload is sufficient.

## 7.3 Event payloads become subscriber inputs

When the dispatcher processes an event, it validates the event payload against each subscriber's `input_schema`.

For example, a publisher may emit:

```python
await context.publish_event(
    "host.reachable",
    {"address": "192.0.2.10"}
)
```

A subscriber could define:

```python
class HostInfoInput(BaseModel):
    address: str
```

The payload can then be passed to the subscriber as its job inputs.

This is an important contract: **the publisher's event payload must satisfy the input schema of the intended subscriber.**

If a subscriber requires fields that the event does not provide, input validation will fail and the subscriber job will not be created successfully.

When designing a new event, consider the data requirements of its intended subscribers.

## 7.4 Event configuration is separate from event inputs

An event supplies the subscriber's inputs.

It does not replace the subscriber's configuration.

For example:

- Event input: the hostname to inspect.
- Subscriber configuration: timeout, scan options, and concurrency settings.

This preserves the distinction between data being processed and the behavior used to process it.

## 7.5 Resource identity and deduplication

Events may include resource identity:

```python
await context.publish_event(
    "host.reachable",
    {"address": inputs.host},
    resource_type="host",
    resource_key=inputs.host
)
```

`resource_type` and `resource_key` must be supplied together.

They identify the discovered resource for workflow-level deduplication.

Examples:

| Resource type | Resource key |
|---|---|
| `host` | `192.0.2.10` |
| `domain` | `example.com` |
| `service` | `192.0.2.10:443` |
| `url` | `https://example.com/admin` |

Choose stable resource keys that identify the underlying resource rather than the event that discovered it.

Resource identity should be normalized using the project's resource normalization functionality.

Do not implement a separate resource-claiming or deduplication mechanism inside a module.

The execution and persistence layers handle deduplication when creating event-driven jobs.

## 7.6 Event depth

Events carry an `event_depth` value.

When an event triggers another module, the resulting job receives an incremented depth.

The workflow enforces its configured maximum event depth.

This prevents unbounded chains of event-triggered execution.

Modules should not manually modify event depth or implement their own recursion counters. Publish events through the job context and allow the engine to manage depth.

## 7.7 Event-driven design example

Consider a workflow that discovers and inspects hosts:

1. DNS Enumeration discovers an IP address.
2. DNS Enumeration publishes `host.discovered`.
3. A host discovery subscriber receives the address.
4. The subscriber publishes `host.reachable` if the host responds.
5. Host Information subscribes to `host.reachable`.
6. Host Information creates a job to gather information about the host.
7. Other subscribers may react to the same event independently.

Each module remains independent. The workflow's enabled modules and subscriptions determine which operations are triggered.

---

# 8. Workflow Compatibility

Modules should be designed to work in both standalone jobs and workflows.

## 8.1 Standalone execution

A module can be started manually with its registered name, configuration, and inputs.

For example:

```python
job = await executor.start(
    module_name="Ping",
    config={"count": 2, "timeout": 2},
    inputs={"host": "127.0.0.1"}
)
```

The scheduler must be running before jobs can be executed.

The execution engine validates configuration and inputs against the registered module's schemas.

## 8.2 Workflow execution

A workflow specifies which modules are enabled and how they are configured.

A module can participate in a workflow by:

- Being enabled in the workflow.
- Being selected as a workflow entry point, when appropriate.
- Subscribing to events published by other modules.

A workflow entry point initiates work independently.

A subscriber module generally receives its inputs from an event.

## 8.3 Entry points

An entry-point module is one that can initiate work without waiting for another module to publish an event.

Examples include:

- A module that accepts a target domain.
- A module that accepts a list of IP addresses.
- A module that imports a target list.
- A module that performs an initial network discovery operation.

A module that requires an upstream discovery should generally not be configured as an entry point unless it also supports independent execution.

## 8.4 Avoid workflow-specific assumptions

A module should not require a workflow ID to function.

It should operate using its supplied inputs, configuration, and job context.

The engine handles workflow association, event dispatch, concurrency, and resource deduplication.

---

# 9. Error Handling

Modules should handle expected operational failures without unnecessarily failing the entire job.

Examples include:

- DNS lookup failures.
- Connection timeouts.
- Refused connections.
- Missing files.
- Unsupported protocols.
- External tool errors.
- Invalid responses from remote services.

## 9.1 Expected failures

When a failure affects an individual target but the module can continue, record the error and continue processing.

For example, if a DNS enumeration module processes ten domains and one lookup fails, it may still be useful to return the results from the other nine.

Represent partial failures in the output schema.

## 9.2 Unexpected failures

Unexpected failures should generally propagate to the execution engine.

The engine is responsible for recording failed job status and error information.

Do not silently catch every exception.

Avoid:

```python
try:
    ...
except Exception:
    pass
```

This hides errors and makes debugging difficult.

If an exception is caught, it should be handled deliberately, logged when appropriate, and reflected in the module's results.

## 9.3 External process failures

A nonzero process return code is not necessarily an execution-engine failure.

Some tools use nonzero exit codes to indicate that a scan encountered findings or partial errors.

Interpret return codes according to the tool's documented behavior.

Distinguish between:

- A tool that executed successfully and found no results.
- A tool that executed successfully and found results.
- A tool that returned partial results with warnings.
- A tool that failed to execute or complete.

---

# 10. Security Requirements

Modules may interact with remote systems, execute external tools, and process potentially untrusted data.

Every module must follow secure implementation practices.

## 10.1 Validate inputs

Use Pydantic schemas to validate the structure and basic constraints of inputs.

Perform additional validation when the operation requires it.

For example:

- Validate IP addresses using `ipaddress`.
- Normalize and validate URLs.
- Restrict supported protocols.
- Reject invalid port numbers.
- Validate file paths before accessing them.

Schema validation does not replace operation-specific validation.

## 10.2 Avoid command injection

Never construct shell commands using untrusted input.

Pass commands and arguments separately through the process manager.

## 10.3 Handle remote responses safely

Do not assume remote services return valid or trustworthy data.

Validate parsed responses before using them.

Apply reasonable limits to:

- Response sizes.
- Number of discovered resources.
- Processing time.
- Recursion depth.
- Concurrent requests.

## 10.4 Respect authorization

Modules that scan hosts, test credentials, enumerate services, or assess vulnerabilities must operate only against systems the user is authorized to test.

Do not hardcode external targets or credentials into module implementations.

---

# 11. Module Discovery and Registration

EZCTF automatically discovers and registers modules through the global `ModuleRegistry`.

Developers do not need to manually register individual modules or modify the registry whenever a new module is added.

## 11.1 Discovery process

When the global registry is initialized, it recursively searches the `app.modules` package for Python modules.

For each discovered Python module, the registry:

1. Imports the Python module.
2. Inspects classes defined within it.
3. Identifies concrete subclasses of `Module`.
4. Instantiates each discovered module class.
5. Validates its metadata and schemas.
6. Registers the instance using the existing registry.

The base `Module` class, abstract subclasses, and imported subclasses are not registered.

The registry remains responsible for storing module instances and providing access through its existing methods.

## 11.2 Adding a new module

When adding a module:

1. Create its implementation inside `app.modules` or one of its subpackages.
2. Define the required metadata: `name`, `description`, and `version`.
3. Define its `config_schema`, `input_schema`, and `output_schema`.
4. Implement its asynchronous `execute()` method.
5. Define any required event subscriptions.
6. Ensure the module can be imported without errors.
7. Verify that automatic discovery registers it under the expected name.

No manual registration call is required.

## 11.3 Module validation

The registry validates modules when registering them.

Every module must have:

- A nonempty string `name`.
- A nonempty string `description`.
- A nonempty string `version`.
- A Pydantic model for `config_schema`.
- A Pydantic model for `input_schema`.
- A Pydantic model for `output_schema`.
- An `event_subscriptions` list containing strings.

Module names must be unique within the registry.

Registering two modules with the same name raises a `ValueError`.

Invalid implementations also raise a `ValueError`.

## 11.4 Discovery failures

Module discovery does not silently ignore broken modules.

If a module cannot be imported, instantiated, validated, or registered, the error propagates.

This is intentional. A broken module should be corrected rather than silently excluded from the application.

Developers should therefore ensure that all Python files under the discovered package can be imported successfully.

## 11.5 Import-time behavior

Discovery imports Python modules during registry initialization.

Python code at module scope executes during import. Consequently, module files must not perform operational work during import.

Avoid:

- Starting subprocesses.
- Initiating network requests.
- Starting background tasks.
- Modifying the database.
- Performing scans or enumeration.
- Creating external resources.

Module imports should primarily define classes, schemas, constants, and helper functions.

Actual operations belong inside `execute()` or methods called by it.

---

# 12. Recommended Module Structure

A simple module can be implemented in one file.

For example:

```text
app/
└── modules/
    ├── __init__.py
    ├── base.py
    ├── registry.py
    └── examples/
        ├── __init__.py
        ├── ping.py
        ├── io_test.py
        └── host_info.py
```

As a module becomes more complex, supporting functionality can be separated into additional files.

For example:

```text
app/
└── modules/
    └── dns_enumeration/
        ├── __init__.py
        ├── module.py
        ├── schemas.py
        └── resolver.py
```

The `dns_enumeration` directory is a Python package because it contains `__init__.py`.

The discovery mechanism recursively searches packages beneath `app.modules`, so nested module packages are supported.

A module can import its own helper files normally:

```python
from app.modules.dns_enumeration.resolver import resolve_records
```

Helper files do not need to define a `Module` subclass. They are imported as dependencies but are not registered independently.

Do not introduce unnecessary layers for small modules.

---

# 13. Complete Module Template

The following template demonstrates the required module structure.

It is intentionally small. Replace the placeholder implementation with the module's actual functionality.

```python
from pydantic import BaseModel, Field

from app.engine.context import JobContext
from app.modules.base import Module


class ExampleConfig(BaseModel):
    timeout: float = Field(default=5.0, gt=0)


class ExampleInput(BaseModel):
    target: str


class ExampleOutput(BaseModel):
    target: str
    successful: bool
    message: str


class ExampleModule(Module):
    name = "Example"
    description = "Demonstration module."
    version = "1.0.0"

    event_subscriptions = []

    config_schema = ExampleConfig
    input_schema = ExampleInput
    output_schema = ExampleOutput

    async def execute(self, context: JobContext, config: ExampleConfig, inputs: ExampleInput) -> ExampleOutput:
        context.log(f"Starting example module for {inputs.target}")

        await context.check_cancelled()

        # Perform the module's operation here.

        return ExampleOutput(
            target=inputs.target,
            successful=True,
            message="Operation completed."
        )
```

This template demonstrates:

- Required module metadata.
- Configuration schema.
- Input schema.
- Output schema.
- Event subscription declaration.
- Typed asynchronous execution.
- Job logging.
- Cancellation checks.
- Structured output.

The module must be placed inside the discovered `app.modules` package hierarchy. It will be instantiated and registered automatically.

---

# 14. Testing Requirements

Every new module should include tests.

Testing should verify both the module's own behavior and its integration with the execution engine.

## 14.1 Schema tests

Verify that:

- Valid configuration is accepted.
- Invalid configuration is rejected.
- Required inputs are enforced.
- Invalid inputs are rejected.
- Default values are applied correctly.
- Output conforms to the declared schema.

## 14.2 Execution tests

Verify that:

- The module executes successfully with valid inputs.
- The returned object has the expected type.
- Results contain the expected information.
- Expected operational failures are handled correctly.
- Unexpected failures are not silently swallowed.

## 14.3 Context integration tests

Where applicable, verify that the module:

- Logs meaningful messages.
- Reports progress.
- Checks for cancellation.
- Updates intermediate output.
- Uses the process manager correctly.

## 14.4 Event tests

For modules that publish events, verify that:

- The correct event type is published.
- The payload contains the expected fields.
- Resource identity is included when appropriate.
- Resource type and resource key are supplied together.
- Event publishing works with and without a workflow.

For modules that subscribe to events, verify that:

- The subscription is registered.
- The event payload satisfies the module's input schema.
- The dispatcher creates the expected subscriber job.
- Invalid event payloads are handled appropriately.

## 14.5 Workflow tests

Where applicable, verify that:

- The module works as a workflow entry point.
- The module works as an event subscriber.
- Disabled modules do not receive workflow events.
- Stopped workflows do not receive new event-driven jobs.
- Resource deduplication behaves correctly.
- Event depth limits are respected.

## 14.6 Discovery tests

The discovery mechanism has its own test requirements.

Verify that:

- Concrete `Module` subclasses are discovered.
- Discovered classes are instantiated and registered.
- Abstract classes are ignored.
- Imported subclasses are not registered as duplicates.
- Duplicate module names raise an error.
- Invalid module implementations raise an error.
- Import failures propagate.
- The global registry contains the expected application modules.

The discovery tests should use isolated `ModuleRegistry` instances when testing individual discovery scenarios. This prevents test modules from contaminating the application's global registry.

## 14.7 Test isolation

Tests should not depend on external infrastructure unless the test specifically verifies integration with that infrastructure.

Use controlled inputs and mock external dependencies where appropriate.

For tests that execute actual external commands, verify that the required executable is installed and that the test environment supports the operation.

---

# 15. Module Development Checklist

Before submitting a module, verify the following.

## Implementation

- [ ] Inherits from `Module`.
- [ ] Defines a unique `name`.
- [ ] Defines a nonempty `description`.
- [ ] Defines a nonempty `version`.
- [ ] Defines `config_schema`.
- [ ] Defines `input_schema`.
- [ ] Defines `output_schema`.
- [ ] Implements asynchronous `execute()`.
- [ ] Uses concrete Pydantic types in the execution signature.
- [ ] Returns an instance of the declared output schema.

## Discovery and registration

- [ ] Is located inside the discovered `app.modules` package hierarchy.
- [ ] Can be imported without errors.
- [ ] Does not perform operational work at import time.
- [ ] Is a concrete subclass of `Module`.
- [ ] Has a unique registered module name.
- [ ] Is automatically discovered by the global registry.
- [ ] Can be retrieved using its exact registered name.

## Execution

- [ ] Uses `JobContext` for job-related functionality.
- [ ] Uses `context.log()` instead of `print()`.
- [ ] Checks for cancellation during long-running work.
- [ ] Reports meaningful progress when appropriate.
- [ ] Updates intermediate output when appropriate.
- [ ] Uses the shared process manager for external commands.
- [ ] Applies reasonable timeouts.
- [ ] Handles expected operational failures.
- [ ] Does not silently swallow unexpected exceptions.

## Events

- [ ] Declares all required event subscriptions.
- [ ] Publishes events for useful discoveries.
- [ ] Uses consistent event names.
- [ ] Publishes payloads compatible with subscriber input schemas.
- [ ] Supplies resource identity when appropriate.
- [ ] Does not implement its own workflow deduplication.
- [ ] Does not directly invoke other modules.

## Integration

- [ ] Can be selected by its exact registered name.
- [ ] Can execute as a standalone job when applicable.
- [ ] Can participate in workflows when applicable.
- [ ] Does not depend on a workflow ID to execute.

## Testing

- [ ] Schema validation tests pass.
- [ ] Successful execution test passes.
- [ ] Failure handling tests pass.
- [ ] Cancellation behavior is tested where applicable.
- [ ] Event publishing and subscription tests pass where applicable.
- [ ] Workflow integration tests pass where applicable.
- [ ] Module discovery tests pass.

---

# 16. Final Design Rules

These rules summarize the most important architectural constraints.

1. **A module is a unit of work, not a workflow.** It should perform its own responsibility and let the engine coordinate execution.
2. **Configuration and inputs are different.** Configuration controls behavior; inputs identify the data being processed.
3. **All three schemas are required.** Configuration, input, and output must be explicitly defined.
4. **Use the job context.** Do not independently manage job state, persistence, cancellation, or event dispatch.
5. **Use the process manager.** External commands must participate in the engine's execution and cancellation lifecycle.
6. **Use events for module communication.** Do not directly call another module.
7. **Design event payloads as input contracts.** Subscribers must be able to validate and consume the data publishers provide.
8. **Let the engine handle workflow behavior.** Do not implement a parallel scheduler, event dispatcher, or resource deduplication mechanism.
9. **Return structured output.** Other modules and the frontend should not have to parse arbitrary display text.
10. **Rely on automatic discovery.** New modules must be placed within the discovered package hierarchy; manual registration is unnecessary.
11. **Keep imports free of operational side effects.** Discovery imports modules during registry initialization, so actual work must happen during job execution.
12. **Test independently and in integration.** A module that works in isolation may still have incorrect discovery, event, or workflow behavior.

A well-designed EZCTF module should be independently executable, automatically discoverable, reusable in multiple workflows, predictable in its inputs and outputs, and capable of communicating discoveries through the event system without knowing which modules consume them.