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
- Directory Enumeration: Discover files and directories on web servers.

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

The base class defines the module metadata, event declarations, schemas, and asynchronous execution interface:

```python
class Module(ABC):
    name: str
    identifier: str
    description: str
    version: str

    event_subscriptions: list[str] = []
    event_publications: list[str] = []

    config_schema: type[BaseModel]
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]

    def __init__(self, subscriptions: list[str] | None = None):
        ...

    @abstractmethod
    async def execute(self, context: JobContext, config: BaseModel, inputs: BaseModel) -> BaseModel:
        ...
```

Every implementation must provide the required metadata, schemas, and execution method. The registry stores module classes; workflow-specific instances are created with their selected subscriptions.

## 2.1 Required metadata

### `name`

The human-readable display name of the module.

```python
name = "DNS Enumeration"
```

Use a descriptive name suitable for display in the frontend. The name is not the module's lookup key.

### `identifier`

The unique machine-readable identifier used by the registry, execution engine, workflows, and event system.

```python
identifier = "dns_enumeration"
```

Identifiers must be lowercase and match the pattern `r"[a-z][a-z0-9_]*"`: they begin with a letter and contain only lowercase letters, digits, and underscores.

For example, a module may have `name = "Host Information"` and `identifier = "host_info"`. Use the identifier—not the display name—when referring to a module in code, API requests, workflow configuration, jobs, and event namespaces.

Identifiers must be unique within the registry.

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

A module publishes an event when it discovers something that may be useful to other modules. The dispatcher matches the event against the subscriptions selected in the workflow and creates subscriber jobs.

## 7.1 Module event declarations

Modules declare the event suffixes they can consume through `event_subscriptions`, and the fully qualified event types they can publish through `event_publications`.

```python
class PingModule(Module):
    name = "Ping"
    identifier = "ping"

    event_subscriptions = []
    event_publications = ["host.reachable"]
```

A subscriber declares the event suffix it understands:

```python
class HostInfoModule(Module):
    name = "Host Information"
    identifier = "host_info"

    event_subscriptions = ["host.reachable"]
    event_publications = []
```

`event_subscriptions` contains unqualified suffixes supported by the module. It describes the module's capabilities; it does not select a publisher.

`event_publications` contains unqualified suffixes supported by the module. It describes the module's capabilities; it does not designate subscribers.

## 7.2 Workflow-specific subscriptions

A workflow selects which published event types should trigger each module. These subscriptions are supplied when the module instance is created, separately from its class-level `event_subscriptions`.

A workflow subscription uses a fully qualified event type:

```python
subscriptions = ["ping.host.reachable"]
```

The publisher can also be a wildcard:

```python
subscriptions = ["*.host.reachable"]
```

The wildcard matches that event suffix from any publisher. The suffix must still be one of the module's declared `event_subscriptions`.

For example, `HostInfoModule` declares `["host.reachable"]`, while a particular workflow may configure it with `["ping.host.reachable"]`. Another workflow could configure the same module class with `["*.host.reachable"]`.

The module base class validates the instance's selected subscriptions against its declared event suffixes. Duplicate or malformed subscriptions are invalid.

## 7.3 Publishing events

Use the job context:

```python
await context.publish_event(
    "host.reachable",
    {"address": inputs.host}
)
```

Modules publish the unqualified event suffix. The job context associates the event with the publishing module's **identifier**, and the event dispatcher qualifies it as `<module_identifier>.<event_suffix>` before persistence and dispatch. Do not include the module identifier in the string passed to `publish_event()`.

The event includes information about its source job and module, as well as its workflow association and event depth.

The payload should contain the data required by the receiving module's `input_schema`. Keep event payloads structured and focused.

## 7.4 Event payloads become subscriber inputs

When the dispatcher processes an event, it validates the event payload against each matching subscriber's `input_schema`.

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

The payload is passed to the subscriber as its job inputs.

**The publisher's event payload must satisfy the input schema of the intended subscriber.** If a subscriber requires fields that the event does not provide, validation fails and that subscriber job is not created successfully.

## 7.5 Event configuration is separate from event inputs

An event supplies the subscriber's inputs. It does not replace the subscriber's configuration.

For example:

- Event input: the hostname to inspect.
- Subscriber configuration: timeout, scan options, and concurrency settings.

