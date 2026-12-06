function App() {
    return (
        <div className="app">
            <header className="topbar">
                <h2>EZCTF</h2>
                <span>Workflow Editor</span>
            </header>

            <div className="workspace">
                <aside className="sidebar">
                    <h3>Workflows</h3>
                    <button>+ New Workflow</button>
                </aside>

                <main className="canvas">
                    <div className="canvas-placeholder">
                        <h2>Workflow Canvas</h2>
                        <p>Your workflow editor will appear here.</p>
                    </div>
                </main>

                <aside className="properties">
                    <h3>Properties</h3>
                    <p>Select a node to inspect its properties.</p>
                </aside>
            </div>
        </div>
    );
}

export default App;