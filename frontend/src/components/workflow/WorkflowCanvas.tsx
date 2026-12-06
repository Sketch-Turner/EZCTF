
import { useEffect, useState } from "react";
import { ReactFlow, Background, Controls, MiniMap, type Node } from "@xyflow/react";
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

        setNodes(workflow.modules.map((workflowModule, index) => {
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
        }));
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
                <Background color="#383d48" gap={20} />
                <Controls />
                <MiniMap />
            </ReactFlow>
        </div>
    );
}