## 7.6 Resource identity and deduplication

Events may include resource identity:

```python
await context.publish_event(
    "host.reachable",
    {"address": inputs.host},
    resource_type="host",
    resource_key=inputs.host
)
```

`resource_type` and `resource_key` must be supplied together. They identify the discovered resource for workflow-level deduplication.

Examples:

| Resource type | Resource key |
|---|---|
| `host` | `192.0.2.10` |
| `domain` | `example.com` |
| `service` | `192.0.2.10:443` |
| `url` | `https://example.com/admin` |

Choose stable resource keys that identify the underlying resource rather than the event that discovered it. Resource identity is normalized by the engine's resource functionality. Do not implement a separate resource-claiming or deduplication mechanism inside a module.

## 7.7 Event depth and dispatch tracking

Events carry an `event_depth` value. When an event triggers another module, the resulting job receives an incremented depth. The workflow enforces its configured maximum event depth to prevent unbounded chains of event-triggered execution.

The engine also tracks event dispatches so that delivery and event-driven job creation can be coordinated with persistence and deduplication. Modules should not manually modify event depth, track dispatch state, or implement their own recursion counters. Publish events through the job context and let the engine manage these concerns.

## 7.8 Event-driven design example

Consider a workflow that discovers and inspects hosts:

1. DNS Enumeration discovers an IP address.
2. DNS Enumeration publishes `host.discovered`; the dispatcher identifies it as `dns_enumeration.host.discovered`.
3. A host discovery subscriber configured for that event receives the address.
4. The subscriber publishes `host.reachable` if the host responds.
5. The dispatcher identifies the event as `<subscriber_identifier>.host.reachable`.
6. Host Information, configured to subscribe to the matching fully qualified event (or a matching wildcard), receives the host address.
7. Other matching subscribers may react to the same event independently.

Each module remains independent. The workflow's enabled modules and per-instance subscriptions determine which operations are triggered.

---

# 8. Workflow Compatibility

Modules should be designed to work in both standalone jobs and workflows. The registry identifies module implementations by `identifier`; the human-readable `name` is for display.

## 8.1 Standalone execution

A module can be started manually with its identifier, configuration, and inputs.

```python
job = await executor.start(
    module_identifier="ping",
    config={"count": 2, "timeout": 2},
    inputs={"host": "127.0.0.1"}
)
```

Manual job inputs remain separate from configuration. The scheduler must be running before jobs can execute.

## 8.2 Workflow module configuration

A workflow selects module implementations by `module_identifier`. Each workflow module entry can specify whether it is enabled, whether it starts work independently, its configuration, and its event subscriptions.

Conceptually, a workflow module entry has this shape:

```python
WorkflowModule(
    module_identifier="host_info",
    enabled=True,
    start=False,
    config={},
    subscriptions=["ping.host.reachable"]
)
```

The `subscriptions` list is workflow-specific. It is passed to the module instance when the registry creates that instance. The same module class can therefore be used in different workflows with different subscription selections.

## 8.3 Entry points

An entry-point module is one that can initiate work without waiting for another module to publish an event. The workflow marks such a module with `start=True`.

Examples include:

- A module that accepts a target domain.
- A module that accepts a list of IP addresses.
- A module that imports a target list.
- A module that performs an initial network discovery operation.

A module that requires upstream discovery should generally not be configured as an entry point unless it also supports independent execution.

## 8.4 Avoid workflow-specific assumptions

A module should not require a workflow ID to function. It should operate using its supplied inputs, configuration, and job context.

The engine handles workflow association, event dispatch, concurrency, event depth, and resource deduplication. A module instance's selected subscriptions are part of its execution configuration and are persisted with its job so that the engine can recreate the correct instance during job recovery.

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

EZCTF automatically discovers and registers module classes through the global `ModuleRegistry`.

Developers do not need to manually register individual modules or modify the registry whenever a new module is added.

## 11.1 Discovery process

When the global registry is initialized, it recursively searches the `app.modules` package for Python modules.

For each discovered Python module, the registry:

1. Imports the Python module.
2. Inspects classes defined within it.
3. Identifies concrete subclasses of `Module`.
4. Validates each discovered module class.
5. Registers the class under its `identifier`.

The base `Module` class, abstract subclasses, and imported subclasses are not registered. Discovery registers classes; it does not create workflow-specific module instances.

