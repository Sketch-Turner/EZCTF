import { useCallback } from "react";
import {
    ReactFlow,
    ReactFlowProvider,
    Background,
    Controls,
    MiniMap,
    useNodesState,
    useEdgesState,
    addEdge,
    useReactFlow,
    type Connection,
    type Edge,
    type Node,
    type NodeTypes
} from "@xyflow/react";

import ModuleNode, { type ModuleNodeData } from "./ModuleNode";

const nodeTypes: NodeTypes = {
    module: ModuleNode
};

const modules = [
    { name: "Target Input", description: "Provides the initial target." },
    { name: "DNS Enumeration", description: "Discovers DNS records and hosts." },
    { name: "Nmap", description: "Scans hosts and identifies open ports." },
    { name: "HTTP Discovery", description: "Discovers HTTP services." },
    { name: "Directory Fuzzing", description: "Discovers web directories and files." },
    { name: "Fingerprinting", description: "Identifies technologies and services." },
    { name: "Vulnerability Scan", description: "Scans discovered services for vulnerabilities." }
];

function Canvas() {
    const [nodes, setNodes, onNodesChange] = useNodesState<Node<ModuleNodeData>>([]);
    const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
    const { screenToFlowPosition } = useReactFlow();

    const onConnect = useCallback((connection: Connection) => {
        setEdges(current => addEdge({
            ...connection,
            type: "smoothstep",
            animated: true
        }, current));
    }, [setEdges]);

    const onDragStart = (event: React.DragEvent, moduleName: string, description: string) => {
        event.dataTransfer.setData("application/reactflow", JSON.stringify({
            moduleName,
            description
        }));
        event.dataTransfer.effectAllowed = "move";
    };

    const onDragOver = useCallback((event: React.DragEvent) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = "move";
    }, []);

    const onDrop = useCallback((event: React.DragEvent) => {
        event.preventDefault();

        const data = event.dataTransfer.getData("application/reactflow");
        if (!data) return;

        const module = JSON.parse(data) as ModuleNodeData;
        const position = screenToFlowPosition({
            x: event.clientX,
            y: event.clientY
        });

        const node: Node<ModuleNodeData> = {
            id: crypto.randomUUID(),
            type: "module",
            position,
            data: module
        };

        setNodes(current => [...current, node]);
    }, [screenToFlowPosition, setNodes]);

    const selectedNode = nodes.find(node => node.selected);

    return (
        <div className="workflow-layout">
            <aside className="module-sidebar">
                <h3>Modules</h3>
                <p>Drag modules onto the canvas.</p>

                {modules.map(module => (
                    <div
                        key={module.name}
                        className="module-item"
                        draggable
                        onDragStart={event => onDragStart(event, module.name, module.description)}
                    >
                        <strong>{module.name}</strong>
                        <span>{module.description}</span>
                    </div>
                ))}
            </aside>

            <main className="workflow-canvas">
                <ReactFlow
                    nodes={nodes}
                    edges={edges}
                    nodeTypes={nodeTypes}
                    onNodesChange={onNodesChange}
                    onEdgesChange={onEdgesChange}
                    onConnect={onConnect}
                    onDragOver={onDragOver}
                    onDrop={onDrop}
                    fitView
                    deleteKeyCode={["Backspace", "Delete"]}
                >
                    <Background color="#383d48" gap={20} />
                    <Controls />
                    <MiniMap />
                </ReactFlow>
            </main>

            <aside className="node-properties">
                <h3>Properties</h3>

                {selectedNode ? (
                    <>
                        <strong>{selectedNode.data.moduleName}</strong>
                        <p>{selectedNode.data.description}</p>
                        <p className="property-label">Node ID</p>
                        <code>{selectedNode.id}</code>
                    </>
                ) : (
                    <p>Select a node to inspect its properties.</p>
                )}
            </aside>
        </div>
    );
}

export default function WorkflowCanvas() {
    return (
        <ReactFlowProvider>
            <Canvas />
        </ReactFlowProvider>
    );
}