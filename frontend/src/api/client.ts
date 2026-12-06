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