## 11.2 Creating module instances

The registry stores module classes and creates instances when the engine needs to execute a module.

Use:

```python
module = registry.create("host_info", ["ping.host.reachable"])
```

The first argument is the module identifier. The second argument is the workflow-specific subscription list. For standalone execution, the subscription list may be omitted or empty.

Do not instantiate module classes directly in the execution engine. Use the registry's `create()` method so the configured subscriptions are validated and attached to the instance.

## 11.3 Adding a new module

When adding a module:

1. Create its implementation inside `app.modules` or one of its subpackages.
2. Define the required metadata: `name`, `identifier`, `description`, and `version`.
3. Define its `config_schema`, `input_schema`, and `output_schema`.
4. Define its supported event suffixes in `event_subscriptions`.
5. Define its fully qualified published event types in `event_publications`.
6. Implement its asynchronous `execute()` method.
7. Ensure the module can be imported without errors.
8. Verify that automatic discovery registers its class under the expected identifier.

No manual registration call is required for modules found by automatic discovery.

## 11.4 Module validation

The registry validates module classes when registering them. Every module must have:

- A nonempty string `name`.
- A valid, unique `identifier`.
- A nonempty string `description`.
- A nonempty string `version`.
- A Pydantic model for `config_schema`.
- A Pydantic model for `input_schema`.
- A Pydantic model for `output_schema`.
- An `event_subscriptions` list containing nonempty strings.
- An `event_publications` list containing fully qualified event names prefixed by the module's identifier.

Identifiers must match `r"[a-z][a-z0-9_]*"`. Module identifiers—not display names—must be unique within the registry. Invalid implementations raise a `ValueError`.

## 11.5 Discovery failures

Module discovery does not silently ignore broken modules. If a module cannot be imported, validated, or registered, the error propagates. This is intentional: a broken module should be corrected rather than silently excluded from the application.

Developers should ensure that all Python files under the discovered package can be imported successfully.

## 11.6 Import-time behavior

Discovery imports Python modules during registry initialization. Python code at module scope executes during import. Consequently, module files must not perform operational work during import.

Avoid:

- Starting subprocesses.
- Initiating network requests.
- Starting background tasks.
- Modifying the database.
- Performing scans or enumeration.
- Creating external resources.

Module imports should primarily define classes, schemas, constants, and helper functions. Actual operations belong inside `execute()` or methods called by it.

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

The following template demonstrates the required module structure, including the display name, machine-readable identifier, and event declarations.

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
    identifier = "example"
    description = "Demonstration module."
    version = "1.0.0"

    event_subscriptions = []
    event_publications = []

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

The module must be placed inside the discovered `app.modules` package hierarchy. Its class will be discovered, validated, and registered automatically. The registry creates workflow-specific instances with `registry.create(identifier, subscriptions)`.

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
- Discovered classes are validated and registered; instances are created later with `registry.create()`.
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
- [ ] Defines a human-readable `name`.
- [ ] Defines a valid, unique `identifier`.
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
- [ ] Has a valid, unique module identifier.
- [ ] Is automatically discovered and registered as a class by the global registry.
- [ ] Can be created using `registry.create(identifier, subscriptions)`.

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

- [ ] Declares supported event suffixes in `event_subscriptions`.
- [ ] Declares fully qualified published event types in `event_publications`.
- [ ] Uses workflow-specific fully qualified subscriptions (or supported wildcard publishers) when configured.
- [ ] Uses consistent event names.
- [ ] Publishes payloads compatible with subscriber input schemas.
- [ ] Supplies resource identity when appropriate.
- [ ] Does not implement its own workflow deduplication.
- [ ] Does not directly invoke other modules.

## Integration

- [ ] Can be selected by its module identifier.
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
10. **Rely on automatic discovery.** New module classes must be placed within the discovered package hierarchy; the registry validates and registers classes by identifier, then creates configured instances as needed.
11. **Keep imports free of operational side effects.** Discovery imports modules during registry initialization, so actual work must happen during job execution.
12. **Test independently and in integration.** A module that works in isolation may still have incorrect discovery, event, or workflow behavior.

A well-designed EZCTF module should be independently executable, automatically discoverable, reusable in multiple workflows, predictable in its inputs and outputs, and capable of communicating discoveries through the event system without knowing which modules consume them.