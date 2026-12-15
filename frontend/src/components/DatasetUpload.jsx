import { useState } from "react";
import { getAnalysisError, uploadCsv } from "../api/client";

function DatasetUpload({ onUploadSuccess }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState("");

  async function handleUpload(useSample = false) {
    if (!useSample && !selectedFile) return;

    setError("");
    setIsUploading(true);
    try {
      let file = selectedFile;
      if (useSample) {
        const response = await fetch(`${import.meta.env.BASE_URL}sample_sales.csv`);
        if (!response.ok) throw new Error("The sample CSV couldn't be loaded.");
        file = new File([await response.blob()], "sample_sales.csv", { type: "text/csv" });
      }

      const result = await uploadCsv(file);
      setSelectedFile(file);
      onUploadSuccess(result);
    } catch (err) {
      setError(err.response ? getAnalysisError(err) : err.message || "Failed to upload CSV file.");
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <section className="card" aria-busy={isUploading}>
      <h2>Upload Dataset</h2>
      <p className="muted">Upload your own CSV or try a small synthetic sales dataset.</p>

      <div className="upload-row">
        <input
          type="file"
          aria-label="Choose a CSV file"
          accept=".csv,text/csv"
          disabled={isUploading}
          onChange={(event) => setSelectedFile(event.target.files[0] ?? null)}
        />

        <button type="button" onClick={() => handleUpload()} disabled={isUploading || !selectedFile}>
          {isUploading ? "Uploading…" : "Upload CSV"}
        </button>
        <button type="button" onClick={() => handleUpload(true)} disabled={isUploading}>
          Try sample CSV
        </button>
      </div>

      {selectedFile && <p className="muted">Selected file: {selectedFile.name}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}

export default DatasetUpload;
