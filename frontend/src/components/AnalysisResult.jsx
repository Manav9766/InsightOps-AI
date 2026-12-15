import ResultChart from "./ResultChart";
import { Icon } from "./WorkspaceChrome";

const types = {
  groupby_aggregation_desc: "Highest group",
  groupby_aggregation_asc: "Lowest group",
};

function AnalysisResult({ result }) {
  if (!result) return null;

  const evaluationStatus = result.evaluation?.status;
  if (evaluationStatus === "failed") {
    return (
      <section className="card analysis-output">
        <h2>Analysis Result</h2>
        <div className="review-warning" role="alert">
          <strong>Calculation verification failed</strong>
          <p>The answer, chart, and supporting table have been withheld because the result did not pass independent verification.</p>
        </div>
      </section>
    );
  }

  const tableRows = Array.isArray(result.table) ? result.table : [];
  const tableColumns = tableRows.length > 0 ? Object.keys(tableRows[0]) : [];
  const chart = result.chart;
  const plan = result.analysis_plan;
  const firstRow = tableRows[0];
  const leadValue = firstRow?.[chart?.y_key];
  const leadLabel = firstRow?.[chart?.x_key];
  const showLead = types[plan?.analysis_type] && typeof leadValue === "number" &&
    Number.isFinite(leadValue) && leadLabel != null;
  const verified = evaluationStatus === "passed";

  return (
    <section className="card analysis-output" aria-label="Latest analysis result">
      <div className="result-heading">
        <div><p className="section-kicker">RESULT</p><h2>Analysis Result</h2></div>
        <span className={verified ? "result-badge is-verified" : "result-badge is-rule"}>
          {verified ? <Icon name="check" size={15} /> : <span aria-hidden="true" />}
          {verified ? "Calculation verified" : "Computed result"}
        </span>
      </div>

      <div className={chart?.data?.length ? "analysis-hero has-chart" : "analysis-hero"}>
        <div className="answer-panel">
          <h3>Computed Answer</h3>
          {showLead && (
            <div className="answer-lead">
              <strong>{new Intl.NumberFormat(undefined, { maximumSignificantDigits: 15 }).format(leadValue)}</strong>
              <span>{String(leadLabel)} · {types[plan.analysis_type]}</span>
            </div>
          )}
          <p>{result.answer}</p>
          <small>{verified ? "Checked against the source data." : "Computed from the dataset without a separate verification pass."}</small>
        </div>
        <ResultChart chart={chart} />
      </div>

      <div className="analysis-evidence" aria-label="Supporting evidence">
        <details className="evidence-details">
          <summary>Analysis Plan</summary>
          <div className="evidence-content">
            <p><strong>Type:</strong> {plan?.analysis_type?.replaceAll("_", " ") || "Not available"}</p>
            <ol>{plan?.steps?.map((step, index) => <li key={index}>{step}</li>)}</ol>
          </div>
        </details>

        {tableRows.length > 0 && (
          <details className="evidence-details">
            <summary>Supporting Table <span>{tableRows.length} rows</span></summary>
            <div className="table-wrapper evidence-content">
              <table>
                <thead><tr>{tableColumns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
                <tbody>
                  {tableRows.map((row, index) => <tr key={index}>{tableColumns.map((column) => (
                    <td key={column}>{String(row[column])}</td>
                  ))}</tr>)}
                </tbody>
              </table>
            </div>
          </details>
        )}

        <details className="evidence-details">
          <summary>Calculation Trace</summary>
          <div className="evidence-content"><pre>{JSON.stringify(result.calculation_trace, null, 2) || "No trace available."}</pre></div>
        </details>
      </div>
    </section>
  );
}

export default AnalysisResult;
