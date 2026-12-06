import WorkflowCanvas from "../components/workflow/WorkflowCanvas";

export default function Workflows() {
    return (
        <div className="workflow-page">
            <header className="workflow-toolbar">
                <div>
                    <strong>EZCTF</strong>
                    <span> / Workflows / New Workflow</span>
                </div>

                <div className="workflow-actions">
                    <button>Save</button>
                    <button>Validate</button>
                    <button className="run-button">Run Workflow</button>
                </div>
            </header>

            <WorkflowCanvas />
        </div>
    );
}