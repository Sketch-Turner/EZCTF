export type JsonSchema = {
    title?: string;
    type?: string;
    description?: string;
    default?: unknown;
    enum?: (string | number | boolean | null)[];
    required?: string[];
    properties?: Record<string, JsonSchema>;
    items?: JsonSchema;
    anyOf?: JsonSchema[];
};

export type ModuleDefinition = {
    name: string;
    description: string;
    version: string;
    event_subscriptions: string[];
    config_schema: JsonSchema;
    input_schema: JsonSchema;
    output_schema: JsonSchema;
};

export async function getModules(): Promise<ModuleDefinition[]> {
    const response = await fetch("/api/modules");

    if (!response.ok) {
        throw new Error(`Failed to load modules: ${response.status}`);
    }

    return response.json();
}

export type WorkflowModule = {
    module_name: string;
    enabled: boolean;
    start: boolean;
    config: Record<string, unknown>;
};

export type Workflow = {
    workflow_id: string;
    name: string;
    description: string;
    status: string;
    modules: WorkflowModule[];
    created_at: string;
    updated_at: string;
    max_jobs: number;
    max_concurrent_jobs: number;
    max_event_depth: number;
};

export async function getWorkflows(): Promise<Workflow[]> {
    const response = await fetch("/api/workflows");

    if (!response.ok) {
        throw new Error(`Failed to load workflows: ${response.status}`);
    }

    return response.json();
}