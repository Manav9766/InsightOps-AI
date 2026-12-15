import { useEffect, useState } from "react";

export function Icon({ name, size = 18 }) {
  const paths = {
    brand: "M3 19V5m0 14h18M7 15l4-5 4 3 6-7",
    workspace: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    history: "M3 12a9 9 0 1 1 2.6 6.4M3 16v-4h4m5-5v5l3 2",
    reports: "M7 3h7l4 4v14H7zM14 3v5h4M10 12h5m-5 4h5",
    dataset: "M4 6c0-2 4-3 8-3s8 1 8 3-4 3-8 3-8-1-8-3zm0 0v6c0 2 4 3 8 3s8-1 8-3V6M4 12v6c0 2 4 3 8 3s8-1 8-3v-6",
    question: "M4 4h16v12h-9l-5 4v-4H4zM8 8h8m-8 4h5",
    arrow: "M4 12h15m-5-5 5 5-5 5",
    lock: "M7 11h10v9H7zM9 11V7a3 3 0 0 1 6 0v4m-3 4v2",
    sun: "M12 3v2m0 14v2M3 12h2m14 0h2M6 6l1 1m10 10 1 1M6 18l1-1M17 7l1-1m-6 1a5 5 0 1 0 0 10 5 5 0 0 0 0-10z",
    moon: "M20 15A9 9 0 0 1 9 4a8.5 8.5 0 1 0 11 11z",
    check: "m5 12 5 5 9-10",
  };

  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d={paths[name] || paths.brand} />
    </svg>
  );
}

export function WorkspaceHeader({ theme, onToggleTheme }) {
  const [section, setSection] = useState(() => window.location.hash || "#workspace");

  useEffect(() => {
    const update = () => setSection(window.location.hash || "#workspace");
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  return (
    <header className="workspace-header">
      <div className="workspace-header-inner">
        <a className="brand" href="#workspace" aria-label="InsightOps AI workspace">
          <span className="brand-emblem"><Icon name="brand" size={21} /></span>
          <span>InsightOps <span className="brand-ai">AI</span></span>
        </a>
        <nav className="workspace-nav" aria-label="Workspace navigation">
          <a href="#workspace" aria-current={section === "#workspace" ? "location" : undefined}><Icon name="workspace" size={15} /> Workspace</a>
          <a href="#history" aria-current={section === "#history" ? "location" : undefined}><Icon name="history" size={15} /> History</a>
          <a href="#reports" aria-current={section === "#reports" ? "location" : undefined}><Icon name="reports" size={15} /> Reports</a>
        </nav>
        <div className="workspace-header-actions">
          <span className="workspace-private"><Icon name="lock" size={14} /> Private workspace</span>
          <button type="button" className="theme-control" onClick={onToggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}>
            <Icon name={theme === "dark" ? "sun" : "moon"} size={17} />
          </button>
        </div>
      </div>
    </header>
  );
}

export function WorkspaceIntro({ aiAvailable }) {
  return (
    <section className="workspace-intro" aria-labelledby="workspace-title">
      <div className="intro-copy">
        <p className="workspace-kicker"><span /> CSV analytics workspace</p>
        <h1 id="workspace-title">Turn CSV data into<br className="intro-break" /> answers you can check.</h1>
        <p>Ask a question, see what the data says, and trace how the answer was calculated.</p>
        <div className="intro-steps" aria-label="Workflow">
          <span><i>01</i> Load data</span><Icon name="arrow" size={14} />
          <span><i>02</i> Ask</span><Icon name="arrow" size={14} />
          <span><i>03</i> Inspect evidence</span>
        </div>
      </div>
      <div className="intro-preview" aria-label="Sample analysis preview">
        <div className="intro-preview-header"><span><Icon name="brand" size={18} /> Sample preview</span><small>SYNTHETIC DATA</small></div>
        <div className="preview-question">Which region generated the highest revenue?</div>
        <div className="preview-value"><strong>110.25</strong><span>North</span></div>
        <div className="preview-bars" aria-hidden="true">
          <div><span style={{"--bar-height":"100%"}} /><small>North</small></div>
          <div><span style={{"--bar-height":"63%"}} /><small>West</small></div>
          <div><span style={{"--bar-height":"38%"}} /><small>East</small></div>
          <div><span style={{"--bar-height":"22%"}} /><small>South</small></div>
        </div>
        <div className="preview-footnote"><span /> {aiAvailable ? "Rule-based and AI planners available" : "Rule-based planner · No API calls"}</div>
      </div>
    </section>
  );
}

export function EmptyResults({ datasetReady }) {
  return (
    <section className="empty-results" aria-label="Analysis results">
      <div className="empty-icon"><Icon name="brand" size={25} /></div>
      <strong>{datasetReady ? "Ready for your question" : "Your results will appear here"}</strong>
      <p>{datasetReady ? "Run an analysis to see the computed answer, chart, and supporting evidence." : "Try the sample CSV or upload your own to get started."}</p>
    </section>
  );
}
