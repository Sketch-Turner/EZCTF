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
            <Handle type="target" position={Position.Left} id="input" />

            <div className="module-node-header">
                <span className="module-node-indicator" />
                <strong>{data.moduleName}</strong>
            </div>

            <div className="module-node-description">
                {data.description}
            </div>

            <div className="module-node-ports">
                <span>Input</span>
                <span>Output</span>
            </div>

            <div className="module-node-status">
                <span>{data.enabled ? "Enabled" : "Disabled"}</span>
                {data.start && <span>Start module</span>}
            </div>

            <Handle type="source" position={Position.Right} id="output" />
        </div>
    );
}