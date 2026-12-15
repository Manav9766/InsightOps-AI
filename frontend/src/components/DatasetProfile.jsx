function DatasetProfile({ profile, dataset }) {
  if (!profile) return null;

  const columnSections = [
    ["Identifier Columns", profile.identifier_columns],
    ["Metric Columns", profile.metric_columns],
    ["Numeric Columns", profile.numeric_columns],
    ["Categorical Columns", profile.categorical_columns],
    ["Date-like Columns", profile.date_like_columns],
  ];

  return (
    <section className="card dataset-profile">
      <p className="section-kicker">SOURCE</p>
      <h2>Dataset Profile</h2>
      {dataset?.original_filename && <p className="dataset-name">{dataset.original_filename}</p>}
      <dl className="dataset-metrics">
        <div><dt>Rows</dt><dd>{profile.rows}</dd></div>
        <div><dt>Columns</dt><dd>{profile.columns}</dd></div>
        <div><dt>Duplicates</dt><dd>{profile.duplicate_rows}</dd></div>
      </dl>

      <details className="evidence-details">
        <summary>Column types &amp; quality</summary>
        <div className="evidence-content">
          {dataset?.dataset_id && <p className="dataset-id"><strong>Dataset ID</strong><br />{dataset.dataset_id}</p>}
          {columnSections.map(([label, columns]) => (
            <div key={label} className="column-section">
              <h3>{label}</h3><p>{columns?.join(", ") || "None"}</p>
            </div>
          ))}
          <h3>Missing Values</h3>
          <div className="table-wrapper">
            <table>
              <thead><tr><th scope="col">Column</th><th scope="col">Missing</th><th scope="col">Missing %</th></tr></thead>
              <tbody>
                {Object.keys(profile.missing_values || {}).map((column) => (
                  <tr key={column}>
                    <td>{column}</td><td>{profile.missing_values[column]}</td><td>{profile.missing_percentages[column]}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </details>
    </section>
  );
}

export default DatasetProfile;
