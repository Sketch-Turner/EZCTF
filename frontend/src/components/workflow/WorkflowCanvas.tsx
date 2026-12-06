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


import { useEffect, useState } from "react";
import { ReactFlow, Background, Controls, type Node } from "@xyflow/react";
import { getModules, getWorkflows, type ModuleDefinition, type Workflow } from "../../api/client";
import ModuleNode from "./ModuleNode";

const nodeTypes = {
    module: ModuleNode
};

export default function WorkflowCanvas() {
    const [workflows, setWorkflows] = useState<Workflow[]>([]);
    const [modules, setModules] = useState<ModuleDefinition[]>([]);
    const [selectedWorkflow, setSelectedWorkflow] = useState("");
    const [nodes, setNodes] = useState<Node[]>([]);
    const [error, setError] = useState("");

    useEffect(() => {
        async function loadData() {
            try {
                const [workflowData, moduleData] = await Promise.all([getWorkflows(), getModules()]);
                setWorkflows(workflowData);
                setModules(moduleData);

                if (workflowData.length > 0) {
                    setSelectedWorkflow(workflowData[0].workflow_id);
                }
            } catch (error) {
                setError(error instanceof Error ? error.message : "Failed to load workflows");
            }
        }

        loadData();
    }, []);

    useEffect(() => {
        const workflow = workflows.find(item => item.workflow_id === selectedWorkflow);

        if (!workflow) {
            setNodes([]);
            return;
        }

        const nextNodes: Node[] = workflow.modules.map((workflowModule, index) => {
            const definition = modules.find(item => item.name === workflowModule.module_name);

            return {
                id: `${workflow.workflow_id}-${index}`,
                type: "module",
                position: { x: 100, y: index * 150 },
                data: {
                    moduleName: workflowModule.module_name,
                    description: definition?.description ?? "Module definition unavailable",
                    enabled: workflowModule.enabled,
                    start: workflowModule.start
                }
            };
        });

        setNodes(nextNodes);
    }, [workflows, modules, selectedWorkflow]);

    if (error) {
        return <div className="workflow-error">{error}</div>;
    }

    return (
        <div className="workflow-canvas-container">
            <div className="workflow-selector">
                <label htmlFor="workflow-select">Workflow</label>
                <select id="workflow-select" value={selectedWorkflow} onChange={event => setSelectedWorkflow(event.target.value)}>
                    {workflows.map(workflow => (
                        <option key={workflow.workflow_id} value={workflow.workflow_id}>
                            {workflow.name}
                        </option>
                    ))}
                </select>
            </div>

            <ReactFlow nodes={nodes} edges={[]} nodeTypes={nodeTypes} fitView>
                <Background />
                <Controls />
            </ReactFlow>
        </div>
    );
}


function Canvas() {
    const [nodes, setNodes, onNodesChange] = useNodesState<Node<ModuleNodeData>>([]);
    const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
    const { screenToFlowPosition } = useReactFlow();

    const [modules, setModules] = useState<ModuleDefinition[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        getModules()
            .then(setModules)
            .catch(error => setError(error.message))
            .finally(() => setLoading(false));
    }, []);

    const onConnect = useCallback((connection: Connection) => {
        setEdges(current => addEdge({
            ...connection,
            type: "smoothstep",
            animated: true
        }, current));
    }, [setEdges]);

    const onDragStart = (event: React.DragEvent, module: ModuleDefinition) => {
        event.dataTransfer.setData("application/reactflow", JSON.stringify(module));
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

        const module = JSON.parse(data) as ModuleDefinition;

        const node: Node<ModuleNodeData> = {
            id: crypto.randomUUID(),
            type: "module",
            position,
            data: {
                moduleName: module.name,
                description: module.description
            }
        };

        setNodes(current => [...current, node]);
    }, [screenToFlowPosition, setNodes]);

    const selectedNode = nodes.find(node => node.selected);

    return (
        <div className="workflow-layout">
            <aside className="module-sidebar">
                <h3>Modules</h3>
                <p>Drag modules onto the canvas.</p>

                {loading && <p>Loading modules...</p>}

                {error && <p className="error-message">{error}</p>}

                {!loading && !error && modules.length === 0 && (
                    <p>No modules registered.</p>
                )}

                {modules.map(module => (
                    <div
                        key={module.name}
                        className="module-item"
                        draggable
                        onDragStart={event => onDragStart(event, module)}
                    >
                        <strong>{module.name}</strong>
                        <span>{module.description}</span>
                        <span>Version {module.version}</span>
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