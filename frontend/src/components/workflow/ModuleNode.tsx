import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";


export type ModuleNodeData = {
    moduleName: string;
    description: string;
    enabled: boolean;
    start: boolean;
};


export type ModuleNodeType = Node<ModuleNodeData, "module">;

export default function ModuleNode({ data, selected }: NodeProps<ModuleNodeType>) {
    return (
        <div className={`module-node ${selected ? "selected" : ""}`}>
            <div className="module-node-header">
                <strong>{data.moduleName}</strong>
            </div>

            <div className="module-node-status">
                <span>{data.enabled ? "Enabled" : "Disabled"}</span>
                {data.start && <span>Start module</span>}
            </div>

            <div className="module-node-description">
                {data.description}
            </div>

            <div className="module-node-events">
                <div className="module-node-subscriptions">
                    <strong>Subscriptions</strong>
                    {data.eventSubscriptions.map((event) => (
                        <div key={event} className="module-node-event">
                            <Handle
                                type="target"
                                position={Position.Left}
                                id={`input-${event}`}
                            />
                            <span>{event}</span>
                        </div>
                    ))}
                </div>

                <div className="module-node-publications">
                    <strong>Publications</strong>
                    {data.eventPublications.map((event) => (
                        <div key={event} className="module-node-event">
                            <span>{event}</span>
                            <Handle
                                type="source"
                                position={Position.Right}
                                id={`output-${event}`}
                            />
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}